#!/usr/bin/env python3
"""Statistics for the final report: confidence intervals, paired tests, size-slope regression,
optimizer seeds, proxy-correlation differences and run-to-run noise.

    PYTHONPATH=src /home/zarzees5075/.conda/envs/pyscenic/bin/python3 analysis/scripts/stats_final.py
    ... stats_final.py --B 2000      # faster (fewer bootstrap / permutation draws)

Writes analysis/stats/: one CSV per table, LaTeX tables (booktabs) in analysis/stats/tex/, and
STATS_SUMMARY.md (plain-words summary + reproduction check against the progress report).

Method (same everywhere):
- Unit of analysis = one problem. With several repeats, each problem's score is its mean over the
  repeats (0, 1/3, 2/3, 1 for 3 repeats); accuracy = mean over problems (= mean of rep accuracies).
- 95% CI: cluster bootstrap over problems (resample problems, keep all their repeats). A single run
  gets a Wilson interval instead.
- Paired test (two conditions on the same problems, possibly different models): permutation test that
  randomly flips the sign of each problem's difference (two-sided). If both sides are single runs we
  use the exact McNemar test. Holm correction within each table (family = the listed comparisons).
- Size slope: logistic GEE, correct ~ harness * log2(nodes) + task, exchangeable correlation within a
  problem (repeats of one problem are clustered). Odds ratio per doubling of the node count.

The script is re-runnable: it picks up new runs when they land (E19_optimizer_seeds, new models under
results/<model>/, the fixed-S 32B rerun). Missing inputs are reported as "pending", never invented.
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import math
import re
import sys
import warnings
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from graphharness.stats import holm, mcnemar, paired_permutation, wilson_ci  # noqa: E402

OUT = ROOT / "analysis" / "stats"
TEX = OUT / "tex"
H14 = "results/qwen3-14b/harness_study"
GH3 = "results/qwen3-14b/gh3/final"
GEM = "results/gemma-4-12b"
EXP4 = "experiments/final"
CSV4B = ROOT / "analysis/compare_4b_14b/csv/characteristics_problem_level.csv"
FIVE = "five"          # task filter: the 5 original tasks (drop reachability)
NEW_MODELS = ["mistral-small-24b", "gpt-oss-20b", "qwen3.6-27b", "qwen3-6-27b"]
B = 10000
RNG_SEED = 5624
NOTES: list[str] = []
MISMATCH: list[dict] = []
# Known reasons why a reported number cannot be reproduced exactly from per-problem files.
EXPLAIN = {
    ("t31_size_4b_14b", "A / medium 4B"): "4B rep1 has no per-problem data (failure list truncated); computed on reps 2-3; "
                                          "the reported 86.2 includes rep1 (80.7)",
    ("t33_gepa_4b", "A / medium"): "same 4B run as above: computed on reps 2-3 only",
    ("t33_gepa_4b", "GEPA (A, small val) / medium"): "one repeat's failure list is truncated; computed on 2 of 3 reps",
    ("t37_gemma_transfer", "hand-written recipes / Gemma small"): "only one run exists (64.7%); the report's 63 looks "
                                                                   "like a typo -> use 65",
}


# ----------------------------------------------------------------------------- loading

def _split_file(split: str) -> Path | None:
    for d in ("data", "data_final", "data/gh3", "data/bench"):
        p = ROOT / d / f"{split}.jsonl"
        if p.exists():
            return p
    return None


@lru_cache(maxsize=None)
def split_index(split: str) -> dict:
    """id -> (task, n_nodes) for a split file (only needed when a run has no scores.jsonl)."""
    p = _split_file(split)
    if p is None:
        return {}
    out = {}
    for line in open(p):
        r = json.loads(line)
        g = r.get("graph") or {}
        n = g.get("num_nodes") or g.get("n") or (len(g["nodes"]) if isinstance(g.get("nodes"), list) else None)
        out[r["id"]] = (r["task"], n)
    return out


@lru_cache(maxsize=None)
def load_run(d: str) -> dict | None:
    """One run directory -> {problem_id: (correct 0/1, task, n_nodes)}."""
    d = Path(d)
    sp = d / "scores.jsonl"
    if sp.exists():
        out = {}
        for line in sp.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                out[r["id"]] = (int(bool(r.get("correct"))), r.get("task") or r["id"].split("/")[0],
                                r.get("n_nodes"))
        return out or None
    sm = d / "summary.json"
    if sm.exists():  # older runs: per-problem correctness = all problems minus the failure list
        s = json.loads(sm.read_text())
        idx = split_index(s["split"])
        if not idx or not isinstance(s.get("failures"), list):
            return None
        fail = {f["id"] for f in s["failures"]}
        n_ok = round(s["overall"]["accuracy"] * s["n"])
        if len(idx) != s["n"] or s["n"] - len(fail) != n_ok:
            NOTES.append(f"summary-only run {d.relative_to(ROOT)}: failure list does not match accuracy; skipped")
            return None
        return {i: (int(i not in fail), t, n) for i, (t, n) in idx.items()}
    return None


@lru_cache(maxsize=None)
def _csv4b() -> dict:
    runs = defaultdict(dict)
    if not CSV4B.exists():
        return {}
    with open(CSV4B) as f:
        for r in csv.DictReader(f):
            if r["model"] != "4B":
                continue
            runs[(r["harness"], r["split"], r["rep"])][r["id"]] = (int(r["correct"] == "True"), r["task"],
                                                                   int(r["n_nodes"]))
    return dict(runs)


def runs_for(src) -> list[dict]:
    """A source spec -> list of runs (one dict per repeat).

    src is a glob pattern relative to ROOT (each match = one repeat), 'csv4b:<harness>:<split>',
    or a list of such specs (concatenated), or ('first', [spec, spec, ...]) = first spec with data.
    """
    if isinstance(src, tuple) and src[0] == "first":
        for s in src[1]:
            r = runs_for(s)
            if r:
                return r
        return []
    if isinstance(src, list):
        return [r for s in src for r in runs_for(s)]
    if src.startswith("csv4b:"):
        _, h, sp = src.split(":")
        return [v for (hh, ss, _), v in sorted(_csv4b().items()) if hh == h and ss == sp]
    out = []
    for d in sorted(glob.glob(str(ROOT / src))):
        r = load_run(d)
        if r:
            out.append(r)
    return out


def task_ok(task: str, filt) -> bool:
    if filt is None:
        return True
    if filt == FIVE:
        return task != "reachability"
    return task == filt


# ----------------------------------------------------------------------------- statistics

class Cell:
    """Per-problem scores of one condition (harness x split x model), repeats averaged."""

    def __init__(self, src, filt=None):
        self.src = src
        runs = runs_for(src)
        self.reps = len(runs)
        self.w = None  # optional per-problem weights (pooled cells)
        self.p = {}
        self.meta = {}
        self.rep_acc = []
        if not runs:
            return
        ids = set.intersection(*[{i for i, v in r.items() if task_ok(v[1], filt)} for r in runs])
        allids = set.union(*[{i for i, v in r.items() if task_ok(v[1], filt)} for r in runs])
        if len(ids) < len(allids):
            NOTES.append(f"{src}: {len(allids) - len(ids)} problems not in every repeat were dropped")
        ids = sorted(ids)
        for i in ids:
            self.p[i] = float(np.mean([r[i][0] for r in runs]))
            self.meta[i] = runs[0][i][1:]
        self.rep_acc = [100 * float(np.mean([r[i][0] for i in ids])) for r in runs]

    @classmethod
    def pooled(cls, cells):
        """Several splits pooled into one condition (problem ids are unique per split)."""
        c = cls([])
        cells = [x for x in cells if x.ok]
        c.w = {}
        for x in cells:  # each split gets equal weight (= mean of the split accuracies)
            c.p.update(x.p)
            c.meta.update(x.meta)
            c.w.update({i: 1.0 / (len(cells) * x.n) for i in x.p})
        c.reps = min((x.reps for x in cells if x.ok), default=0)
        c.rep_acc = [] if not c.p else [float("nan")]
        return c

    @property
    def ok(self):
        return bool(self.p)

    @property
    def n(self):
        return len(self.p)

    @property
    def acc(self):
        if not self.p:
            return float("nan")
        if self.w:
            return 100 * float(sum(self.w[i] * v for i, v in self.p.items()))
        return 100 * float(np.mean(list(self.p.values())))

    def ci(self):
        if not self.p:
            return (float("nan"),) * 2
        v = np.array(list(self.p.values()))
        if self.w:
            v = np.array([self.w[i] * len(self.p) * x for i, x in self.p.items()])
        if self.reps <= 1 and not self.w:
            lo, hi = wilson_ci(int(round(v.sum())), len(v))
            return 100 * lo, 100 * hi
        return tuple(100 * x for x in boot_mean(v))

    def rep_sd(self):
        v = [x for x in self.rep_acc if not math.isnan(x)]
        return float(np.std(v, ddof=1)) if len(v) > 1 else float("nan")


def boot_mean(v: np.ndarray, b: int | None = None, seed: int = RNG_SEED):
    b = b or B
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(v), size=(b, len(v)))
    m = v[idx].mean(1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def compare(a: Cell, b: Cell) -> dict:
    """Paired comparison a - b on the problems both have."""
    ids = sorted(set(a.p) & set(b.p))
    if not ids:
        return dict(n=0, diff=float("nan"), lo=float("nan"), hi=float("nan"), p=float("nan"), test="-")
    x = np.array([a.p[i] for i in ids])
    y = np.array([b.p[i] for i in ids])
    d = x - y
    w = a.w or b.w
    if w:  # weighted mean difference = mean of (n * w_i * d_i)
        d = d * np.array([w[i] for i in ids]) * len(ids) / sum(w[i] for i in ids)
    lo, hi = boot_mean(d)
    if a.reps <= 1 and b.reps <= 1:
        r = mcnemar([bool(v) for v in x], [bool(v) for v in y])
        p, test = r["p_value"], "McNemar"
    else:
        p, test = paired_permutation(d, n_perm=B, seed=RNG_SEED), "perm"
    return dict(n=len(ids), diff=100 * d.mean(), lo=100 * lo, hi=100 * hi, p=p, test=test)


# ----------------------------------------------------------------------------- output helpers

def f1(x, nd=1):
    return "–" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{nd}f}"


def fp(p):
    if p is None or (isinstance(p, float) and math.isnan(p)):
        return "–"
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def write_csv(name, rows):
    if not rows:
        return
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(OUT / f"{name}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


class Raw(str):
    """A table cell that is already LaTeX (not escaped)."""


def tex_escape(s: str) -> str:
    if isinstance(s, Raw):
        return str(s)
    return (str(s).replace("\\", r"\textbackslash{}").replace("&", r"\&").replace("%", r"\%")
            .replace("_", r"\_").replace("#", r"\#").replace("→", r"$\rightarrow$").replace("−", "$-$")
            .replace("–", "--").replace("≤", r"$\le$").replace("×", r"$\times$").replace("†", r"$^\dagger$")
            .replace("±", r"$\pm$").replace("ρ", r"$\rho$"))


def write_tex(name, caption, header, rows, align=None, star=False, label=None, note=None):
    env = "table*" if star else "table"
    align = align or ("l" + "r" * (len(header) - 1))
    lines = [f"\\begin{{{env}}}[t]", "\\centering", "\\small" if star else "\\footnotesize",
             "\\setlength{\\tabcolsep}{4pt}"] + (["\\resizebox{\\textwidth}{!}{%"] if star else []) + [
             f"\\begin{{tabular}}{{{align}}}", "\\toprule",
             " & ".join(tex_escape(h) for h in header) + r" \\", "\\midrule"]
    for r in rows:
        if r == "MID":
            lines.append("\\midrule")
        else:
            lines.append(" & ".join(tex_escape(c) for c in r) + r" \\")
    lines += ["\\bottomrule", "\\end{tabular}" + ("}" if star else "")]
    cap = caption + (f" {note}" if note else "")
    lines += [f"\\caption{{{tex_escape(cap)}}}", f"\\label{{{label or 'tab:' + name}}}", f"\\end{{{env}}}"]
    (TEX / f"{name}.tex").write_text("\n".join(lines) + "\n")


def check(table, label, cell: Cell, reported):
    """Record reproduction of a reported number (flag if |diff| > 0.5 points)."""
    if reported is None:
        return
    if not cell.ok:
        MISMATCH.append(dict(table=table, cell=label, reported=reported, computed="missing", diff="", flag="MISSING"))
        return
    diff = cell.acc - reported
    tol = 0.5 if reported != round(reported) or reported in (0, 100) else 0.5 + 0.5  # integers were rounded
    flag = "MISMATCH" if abs(diff) > tol else "ok"
    if flag != "ok" and (table, label) in EXPLAIN:
        flag = "explained"
    MISMATCH.append(dict(table=table, cell=label, reported=reported, computed=round(cell.acc, 1),
                         diff=round(diff, 1), flag=flag, reason=EXPLAIN.get((table, label), "")))


# ----------------------------------------------------------------------------- table builder

def ci_table(name, title, rows, cols, cells, reported=None, comparisons=(), caption="", star=False):
    """rows x cols grid of Cells with CIs + a list of paired comparisons (Holm within the table).

    cells[(row, col)] = Cell; reported[(row, col)] = number in the progress report (or absent).
    comparisons = [(label, (rowA, colA), (rowB, colB))].
    """
    reported = reported or {}
    out_rows, tex_rows = [], []
    for r in rows:
        tr = [r]
        for c in cols:
            cell = cells.get((r, c))
            if cell is None or not cell.ok:
                tr.append("pending" if cell is not None else "")
                out_rows.append(dict(row=r, col=c, acc="", ci_lo="", ci_hi="", n=0, reps=0, rep_sd=""))
                check(name, f"{r} / {c}", cell or Cell([]), reported.get((r, c)))
                continue
            lo, hi = cell.ci()
            out_rows.append(dict(row=r, col=c, acc=round(cell.acc, 2), ci_lo=round(lo, 1), ci_hi=round(hi, 1),
                                 n=cell.n, reps=cell.reps, rep_sd=round(cell.rep_sd(), 2)
                                 if not math.isnan(cell.rep_sd()) else ""))
            tr.append(Raw(f"{cell.acc:.1f}" + (r"$^\dagger$" if cell.reps == 1 else "")
                          + f" {{\\scriptsize [{lo:.0f}, {hi:.0f}]}}"))
            check(name, f"{r} / {c}", cell, reported.get((r, c)))
        tex_rows.append(tr)
    write_csv(name, out_rows)
    comp_rows = []
    res = []
    for lab, ka, kb in comparisons:
        a, b = cells.get(ka), cells.get(kb)
        if a is None or b is None or not a.ok or not b.ok:
            res.append(None)
            continue
        res.append(compare(a, b))
    ps = [r["p"] for r in res if r is not None and not math.isnan(r["p"])]
    adj = iter(holm(ps)) if ps else iter([])
    for (lab, ka, kb), r in zip(comparisons, res):
        if r is None:
            comp_rows.append(dict(table=name, comparison=lab, n=0, diff="pending"))
            continue
        pa = next(adj) if not math.isnan(r["p"]) else float("nan")
        comp_rows.append(dict(table=name, comparison=lab, n=r["n"], diff=round(r["diff"], 1),
                              diff_lo=round(r["lo"], 1), diff_hi=round(r["hi"], 1), test=r["test"],
                              p=r["p"], p_holm=pa, sig=("yes" if pa < 0.05 else "no")))
    if comp_rows:
        write_csv(name + "_tests", comp_rows)
        write_tex(name + "_tests", f"{title}: paired tests (difference in points, 95% CI, Holm-adjusted p).",
                  ["Comparison", "n", "Diff.", "95% CI", "p (Holm)"],
                  [[c["comparison"], str(c["n"]), f1(c.get("diff")) if c["n"] else "pending",
                    f"[{f1(c.get('diff_lo'))}, {f1(c.get('diff_hi'))}]" if c["n"] else "",
                    fp(c.get("p_holm")) if c["n"] else ""] for c in comp_rows], align="lrrrr")
    write_tex(name, f"{title}. Accuracy (%) with 95% CI (cluster bootstrap over problems; † single run, Wilson).",
              [""] + list(cols), tex_rows, star=star or len(cols) > 3)
    ALL_TESTS.extend(comp_rows)
    return out_rows, comp_rows


ALL_TESTS: list[dict] = []
SEED_TESTS: list[dict] = []


# ----------------------------------------------------------------------------- the tables

def g(*parts):
    return "/".join(parts)


def t_size_4b_14b():
    splits = ["test_small", "test_medium", "test_large", "test_stress"]
    names = {"test_small": "small", "test_medium": "medium", "test_large": "large", "test_stress": "stress"}
    H = {"A": "baseline_a", "B": "baseline_b", "B v2": "baseline_b_v2"}
    rep = {("A", "4B"): [89.3, 86.2, 84.3, 66.0], ("A", "14B"): [92.9, 88.2, 87.7, 66.7],
           ("B", "4B"): [94.4, 92.0, 90.7, 74.5], ("B", "14B"): [97.6, 94.2, 82.0, 63.3],
           ("B v2", "4B"): [95.8, 90.7, 85.3, 73.3], ("B v2", "14B"): [99.8, 94.7, 96.0, 66.0]}
    cells, reported, comps = {}, {}, []
    cols = [f"{names[s]} {m}" for s in splits for m in ("4B", "14B")]
    for r, h in H.items():
        for k, s in enumerate(splits):
            cells[(r, f"{names[s]} 4B")] = Cell(f"csv4b:{h}:{s}")
            cells[(r, f"{names[s]} 14B")] = Cell(g(H14, "E2_repeats", h, "rep*", s))
            reported[(r, f"{names[s]} 4B")] = rep[(r, "4B")][k]
            reported[(r, f"{names[s]} 14B")] = rep[(r, "14B")][k]
            comps.append((f"{r}, {names[s]}: 14B − 4B", (r, f"{names[s]} 14B"), (r, f"{names[s]} 4B")))
    return ci_table("t31_size_4b_14b", "Qwen3-4B vs Qwen3-14B by graph size (3 repeats)", list(H), cols,
                    cells, reported, comps, star=True)


def t_14b_32b():
    H = {"A": "baseline_a", "B": "baseline_b", "B v2": "baseline_b_v2", "RRSI (A, med. val)": "rrsi_baseline_a_valmed"}
    rep = {("A", "large30"): (84.0, 87.3), ("A", "stress30"): (77.6, 75.6), ("B", "large30"): (78.9, 76.2),
           ("B", "stress30"): (74.7, 71.3), ("B v2", "large30"): (92.9, 90.9), ("B v2", "stress30"): (76.7, 83.6),
           ("RRSI (A, med. val)", "large30"): (95.8, 85.3), ("RRSI (A, med. val)", "stress30"): (89.6, 72.7),
           ("S w/o check helpers", "large30"): (99.6, 93.6), ("S w/o check helpers", "stress30"): (98.1, 93.3)}
    cells, reported, comps = {}, {}, []
    rows = list(H) + ["S w/o check helpers", "S (fixed)"]
    cols = ["large30 14B", "large30 32B", "stress30 14B", "stress30 32B"]
    for r in rows:
        for s in ("large30", "stress30"):
            sp = f"test_{s}"
            if r in H:
                c14 = Cell(g(H14, "E18_big_splits", "rep*", H[r], sp), FIVE)
                c32 = Cell(g("results/qwen3-32b/scaling", H[r], sp, "rep*"), FIVE)
            elif r == "S w/o check helpers":
                src14 = [g(H14, "E16_scale/rep*/baseline_c_scale_no_verify", sp)]
                if s == "stress30":
                    src14.append(g(H14, "E16b_verify_fix/rep*/baseline_c_scale_no_verify", sp))
                c14 = Cell(src14, FIVE)
                c32 = Cell(g("results/qwen3-32b/scaling/baseline_c_scale_no_verify", sp, "rep*"), FIVE)
            else:  # fixed S: 14B stress30 from E16c; 32B rerun (pending until it lands)
                c14 = Cell(g(H14, "E16c_verify_fix2/rep*/baseline_c_scale", sp), FIVE) if s == "stress30" else None
                c32 = Cell(("first", [g("results/qwen3-32b/scaling/baseline_c_scale_fixed", sp, "rep*"),
                                      g("results/qwen3-32b/scaling/baseline_c_scale_fixed", "rep*", sp)]), FIVE)
            if c14 is not None:
                cells[(r, f"{s} 14B")] = c14
            cells[(r, f"{s} 32B")] = c32
            if (r, s) in rep:
                reported[(r, f"{s} 14B")], reported[(r, f"{s} 32B")] = rep[(r, s)]
            comps.append((f"{r}, {s}: 32B − 14B", (r, f"{s} 32B"), (r, f"{s} 14B")))
    return ci_table("t31_14b_32b", "Qwen3-14B vs Qwen3-32B, same harnesses (5 tasks)", rows, cols, cells,
                    reported, comps)


def t_ablation():
    E16c = g(H14, "E16c_verify_fix2/rep*")
    src = {"B v2": g(H14, "E18_big_splits/rep*/baseline_b_v2/test_stress30"),
           "S (scale-aware)": g(E16c, "baseline_c_scale/test_stress30"),
           "S w/o size-aware rules": g(E16c, "baseline_c_scale_no_size_aware/test_stress30"),
           "S w/o answer file": g(E16c, "baseline_c_scale_no_answer_file/test_stress30"),
           "S w/o never-empty": g(E16c, "baseline_c_scale_no_never_empty/test_stress30"),
           "S w/o check helpers": [g(H14, "E16_scale/rep*/baseline_c_scale_no_verify/test_stress30"),
                                   g(H14, "E16b_verify_fix/rep*/baseline_c_scale_no_verify/test_stress30")]}
    rep = [76.7, 100.0, 68.2, 97.6, 99.8, 98.1]
    cells = {(r, "stress30"): Cell(s, FIVE) for r, s in src.items()}
    reported = {(r, "stress30"): v for r, v in zip(src, rep)}
    comps = [(f"S − {r}", ("S (scale-aware)", "stress30"), (r, "stress30")) for r in src if r != "S (scale-aware)"]
    out = ci_table("t32_ablation", "Scale-aware harness S and its ablation (Qwen3-14B, stress30, 5 tasks)",
                   list(src), ["stress30"], cells, reported, comps)
    # per task
    tasks = ["shortest_path", "connected_components", "cycle_detection", "diameter", "max_clique"]
    short = {"shortest_path": "path", "connected_components": "comp.", "cycle_detection": "cycle",
             "diameter": "diam.", "max_clique": "clique"}
    src2 = {"A": g(H14, "E18_big_splits/rep*/baseline_a/test_stress30"),
            "B": g(H14, "E18_big_splits/rep*/baseline_b/test_stress30"), **{k: src[k] for k in
            ["B v2", "S (scale-aware)", "S w/o size-aware rules", "S w/o answer file"]}}
    rep2 = {"A": [93, 100, 92, 73, 29], "B": [93, 100, 88, 64, 28], "B v2": [93, 93, 89, 62, 46],
            "S (scale-aware)": [100] * 5, "S w/o size-aware rules": [100, 100, 67, 48, 27],
            "S w/o answer file": [99, 97, 97, 97, 99]}
    cells2, reported2 = {}, {}
    for r, s in src2.items():
        for k, t in enumerate(tasks):
            cells2[(r, short[t])] = Cell(s, t)
            reported2[(r, short[t])] = rep2[r][k]
    comps2 = [(f"S − B v2, {short[t]}", ("S (scale-aware)", short[t]), ("B v2", short[t])) for t in tasks]
    ci_table("t32_per_task", "Per-task accuracy on stress30 (Qwen3-14B, 3 repeats)", list(src2),
             [short[t] for t in tasks], cells2, reported2, comps2, star=True)
    # dev-only ablation (harness choice without test data)
    dev = {"S": "baseline_c_scale", "S w/o size-aware rules": "baseline_c_scale_no_size_aware",
           "S w/o answer file": "baseline_c_scale_no_answer_file", "S w/o never-empty": "baseline_c_scale_no_never_empty",
           "S w/o check helpers": "baseline_c_scale_no_verify"}
    repd = {"S w/o size-aware rules": 72.4, "S w/o answer file": 86.0, "S w/o never-empty": 92.8,
            "S w/o check helpers": 99.7}
    cells3, reported3 = {}, {}
    for r, h in dev.items():
        for sp in ("val", "val_medium", "gh3_dev_large"):
            cells3[(r, sp)] = Cell(g(H14, "E19_scale_dev", h, sp, "rep*"))
        cells3[(r, "all dev")] = Cell.pooled([cells3[(r, sp)] for sp in ("val", "val_medium", "gh3_dev_large")])
        if r in repd:
            reported3[(r, "all dev")] = repd[r]
    comps3 = [(f"S − {r}, all dev", ("S", "all dev"), (r, "all dev")) for r in dev if r != "S"]
    ci_table("t32_ablation_dev", "Ablation on development splits only (Qwen3-14B, 3 repeats; S here = before the "
             "check-helper fixes)", list(dev), ["val", "val_medium", "gh3_dev_large", "all dev"], cells3, reported3, comps3)
    return out


def t_optimizers():
    E18 = g(H14, "E18_big_splits/rep*")
    src = {"A (start)": g(E18, "baseline_a/test_stress30"),
           "SkillOpt (A, med. val)": g(E18, "skillopt_baseline_a_valmed/test_stress30"),
           "GEPA (A, med. val)": g(E18, "gepa_baseline_a_valmed/test_stress30"),
           "RRSI (A, med. val)": g(E18, "rrsi_baseline_a_valmed/test_stress30")}
    rep = {"A (start)": (77.6, 29), "SkillOpt (A, med. val)": (90.4, 94), "GEPA (A, med. val)": (88.0, 94),
           "RRSI (A, med. val)": (89.6, 92)}
    cells, reported = {}, {}
    for r, s in src.items():
        cells[(r, "stress30")] = Cell(s, FIVE)
        cells[(r, "max clique")] = Cell(s, "max_clique")
        reported[(r, "stress30")], reported[(r, "max clique")] = rep[r]
    comps = [(f"{r} − A", (r, "stress30"), ("A (start)", "stress30")) for r in list(src)[1:]]
    comps += [(f"{r} − A, max clique", (r, "max clique"), ("A (start)", "max clique")) for r in list(src)[1:]]
    out = ci_table("t33_optimizers_medval", "Optimizers with medium-graph validation (Qwen3-14B, start A, "
                   "stress30, 5 tasks, 3 test repeats)", list(src), ["stress30", "max clique"], cells, reported, comps)
    # 4B GEPA with small validation (overfitting)
    G4 = g(EXP4, "E3_optimizers_gepafix/eval")
    src4 = {"A": {"small": g(EXP4, "E1_heldout/baseline_a/rep*"), "medium": "csv4b:baseline_a:test_medium",
                  "large": "csv4b:baseline_a:test_large", "stress": "csv4b:baseline_a:test_stress"},
            "GEPA (A, small val)": {k: g(G4, "gepafix_baseline_a", sp, "rep*") for k, sp in
                                    [("small", "test_small_fresh"), ("medium", "test_medium"), ("large", "test_large"),
                                     ("stress", "test_stress")]},
            "B": {"small": g(EXP4, "E1_heldout/baseline_b/rep*"), "medium": "csv4b:baseline_b:test_medium",
                  "large": "csv4b:baseline_b:test_large", "stress": "csv4b:baseline_b:test_stress"},
            "GEPA (B, small val)": {k: g(G4, "gepafix_baseline_b", sp, "rep*") for k, sp in
                                    [("small", "test_small_fresh"), ("medium", "test_medium"), ("large", "test_large"),
                                     ("stress", "test_stress")]}}
    rep4 = {"A": [88.4, 86.2, 84.3, 66.0], "GEPA (A, small val)": [84.4, 85.6, 80.3, 66.7],
            "B": [93.8, 92.0, 90.7, 74.5], "GEPA (B, small val)": [91.8, 90.7, 85.7, 68.7]}
    cols = ["small", "medium", "large", "stress"]
    cells4 = {(r, c): Cell(s[c]) for r, s in src4.items() for c in cols}
    for r in src4:  # all four test sizes pooled, each size weighted equally
        cells4[(r, "all sizes")] = Cell.pooled([cells4[(r, c)] for c in cols])
    reported4 = {(r, c): rep4[r][k] for r in src4 for k, c in enumerate(cols)}
    comps4 = [(f"GEPA from {x} − {x}, {c}", (f"GEPA ({x}, small val)", c), (x, c)) for x in ("A", "B")
              for c in cols + ["all sizes"]]
    ci_table("t33_gepa_4b", "Qwen3-4B GEPA with small-graph validation (3 test repeats)", list(src4),
             cols + ["all sizes"], cells4, reported4, comps4)
    return out


def t_router():
    """Specialists and routers (6 tasks). Routed runs are rebuilt from per-problem results (E21 logic)."""
    sys.path.insert(0, str(ROOT / "scripts/bk"))
    try:
        import e21_router_analyze as R  # noqa: E402
    except Exception as e:  # pragma: no cover
        NOTES.append(f"router: could not import e21_router_analyze ({e})")
        return
    idx = {}
    for s in R.DEV + R.TEST:
        for r in R.records(s):
            idx[(s, r["id"])] = r
    dev = {h: {} for h in R.LIB}
    for h in R.LIB:
        for s in R.DEV:
            x = R.load(R.dev_dir(h, s))
            if x:
                dev[h].update({(s, k): v for k, v in x.items()})
    lib = [h for h in R.LIB if dev[h]]
    cell_of = lambda s, rid: (idx[(s, rid)]["task"], R.gclass(s, rid, idx))  # noqa: E731
    overall = {h: np.mean(list(dev[h].values())) for h in lib}
    best_single = max(overall, key=overall.get)
    per_cell = defaultdict(dict)
    for h in lib:
        acc = defaultdict(list)
        for (s, rid), v in dev[h].items():
            acc[cell_of(s, rid)].append(v)
        for c, v in acc.items():
            per_cell[c][h] = np.mean(v)
    learned = {c: max(v, key=v.get) for c, v in per_cell.items()}

    def rule(t, c, suf=""):
        if t == "max_clique":
            return "spec_clique" + suf
        if suf == "_valmed":
            return "baseline_a"
        return ("spec_sparse" if c == "sparse" else "spec_dense") + suf

    pickers = {"rule router, small-val specialists": rule,
               "rule router, medium-val specialists": lambda t, c: rule(t, c, "_valmed"),
               "learned router": lambda t, c: learned.get((t, c), best_single)}
    cells, rows = {}, ["A"] + list(pickers) + ["S (fixed, single harness)"]
    reported = {("A", "stress30"): 80.6, ("rule router, small-val specialists", "stress30"): 25.4,
                ("rule router, medium-val specialists", "stress30"): 92.0, ("learned router", "stress30"): 97.6,
                ("S (fixed, single harness)", "stress30"): 100.0, ("A", "large30"): 86.7,
                ("rule router, small-val specialists", "large30"): 90.2,
                ("rule router, medium-val specialists", "large30"): 97.0, ("learned router", "large30"): 98.7}
    for s, col in (("test_large30", "large30"), ("test_stress30", "stress30")):
        routed = {name: [] for name in pickers}
        for r in (1, 2, 3):
            T = {h: R.load(R.test_dir(h, s, r)) for h in lib}
            T = {h: v for h, v in T.items() if v}
            if not T:
                continue
            ids = sorted(set.intersection(*[set(v) for v in T.values()]))
            for name, pick in pickers.items():
                run = {}
                for i in ids:
                    h = pick(*cell_of(s, i))
                    src = T.get(h, T.get(best_single))
                    run[i] = (int(bool(src.get(i, False))), idx[(s, i)]["task"], None)
                routed[name].append(run)
        for name, runs in routed.items():
            c = Cell([])
            c.reps = len(runs)
            ids = sorted(set.intersection(*[set(x) for x in runs])) if runs else []
            c.p = {i: float(np.mean([x[i][0] for x in runs])) for i in ids}
            c.rep_acc = [100 * float(np.mean([x[i][0] for i in ids])) for x in runs]
            cells[(name, col)] = c
        cells[("A", col)] = Cell(g(H14, "E18_big_splits/rep*/baseline_a", s))
        if col == "stress30":
            cells[("S (fixed, single harness)", col)] = Cell(g(H14, "E16c_verify_fix2/rep*/baseline_c_scale", s))
    comps = [("learned router − A", ("learned router", "stress30"), ("A", "stress30")),
             ("medium-val rule router − A", ("rule router, medium-val specialists", "stress30"), ("A", "stress30")),
             ("S − learned router", ("S (fixed, single harness)", "stress30"), ("learned router", "stress30")),
             ("small-val rule router − A", ("rule router, small-val specialists", "stress30"), ("A", "stress30"))]
    ci_table("t35_router", "Specialists and routing (Qwen3-14B, 6 tasks, 3 repeats)", rows, ["large30", "stress30"],
             cells, reported, comps)


def t_tools():
    rows = {"no tools (text only)": g(H14, "E2_tool_access/rep*/baseline_a_text/{s}"),
            "NetworkX, solvers blocked": g(H14, "E15_tool_ladder/rep*/baseline_a_nx_graph_only/{s}"),
            "Python, NetworkX blocked": g(H14, "E15_tool_ladder/rep*/baseline_a_py_nolib/{s}"),
            "full NetworkX": g(H14, "E2_tool_access/rep*/baseline_a_tools/{s}")}
    rep = {"no tools (text only)": [38, 8, 8, None], "NetworkX, solvers blocked": [72, 64, 59, 48],
           "Python, NetworkX blocked": [77, 75, 71, 61], "full NetworkX": [93, 88, 80, None]}
    splits = {"small": "test_small", "medium": "test_medium", "large": "test_large", "stress": "test_stress"}
    cells, reported = {}, {}
    for r, pat in rows.items():
        for k, (c, sp) in enumerate(splits.items()):
            cells[(r, c)] = Cell(pat.format(s=sp))
            if rep[r][k] is not None:
                reported[(r, c)] = rep[r][k]
    comps = [(f"plain Python − solvers blocked, {c}", ("Python, NetworkX blocked", c), ("NetworkX, solvers blocked", c))
             for c in splits]
    comps += [(f"full NetworkX − plain Python, {c}", ("full NetworkX", c), ("Python, NetworkX blocked", c))
              for c in ("small", "medium", "large")]
    comps += [(f"plain Python − no tools, {c}", ("Python, NetworkX blocked", c), ("no tools (text only)", c))
              for c in ("small", "medium", "large")]
    ci_table("t36_tool_ladder", "Tool ladder (Qwen3-14B, harness A, 3 repeats)", list(rows), list(splits), cells,
             reported, comps)
    # Python vs C
    E22 = g(H14, "E22_lang_lib")
    rows2 = {"Python + NetworkX": "baseline_b_v2", "Python, no library": "baseline_b_v2_py_nolib",
             "C, no library": "baseline_b_v2_c_nolib_ids", "C + small C graph library": "baseline_b_v2_c_lib_ids"}
    rep2 = {"Python + NetworkX": [99.3, 96.2, 96.5], "Python, no library": [79.6, 72.2, 71.5],
            "C, no library": [13.1, 13.3, 19.1]}
    cols = {"small": "test_small_fresh", "medium": "test_medium", "large30": "test_large30"}
    cells2, reported2 = {}, {}
    for r, h in rows2.items():
        for k, (c, sp) in enumerate(cols.items()):
            cells2[(r, c)] = Cell(g(E22, h, sp, "rep*"))
            if r in rep2:
                reported2[(r, c)] = rep2[r][k]
    comps2 = [(f"Python no-lib − C no-lib, {c}", ("Python, no library", c), ("C, no library", c)) for c in cols]
    comps2 += [(f"C + library − C no-lib, {c}", ("C + small C graph library", c), ("C, no library", c)) for c in cols]
    ci_table("t36_python_vs_c", "Python vs C (Qwen3-14B, harness B v2, 3 repeats)", list(rows2), list(cols),
             cells2, reported2, comps2)


GH3_ROWS = {"no-library start": ("first", ["{R}/runs/baseline_a_py_nolib/{s}/rep*"]),
            "hand-written recipes": ("first", ["{R}/runs_verify_fix/t1_s3/{s}/rep*", "{R}/runs/t1_s3/{s}/rep*"]),
            "SkillOpt output": ("first", ["{R}/runs/a_so_big6_val_r20_s1/{s}/rep*"]),
            "thinking mode on": ("first", ["{R}/runs/a_think8k/{s}/rep*"]),
            "full NetworkX + S": ("first", ["{R}/runs_verify_fix2/ref_fullnx_c_scale/{s}/rep*",
                                            "{R}/runs_verify_fix/ref_fullnx_c_scale/{s}/rep*",
                                            "{R}/runs/ref_fullnx_c_scale/{s}/rep*"])}


def gh3_src(row, R, s):
    kind, pats = GH3_ROWS[row]
    return (kind, [p.format(R=R, s=s) for p in pats])


def t_unseen():
    cols = {"main, small": "test_small_fresh", "main, stress30": "test_stress30", "unseen, small": "gh3_unseen_small",
            "unseen, large": "gh3_unseen_large", "unseen NP-hard": "gh3_unseen_np_medium"}
    rep = {"no-library start": [78, 71, 71, 82, 24], "hand-written recipes": [99, 99, 77, 90, 21],
           "SkillOpt output": [98, 89, 86, 86, 35], "thinking mode on": [95, 89, 85, 89, 40],
           "full NetworkX + S": [100, 100, 75, 81, 32]}
    cells, reported = {}, {}
    for r in GH3_ROWS:
        for k, (c, sp) in enumerate(cols.items()):
            cells[(r, c)] = Cell(gh3_src(r, GH3, sp))
            reported[(r, c)] = rep[r][k]
    comps = [("NetworkX+S − no-library, unseen small", ("full NetworkX + S", "unseen, small"), ("no-library start", "unseen, small")),
             ("NetworkX+S − no-library, unseen large", ("full NetworkX + S", "unseen, large"), ("no-library start", "unseen, large")),
             ("recipes − no-library, unseen small", ("hand-written recipes", "unseen, small"), ("no-library start", "unseen, small")),
             ("SkillOpt − no-library, unseen small", ("SkillOpt output", "unseen, small"), ("no-library start", "unseen, small")),
             ("SkillOpt − recipes, unseen small", ("SkillOpt output", "unseen, small"), ("hand-written recipes", "unseen, small")),
             ("recipes − no-library, main stress30", ("hand-written recipes", "main, stress30"), ("no-library start", "main, stress30"))]
    ci_table("t36_unseen", "Unseen tasks (Qwen3-14B, NetworkX blocked unless noted; *30 splits have 6 tasks; 3 repeats, † single run)",
             list(GH3_ROWS), list(cols), cells, reported, comps, star=True)


def t_gemma():
    QR = GH3
    GR = g(GEM, "gh3_crossmodel")
    rows = ["no-library start", "hand-written recipes", "SkillOpt output", "full NetworkX + S"]
    rep = {"no-library start": (78, 50, 71, 54), "hand-written recipes": (99, 63, 99, 61),
           "SkillOpt output": (98, 79, 89, 72), "full NetworkX + S": (100, 71, 100, 65)}
    cells, reported, comps = {}, {}, []
    for r in rows:
        for s, sp in (("small", "test_small_fresh"), ("stress30", "test_stress30")):
            cells[(r, f"Qwen {s}")] = Cell(gh3_src(r, QR, sp))
            cells[(r, f"Gemma {s}")] = Cell(gh3_src(r, GR, sp))
            comps.append((f"{r}, {s}: Gemma − Qwen", (r, f"Gemma {s}"), (r, f"Qwen {s}")))
        a, b, c, d = rep[r]
        reported.update({(r, "Qwen small"): a, (r, "Gemma small"): b, (r, "Qwen stress30"): c,
                         (r, "Gemma stress30"): d})
    ci_table("t37_gemma_transfer", "Harnesses built on Qwen3-14B run unchanged on Gemma-4-12B", rows,
             ["Qwen small", "Gemma small", "Qwen stress30", "Gemma stress30"], cells, reported, comps)
    # Gemma-tuned vs Qwen-tuned harness, both run on Gemma
    cols = {"small": "test_small_fresh", "medium": "test_medium", "large30": "test_large30",
            "stress30": "test_stress30", "unseen small": "gh3_unseen_small", "unseen medium": "gh3_unseen_medium",
            "unseen large": "gh3_unseen_large", "unseen NP-hard": "gh3_unseen_np_medium"}
    rows2 = {"no-library start": g(GR, "runs/baseline_a_py_nolib/{s}/rep*"),
             "SkillOpt, tuned on Qwen": g(GR, "runs/a_so_big6_val_r20_s1/{s}/rep*"),
             "SkillOpt, tuned on Gemma": g(GR, "runs/gemma_opt_so_big6_s2/{s}/rep*")}
    rep2 = {"no-library start": [50, 59, 56, 54, 61, 76, 71, 16], "SkillOpt, tuned on Qwen": [79, 82, 79, 72, 71, 79, 79, 42],
            "SkillOpt, tuned on Gemma": [96, 94, 84, 72, 78, 81, 80, 24]}
    cells2, reported2 = {}, {}
    for r, pat in rows2.items():
        for k, (c, sp) in enumerate(cols.items()):
            cells2[(r, c)] = Cell(pat.format(s=sp))
            reported2[(r, c)] = rep2[r][k]
    comps2 = [(f"Gemma-tuned − Qwen-tuned, {c}", ("SkillOpt, tuned on Gemma", c), ("SkillOpt, tuned on Qwen", c))
              for c in cols]
    ci_table("t37_gemma_optimized", "Optimizing on Gemma itself (Gemma-4-12B, 3 repeats)", list(rows2), list(cols),
             cells2, reported2, comps2, star=True)


# ----------------------------------------------------------------------------- regression

def gee_slopes(data_rows, name, title, group_col="harness", ref=None, contrast=None):
    """Logistic GEE: correct ~ C(group) * log2n + C(task), clustered by problem."""
    try:
        import pandas as pd
        import statsmodels.api as sm
        import statsmodels.formula.api as smf
    except ImportError:
        NOTES.append("statsmodels/pandas missing: GEE skipped")
        return []
    df = pd.DataFrame(data_rows)
    df = df.dropna(subset=["n_nodes"])
    df["log2n"] = np.log2(df["n_nodes"].astype(float))
    df["log2n_c"] = df["log2n"] - df["log2n"].mean()
    groups = list(dict.fromkeys(df[group_col]))
    out = []
    # per-group slope (separate fits: robust to quasi-separation in one group)
    for gname in groups:
        d = df[df[group_col] == gname]
        nfail = int((d["correct"] == 0).sum())
        if nfail < 3 or d["log2n"].nunique() < 2:
            out.append(dict(model=name, group=gname, n_obs=len(d), failures=nfail, or_per_doubling="",
                            ci_lo="", ci_hi="", p="", note="too few failures to fit"))
            continue
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                m = smf.gee("correct ~ log2n_c + C(task)", groups="pid", data=d, family=sm.families.Binomial(),
                            cov_struct=sm.cov_struct.Exchangeable()).fit()
            b, se = m.params["log2n_c"], m.bse["log2n_c"]
            out.append(dict(model=name, group=gname, n_obs=len(d), failures=nfail,
                            or_per_doubling=round(math.exp(b), 3), ci_lo=round(math.exp(b - 1.96 * se), 3),
                            ci_hi=round(math.exp(b + 1.96 * se), 3), p=float(m.pvalues["log2n_c"]), note=""))
        except Exception as e:  # pragma: no cover
            out.append(dict(model=name, group=gname, n_obs=len(d), failures=nfail, note=f"fit failed: {e}"))
    # interaction test(s): does the slope differ between two groups?
    if contrast:
        for ga, gb in contrast:
            d = df[df[group_col].isin([ga, gb])].copy()
            d["is_a"] = (d[group_col] == ga).astype(int)
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    m = smf.gee("correct ~ is_a * log2n_c + C(task)", groups="pid", data=d,
                                family=sm.families.Binomial(), cov_struct=sm.cov_struct.Exchangeable()).fit()
                b, se = m.params["is_a:log2n_c"], m.bse["is_a:log2n_c"]
                out.append(dict(model=name, group=f"slope ratio {ga} / {gb}", n_obs=len(d),
                                or_per_doubling=round(math.exp(b), 3), ci_lo=round(math.exp(b - 1.96 * se), 3),
                                ci_hi=round(math.exp(b + 1.96 * se), 3), p=float(m.pvalues["is_a:log2n_c"]),
                                note="GEE interaction (may be unstable if one group has ~no failures)"))
            except Exception as e:  # pragma: no cover
                out.append(dict(model=name, group=f"slope ratio {ga} / {gb}", note=f"fit failed: {e}"))
            # distribution-free check: gap (small - stress30) difference, cluster bootstrap
            out.append(gap_of_gaps(df, group_col, ga, gb, name))
    return out


def gap_of_gaps(df, group_col, ga, gb, name):
    """Accuracy drop from the smallest to the largest split, compared between two groups (bootstrap)."""
    res = {}
    for gname in (ga, gb):
        d = df[df[group_col] == gname]
        lo_s, hi_s = d["split"].map(SIZE_ORDER).min(), d["split"].map(SIZE_ORDER).max()
        sm_ = d[d["split"].map(SIZE_ORDER) == lo_s].groupby("pid")["correct"].mean().to_numpy()
        lg_ = d[d["split"].map(SIZE_ORDER) == hi_s].groupby("pid")["correct"].mean().to_numpy()
        res[gname] = (sm_, lg_)
    rng = np.random.default_rng(RNG_SEED)
    draws = []
    for _ in range(min(B, 5000)):
        v = []
        for gname in (ga, gb):
            s_, l_ = res[gname]
            v.append(s_[rng.integers(0, len(s_), len(s_))].mean() - l_[rng.integers(0, len(l_), len(l_))].mean())
        draws.append(v[0] - v[1])
    obs = [(res[x][0].mean() - res[x][1].mean()) for x in (ga, gb)]
    draws = np.array(draws)
    p = 2 * min((draws <= 0).mean(), (draws >= 0).mean())
    return dict(model=name, group=f"drop small→largest: {ga} {100*obs[0]:.1f} vs {gb} {100*obs[1]:.1f} pts",
                n_obs="", or_per_doubling=round(100 * (obs[0] - obs[1]), 1),
                ci_lo=round(100 * np.percentile(draws, 2.5), 1), ci_hi=round(100 * np.percentile(draws, 97.5), 1),
                p=float(max(p, 1 / len(draws))), note="difference of drops in points (bootstrap); not an odds ratio")


SIZE_ORDER = {"test_small": 0, "test_small_fresh": 0, "test_medium": 1, "test_large": 2, "test_large30": 2,
              "test_stress": 3, "test_stress30": 3}


def rows_long(src, label, model, split, filt=FIVE):
    out = []
    for k, run in enumerate(runs_for(src)):
        for pid, (c, t, n) in run.items():
            if task_ok(t, filt):
                out.append(dict(harness=label, model=model, split=split, rep=k, pid=f"{model}|{pid}", task=t,
                                n_nodes=n, correct=c))
    return out


def s14_sources():
    """14B sources per harness and split for the size regression (5 tasks)."""
    E18 = g(H14, "E18_big_splits/rep*")
    src = {}
    for lab, h in (("A", "baseline_a"), ("B", "baseline_b"), ("B v2", "baseline_b_v2")):
        src[lab] = {"test_small_fresh": g(H14, "E1_heldout", h, "rep*"),
                    "test_medium": g(H14, "E2_repeats", h, "rep*/test_medium"),
                    "test_large30": g(E18, h, "test_large30"), "test_stress30": g(E18, h, "test_stress30")}
    src["S"] = {"test_small_fresh": g(H14, "E16c_verify_fix2/rep*/baseline_c_scale/test_small_fresh"),
                "test_medium": g(H14, "E16_scale/rep*/baseline_c_scale/test_medium"),
                "test_large30": g(H14, "E16_scale/rep*/baseline_c_scale/test_large30"),
                "test_stress30": g(H14, "E16c_verify_fix2/rep*/baseline_c_scale/test_stress30")}
    src["S w/o check helpers"] = {sp: [g(H14, "E16_scale/rep*/baseline_c_scale_no_verify", sp)] +
                                  ([g(H14, "E16b_verify_fix/rep*/baseline_c_scale_no_verify", sp)]
                                   if sp in ("test_small_fresh", "test_stress30") else [])
                                  for sp in ("test_small_fresh", "test_medium", "test_large30", "test_stress30")}
    return src


def t_regression():
    data = []
    for lab, d in s14_sources().items():
        for sp, src in d.items():
            data += rows_long(src, lab, "qwen3-14b", sp)
    if not data:
        return
    res = gee_slopes(data, "qwen3-14b", "size slope", contrast=[("S", "B v2"), ("S w/o check helpers", "B v2")])
    # multi-model version (when new models exist): same 4 harnesses x 4 splits
    multi = list(data)
    for model, srcs in model_sources().items():
        for lab, d in srcs.items():
            for sp, src in d.items():
                multi += rows_long(src, lab, model, sp)
    models = sorted({r["model"] for r in multi})
    if len(models) > 1:
        for m in models:
            if m == "qwen3-14b":
                continue
            sub = [r for r in multi if r["model"] == m]
            if sub:
                res += gee_slopes(sub, m, "size slope", contrast=[("S", "B v2")] if
                                  {"S", "B v2"} <= {r["harness"] for r in sub} else None)
    write_csv("t_regression_size_slope", res)
    tex = []
    for r in res:
        if r.get("or_per_doubling", "") == "":
            tex.append([r["model"], r["group"], "–", "–", r.get("note", "")])
            continue
        is_gap = "drop" in str(r["group"])
        tex.append([r["model"], r["group"], f"{r['or_per_doubling']}",
                    f"[{r['ci_lo']}, {r['ci_hi']}]", fp(r.get("p")) + (" (pts)" if is_gap else "")])
    write_tex("t_regression_size_slope", "How fast accuracy falls with graph size: odds ratio per doubling of the "
              "node count (logistic GEE clustered by problem, task as covariate; 1 = no drop). Gap rows: difference "
              "between harnesses in the small-to-largest accuracy drop, in points (bootstrap).",
              ["Model", "Harness / contrast", "OR or diff.", "95% CI", "p"], tex, align="llrrr", star=True)
    return res


def model_sources():
    """New models (picked up automatically): results/<model>/** with harness/split/rep in the path."""
    out = {}
    names = {"baseline_a": "A", "baseline_b": "B", "baseline_b_v2": "B v2", "baseline_c_scale": "S"}
    roots = [ROOT / "results" / m for m in NEW_MODELS] + [ROOT / "results/qwen3-32b/scaling"]
    for root in roots:
        if not root.exists():
            continue
        model = "qwen3-32b" if "qwen3-32b" in str(root) else root.name
        found = defaultdict(lambda: defaultdict(list))
        for f in root.glob("**/scores.jsonl"):
            parts = f.parent.relative_to(root).parts
            split = next((p for p in parts if p in SIZE_ORDER), None)
            harness = next((p for p in reversed(parts) if p in names or p == "baseline_c_scale_fixed"), None)
            if split is None or harness is None:
                continue
            if harness == "baseline_c_scale_fixed":
                harness = "baseline_c_scale"
            elif harness == "baseline_c_scale" and model == "qwen3-32b":
                continue  # 32B ran the buggy-helper S; only the fixed rerun counts as S
            found[names[harness]][split].append(str(f.parent.relative_to(ROOT)))
        if found:
            out[model] = {h: {sp: v for sp, v in d.items()} for h, d in found.items()}
    return out


def t_models():
    """Accuracy table for every model x harness x size (new models appear when their runs land)."""
    cols = ["test_small_fresh", "test_medium", "test_large30", "test_stress30"]
    short = {"test_small_fresh": "small", "test_medium": "medium", "test_large30": "large30", "test_stress30": "stress30"}
    allsrc = {"qwen3-14b": s14_sources()}
    allsrc.update(model_sources())
    cells, rows = {}, []
    for model, srcs in allsrc.items():
        for h in ("A", "B", "B v2", "S"):
            if h not in srcs:
                continue
            r = f"{model} / {h}"
            rows.append(r)
            for sp in cols:
                if sp in srcs[h]:
                    cells[(r, short[sp])] = Cell(srcs[h][sp], FIVE)
    comps = []
    for model in allsrc:
        if model == "qwen3-14b":
            continue
        for h in ("A", "B", "B v2", "S"):
            comps.append((f"{h}, stress30: {model} − qwen3-14b", (f"{model} / {h}", "stress30"),
                          (f"qwen3-14b / {h}", "stress30")))
    ci_table("t_models_by_size", "All models with the hand-written harnesses (5 tasks, 3 repeats; 14B S medium/large30 "
             "= before the check-helper fixes)", rows, [short[c] for c in cols], cells, None, comps, star=True)


# ----------------------------------------------------------------------------- optimizer seeds

SEED_RE = re.compile(r"^(?P<method>skillopt|gepa|rrsi)_(?P<start>baseline_a|baseline_b)"
                     r"(?:_(?P<val>small|valmed))?(?:_(?:s|seed)(?P<seed>\d+))?$")
ORIGINAL_SEEDS = {None, "1", "5624"}  # the E3 runs used --seed 5624; they are "seed 1" here


def seed_key(mm):
    return 1 if mm["seed"] in ORIGINAL_SEEDS else int(mm["seed"])


def t_seeds():
    """Small-val vs medium-val optimizers over seeds. Seed 1 = the existing runs; more seeds from
    results/qwen3-14b/harness_study/E19_optimizer_seeds (any layout with <method>_<start>[_valmed]_s<k>,
    a split directory and rep<r> directories)."""
    found = defaultdict(list)  # (method, val, seed, split) -> [run dirs]
    # seed 1 (existing): E3_optimizers evals on the original test splits, E18 for stress30 (valmed only)
    for m in ("skillopt", "gepa", "rrsi"):
        for val, suf in (("small", ""), ("medium", "_valmed")):
            for sp in ("test_small_fresh", "test_medium", "test_large", "test_stress"):
                found[(m, val, 1, sp)] = sorted(glob.glob(str(ROOT / H14 / f"E3_optimizers/eval_{m}_baseline_a{suf}/rep*/{sp}")))
            if suf:
                found[(m, val, 1, "test_stress30")] = sorted(glob.glob(str(ROOT / H14 / f"E18_big_splits/rep*/{m}_baseline_a_valmed/test_stress30")))
                found[(m, val, 1, "test_large30")] = sorted(glob.glob(str(ROOT / H14 / f"E18_big_splits/rep*/{m}_baseline_a_valmed/test_large30")))
    # an optimizer that accepted no edit returns its start harness: use A's own test runs for it
    A_RUNS = {"test_small_fresh": g(H14, "E1_heldout/baseline_a/rep*"),
              "test_medium": g(H14, "E2_repeats/baseline_a/rep*/test_medium"),
              "test_large": g(H14, "E2_repeats/baseline_a/rep*/test_large"),
              "test_stress": g(H14, "E2_repeats/baseline_a/rep*/test_stress"),
              "test_large30": g(H14, "E18_big_splits/rep*/baseline_a/test_large30"),
              "test_stress30": g(H14, "E18_big_splits/rep*/baseline_a/test_stress30")}
    unchanged = set()
    for m in ("skillopt", "gepa", "rrsi"):
        for val, suf in (("small", ""), ("medium", "_valmed")):
            if (ROOT / H14 / f"E3_optimizers/eval_{m}_baseline_a{suf}/UNCHANGED.json").exists():
                unchanged.add((m, val, 1))
    sroot = ROOT / H14 / "E19_optimizer_seeds"
    n_new = 0
    if sroot.exists():
        # only the eval job's UNCHANGED.json counts (a running optimizer may not have accepted an edit *yet*)
        for u in sroot.glob("**/UNCHANGED.json"):
            for part in u.parent.relative_to(sroot).parts:
                mm = SEED_RE.match(part[5:] if part.startswith("eval_") else part)
                if mm and mm["start"] == "baseline_a":
                    unchanged.add((mm["method"], "medium" if mm["val"] == "valmed" else "small", seed_key(mm)))
    for (m, val, seed) in sorted(unchanged):
        for sp, pat in A_RUNS.items():
            if not found.get((m, val, seed, sp)):
                found[(m, val, seed, sp)] = sorted(glob.glob(str(ROOT / pat)))
    NOTES.append("optimizer seeds: runs that accepted no edit (= harness A) are scored with A's runs: "
                 + ", ".join(f"{m}/{v}/s{sd}" for m, v, sd in sorted(unchanged)))
    if sroot.exists():
        for f in sroot.glob("**/scores.jsonl"):
            parts = f.parent.relative_to(sroot).parts
            split = next((p for p in parts if p.startswith("test_") or p in ("val", "val_medium")), None)
            mm = None
            for p in parts:
                p2 = p[5:] if p.startswith("eval_") else p
                mm = SEED_RE.match(p2) or mm
            if not split or not mm or mm["start"] != "baseline_a":
                continue
            seed = seed_key(mm)
            key = (mm["method"], "medium" if mm["val"] == "valmed" else "small", seed, split)
            if seed == 1 and key in found and found[key] and not any(str(sroot) in d for d in found[key]):
                continue  # the original run already covers this split
            found[key].append(str(f.parent))
            n_new += seed != 1
    rows = []
    per = defaultdict(dict)  # (method, val, split) -> seed -> Cell
    for (m, val, seed, sp), dirs in sorted(found.items()):
        if not dirs:
            continue
        c = Cell([str(Path(d).relative_to(ROOT)) for d in dirs], FIVE)
        if c.ok:
            per[(m, val, sp)][seed] = c
    splits = sorted({k[2] for k in per}, key=lambda s: SIZE_ORDER.get(s, 9))
    for (m, val, sp), seeds in sorted(per.items()):
        accs = [seeds[s].acc for s in sorted(seeds)]
        rows.append(dict(method=m, validation=val, split=sp, n_seeds=len(accs),
                         seeds=";".join(str(s) for s in sorted(seeds)),
                         per_seed=";".join(f"{a:.1f}" for a in accs), mean=round(float(np.mean(accs)), 1),
                         sd_over_seeds=round(float(np.std(accs, ddof=1)), 1) if len(accs) > 1 else ""))
    tests = []
    for sp in splits:
        for m in ("skillopt", "gepa", "rrsi", "pooled"):
            ms = ("skillopt", "gepa", "rrsi") if m == "pooled" else (m,)
            A_, B_ = defaultdict(list), defaultdict(list)
            sa, sb = [], []
            for mm in ms:
                for seed, c in per.get((mm, "medium", sp), {}).items():
                    sa.append(c.acc)
                    for i, v in c.p.items():
                        A_[i].append(v)
                for seed, c in per.get((mm, "small", sp), {}).items():
                    sb.append(c.acc)
                    for i, v in c.p.items():
                        B_[i].append(v)
            ids = sorted(set(A_) & set(B_))
            if not ids:
                continue
            d = np.array([np.mean(A_[i]) - np.mean(B_[i]) for i in ids])
            p = paired_permutation(d, n_perm=B, seed=RNG_SEED)
            lo, hi = boot_mean(d)
            welch = ""
            if len(sa) > 1 and len(sb) > 1:
                from scipy import stats as st
                welch = float(st.ttest_ind(sa, sb, equal_var=False).pvalue)
            tests.append(dict(split=sp, method=m, n_problems=len(ids), seeds_medium=len(sa), seeds_small=len(sb),
                              diff_medium_minus_small=round(100 * d.mean(), 1), ci_lo=round(100 * lo, 1),
                              ci_hi=round(100 * hi, 1), p_perm=p, p_welch_over_runs=welch))
    if tests:
        adj = holm([t["p_perm"] for t in tests])
        for t, a in zip(tests, adj):
            t["p_perm_holm"] = a
    status = "pending (only seed 1 exists)" if n_new == 0 else f"{n_new} new seed runs found"
    NOTES.append(f"optimizer seeds: {status}")
    write_csv("t_seeds_per_seed", rows)
    write_csv("t_seeds_tests", tests)
    write_tex("t_seeds", f"Optimizers from harness A with small vs medium validation (Qwen3-14B): mean ± sd over "
              f"optimizer seeds ({status}); test = medium − small, problems paired, Holm-adjusted.",
              ["Split", "Method", "Seeds (med/small)", "Medium − small", "95% CI", "p (Holm)"],
              [[t["split"].replace("test_", ""), t["method"], f"{t['seeds_medium']}/{t['seeds_small']}",
                f1(t["diff_medium_minus_small"]), f"[{f1(t['ci_lo'])}, {f1(t['ci_hi'])}]", fp(t["p_perm_holm"])]
               for t in tests], align="llrrrr", star=True)
    return status, tests


# ----------------------------------------------------------------------------- proxies

def t_proxies():
    D = ROOT / H14 / "E20_proxy"
    if not (D / "pool.csv").exists():
        NOTES.append("proxies: E20_proxy/pool.csv missing")
        return []
    from scipy.stats import spearmanr

    def acc(d):
        r = load_run(str(d))
        return (np.mean([v[0] for v in r.values()]) if r else None)

    lab = {r["cid"]: float(r["proxy_large_acc"]) for r in csv.DictReader(open(D / "labels.csv"))}
    items = []
    for r in csv.DictReader(open(D / "pool.csv")):
        if r["cid"] not in lab:
            continue
        items.append(dict(cid=r["cid"], mode=r["mode"], y=lab[r["cid"]],
                          opt_val=float(r["opt_val_acc"]) if r["opt_val_acc"] not in ("", "None") else None,
                          small=acc(D / "cheap" / r["cid"] / "val" / "rep1"),
                          medium=acc(D / "cheap" / r["cid"] / "val_medium" / "rep1")))
    out = []
    rng = np.random.default_rng(RNG_SEED)
    for sub in ("all", "fullnx"):
        S = [it for it in items if sub == "all" or it["mode"] == sub]
        for a, b in (("medium", "opt_val"), ("medium", "small"), ("opt_val", "small")):
            T = [it for it in S if it[a] is not None and it[b] is not None]
            y = np.array([t["y"] for t in T]); xa = np.array([t[a] for t in T]); xb = np.array([t[b] for t in T])
            ra, rb = spearmanr(xa, y)[0], spearmanr(xb, y)[0]
            draws = []
            for _ in range(min(B, 5000)):
                i = rng.integers(0, len(T), len(T))
                u, v = spearmanr(xa[i], y[i])[0], spearmanr(xb[i], y[i])[0]
                if not (math.isnan(u) or math.isnan(v)):
                    draws.append(u - v)
            draws = np.array(draws)
            p = 2 * min((draws <= 0).mean(), (draws >= 0).mean())
            out.append(dict(subset=sub, n=len(T), proxy_a=a, proxy_b=b, rho_a=round(ra, 3), rho_b=round(rb, 3),
                            diff=round(ra - rb, 3), ci_lo=round(float(np.percentile(draws, 2.5)), 3),
                            ci_hi=round(float(np.percentile(draws, 97.5)), 3), p_boot=float(max(p, 1 / len(draws)))))
    for r, rep in zip([o for o in out if o["subset"] == "all"][:2], ((0.566, 0.326), (0.566, 0.184))):
        for k, v in zip(("rho_a", "rho_b"), rep):
            ok = abs(r[k] - v) <= 0.01
            MISMATCH.append(dict(table="t34_proxies", cell=f"{r['proxy_a' if k == 'rho_a' else 'proxy_b']} (all)",
                                 reported=v, computed=r[k], diff=round(r[k] - v, 3), flag="ok" if ok else "MISMATCH"))
    write_csv("t34_proxy_differences", out)
    names = {"medium": "10 medium problems", "opt_val": "optimizer's val. score", "small": "10 small problems"}
    write_tex("t34_proxy_differences", "Is one cheap proxy better than another? Difference in Spearman correlation "
              "with large-graph accuracy (paired bootstrap over candidate harnesses).",
              ["Candidates", "Proxy A vs proxy B", "rho A", "rho B", "Diff. [95% CI]", "p"],
              [[f"{o['subset']} (n={o['n']})", f"{names[o['proxy_a']]} vs {names[o['proxy_b']]}", f"{o['rho_a']:.2f}",
                f"{o['rho_b']:.2f}", f"{o['diff']:+.2f} [{o['ci_lo']:+.2f}, {o['ci_hi']:+.2f}]", fp(o["p_boot"])]
               for o in out], align="llrrrr", star=True)
    return out


# ----------------------------------------------------------------------------- noise

def t_noise():
    """Run-to-run sd at temperature 0 and validation noise vs the optimizer's acceptance rule."""
    rows = []
    specs = {("14B", "A"): g(H14, "E2_repeats/baseline_a/rep*/{s}"), ("14B", "B"): g(H14, "E2_repeats/baseline_b/rep*/{s}"),
             ("14B", "B v2"): g(H14, "E2_repeats/baseline_b_v2/rep*/{s}")}
    for (m, h), pat in specs.items():
        for sp in ("test_small", "test_medium", "test_large", "test_stress"):
            c = Cell(pat.format(s=sp))
            if c.ok:
                rows.append(dict(source="E2_repeats", model=m, harness=h, split=sp, n=c.n, reps=c.reps,
                                 rep_accs=";".join(f"{a:.1f}" for a in c.rep_acc), sd=round(c.rep_sd(), 2),
                                 frac_problems_flipping=round(float(np.mean([0 < v < 1 for v in c.p.values()])), 3)))
    for h in ("baseline_a", "baseline_b", "baseline_b_v2"):
        for sp in ("test_large30", "test_stress30"):
            c = Cell(g(H14, "E18_big_splits/rep*", h, sp), FIVE)
            if c.ok:
                rows.append(dict(source="E18", model="14B", harness=h, split=sp, n=c.n, reps=c.reps,
                                 rep_accs=";".join(f"{a:.1f}" for a in c.rep_acc), sd=round(c.rep_sd(), 2),
                                 frac_problems_flipping=round(float(np.mean([0 < v < 1 for v in c.p.values()])), 3)))
    for h in ("baseline_c_scale", "baseline_c_scale_no_size_aware", "baseline_c_scale_no_answer_file"):
        for sp in ("val", "val_medium"):
            c = Cell(g(H14, "E19_scale_dev", h, sp, "rep*"))
            if c.ok:
                rows.append(dict(source="E19_scale_dev (validation)", model="14B", harness=h, split=sp, n=c.n,
                                 reps=c.reps, rep_accs=";".join(f"{a:.1f}" for a in c.rep_acc),
                                 sd=round(c.rep_sd(), 2),
                                 frac_problems_flipping=round(float(np.mean([0 < v < 1 for v in c.p.values()])), 3)))
    write_csv("t_noise_reps", rows)
    # validation noise of the start harness: the round-0 validation score of every optimizer run that
    # started from the same harness on the same validation set is an independent re-run (separate caches)
    start = defaultdict(list)
    gains = defaultdict(list)
    for hist in sorted((ROOT / H14 / "E3_optimizers").glob("*/history.jsonl")):
        run = hist.parent.name
        rows_h = [json.loads(l) for l in hist.read_text().splitlines() if l.strip()]
        if not rows_h:
            continue
        key = ("medium" if run.endswith("_valmed") else "small",
               re.sub(r"^(skillopt|gepa|rrsi|meta)_", "", run).replace("_valmed", ""))
        v0 = rows_h[0].get("val_accuracy")
        if v0 is not None:
            start[key].append((run, 100 * v0))
        best = v0
        for r in rows_h[1:]:
            if r.get("accepted") and r.get("val_accuracy") is not None and best is not None:
                gains[key[0]].append(100 * (r["val_accuracy"] - best))
                best = r["val_accuracy"]
    vrows = []
    for (val, h), v in sorted(start.items()):
        accs = [a for _, a in v]
        vrows.append(dict(validation=val, start_harness=h, n_runs=len(accs), round0_val_accs=";".join(f"{a:.1f}" for a in accs),
                          sd=round(float(np.std(accs, ddof=1)), 2) if len(accs) > 1 else "",
                          range=round(max(accs) - min(accs), 1)))
    for val, gl in gains.items():
        vrows.append(dict(validation=val, start_harness="(accepted edits)", n_runs=len(gl),
                          round0_val_accs="gains: " + ";".join(f"{x:+.1f}" for x in gl),
                          sd="", range=f"median gain {np.median(gl):+.1f}" if gl else ""))
    write_csv("t_noise_validation", vrows)
    return rows, vrows


# ----------------------------------------------------------------------------- summary

def write_summary(seed_status, proxy_rows, noise_rows, noise_val, reg_rows):
    L = ["# Statistics for the final report", "",
         "Generated by `analysis/scripts/stats_final.py` (rerun it after new runs land; it picks up "
         "`E19_optimizer_seeds`, new models under `results/<model>/` and the fixed-S 32B rerun).", "",
         "**How to read this.** Accuracy is the % of problems answered exactly right. The 95% interval says how much "
         "the number could move if we had drawn a different set of test problems (cluster bootstrap over problems; "
         "repeats of one problem are averaged first). A comparison is called *significant* when its Holm-adjusted "
         "p-value is below 0.05; Holm adjusts for making several comparisons in one table.", "",
         "## 1. Did we reproduce the reported numbers?", ""]
    bad = [m for m in MISMATCH if m["flag"] != "ok"]
    okn = sum(m["flag"] == "ok" for m in MISMATCH)
    L.append(f"{okn} of {len(MISMATCH)} reported numbers were reproduced from the per-problem files "
             f"(within 0.5 points, or within rounding for numbers reported as integers).")
    if bad:
        L += ["", "Not reproduced exactly (check before using in the report):", "",
              "| table | cell | reported | computed | diff | status | reason |", "|---|---|---:|---:|---:|---|---|"]
        L += [f"| {m['table']} | {m['cell']} | {m['reported']} | {m['computed']} | {m['diff']} | {m['flag']} "
              f"| {m.get('reason', '')} |" for m in bad]
    write_csv("reproduction_check", MISMATCH)
    L += ["", "## 2. Which differences are significant?", "",
          "| table | comparison | diff (pts) | 95% CI | p (Holm) | significant |", "|---|---|---:|---|---:|---|"]
    for t in ALL_TESTS:
        if t.get("n"):
            L.append(f"| {t['table']} | {t['comparison']} | {t['diff']:+.1f} | [{t['diff_lo']:+.1f}, {t['diff_hi']:+.1f}] "
                     f"| {fp(t['p_holm'])} | {t['sig']} |")
        else:
            L.append(f"| {t['table']} | {t['comparison']} | pending | | | |")
    L += ["", "## 3. How fast does accuracy fall with graph size? (logistic GEE)", "",
          "Odds ratio per doubling of the node count (1 = flat, below 1 = falls with size). Task is a covariate; "
          "repeats of one problem are clustered.", "",
          "| model | harness / contrast | OR or diff | 95% CI | p | note |", "|---|---|---:|---|---:|---|"]
    for r in reg_rows or []:
        L.append(f"| {r.get('model')} | {r.get('group')} | {r.get('or_per_doubling', '')} | "
                 f"[{r.get('ci_lo', '')}, {r.get('ci_hi', '')}] | {fp(r['p']) if isinstance(r.get('p'), float) else ''} "
                 f"| {r.get('note', '')} |")
    L += ["", f"## 4. Optimizer seeds: {seed_status}", "",
          "See `t_seeds_per_seed.csv` (one row per method x validation x split) and `t_seeds_tests.csv` "
          "(medium − small, problems paired, Holm within the table). With only seed 1 the test says whether the two "
          "*single* optimizer runs differ on the test problems; it says nothing about seed-to-seed variation.", "",
          "| split | method | runs (medium/small) | medium − small (pts) | 95% CI | p (Holm) |",
          "|---|---|---|---:|---|---:|"]
    for t in SEED_TESTS:
        L.append(f"| {t['split']} | {t['method']} | {t['seeds_medium']}/{t['seeds_small']} | "
                 f"{t['diff_medium_minus_small']:+.1f} | [{t['ci_lo']:+.1f}, {t['ci_hi']:+.1f}] | {fp(t['p_perm_holm'])} |")
    L += [""]
    L += ["## 5. Cheap proxies: is medium really better than the optimizer's own score?", "",
          "| candidates | A vs B | rho A | rho B | diff [95% CI] | p |", "|---|---|---:|---:|---|---:|"]
    for o in proxy_rows or []:
        L.append(f"| {o['subset']} (n={o['n']}) | {o['proxy_a']} vs {o['proxy_b']} | {o['rho_a']:.2f} | {o['rho_b']:.2f} "
                 f"| {o['diff']:+.2f} [{o['ci_lo']:+.2f}, {o['ci_hi']:+.2f}] | {fp(o['p_boot'])} |")
    L += ["", "## 6. Run-to-run noise at temperature 0", "",
          "| source | harness | split | n | rep accuracies | sd | problems that flip |", "|---|---|---|---:|---|---:|---:|"]
    for r in noise_rows:
        L.append(f"| {r['source']} | {r['harness']} | {r['split']} | {r['n']} | {r['rep_accs']} | {r['sd']} | "
                 f"{100 * r['frac_problems_flipping']:.0f}% |")
    L += ["", "Validation noise vs the acceptance rule (optimizers accept any edit with validation > best, "
          "min_gain = 0). Round-0 scores of runs that start from the same harness are independent re-runs:", "",
          "| validation | start harness | runs | round-0 val accuracies | sd | range |", "|---|---|---:|---|---:|---|"]
    for r in noise_val:
        L.append(f"| {r['validation']} | {r['start_harness']} | {r['n_runs']} | {r['round0_val_accs']} | {r['sd']} | {r['range']} |")
    if NOTES:
        L += ["", "## Notes", ""] + [f"- {n}" for n in dict.fromkeys(NOTES)]
    (OUT / "STATS_SUMMARY.md").write_text("\n".join(L) + "\n")


def main():
    global B
    ap = argparse.ArgumentParser()
    ap.add_argument("--B", type=int, default=B, help="bootstrap / permutation draws (default 10000)")
    a = ap.parse_args()
    B = a.B
    warnings.filterwarnings("ignore")
    np.seterr(all="ignore")
    OUT.mkdir(parents=True, exist_ok=True)
    TEX.mkdir(parents=True, exist_ok=True)
    t_size_4b_14b()
    t_14b_32b()
    t_ablation()
    t_optimizers()
    t_router()
    t_tools()
    t_unseen()
    t_gemma()
    t_models()
    reg = t_regression()
    seed_status, st_ = t_seeds()
    SEED_TESTS.extend(st_)
    prox = t_proxies()
    noise, noise_val = t_noise()
    write_csv("all_tests", ALL_TESTS)
    write_summary(seed_status, prox, noise, noise_val, reg)
    bad = [m for m in MISMATCH if m["flag"] != "ok"]
    sig = [t for t in ALL_TESTS if t.get("sig") == "yes"]
    print(f"reproduced {len(MISMATCH) - len(bad)}/{len(MISMATCH)}; {len(sig)}/{len(ALL_TESTS)} comparisons significant")
    for m in bad:
        print("  ", m)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
