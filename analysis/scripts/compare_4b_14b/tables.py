"""Comparison tables (4B vs 14B or any two model sources).

Every ``section_*`` function takes the two loaded ``ModelSource`` objects and
returns a ``Section`` with dataframes (written as CSV), markdown blocks, LaTeX
tables and auto-generated one-line observations.  A section with no data for
either model returns ``Section.missing(...)`` so the report can say so.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from itertools import combinations

import numpy as np
import pandas as pd

from graphharness.stats import mcnemar, wilson_ci

from data import SIZE_ORDER
from layout import HARNESSES, SPLITS, ModelSource

ALPHA = 0.05
SPLIT_SHORT = {"test_small": "small", "test_medium": "medium", "test_large": "large",
               "test_stress": "stress", "test_small_fresh": "small (fresh)", "val": "val"}
H_SHORT = {"baseline_a": "A", "baseline_b": "B", "baseline_b_v2": "B v2"}


@dataclass
class Section:
    key: str
    title: str
    markdown: list[str] = field(default_factory=list)
    csvs: dict[str, pd.DataFrame] = field(default_factory=dict)
    latex: dict[str, str] = field(default_factory=dict)
    observations: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    available: bool = True

    @classmethod
    def missing(cls, key, title, why):
        return cls(key=key, title=title, notes=[why], available=False)


# ------------------------------------------------------------------ helpers

def pct(x, nd=1):
    return "–" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:.{nd}f}"


def pm(mean, std, k=None, nd=1):
    if mean is None or (isinstance(mean, float) and math.isnan(mean)):
        return "–"
    s = f"{100 * mean:.{nd}f}"
    if k is not None and k > 1 and std is not None and not math.isnan(std):
        s += f" ± {100 * std:.{nd}f}"
    if k == 1:
        s += "†"
    return s


def dpts(x, nd=1):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    return f"{100 * x:+.{nd}f}"


def pfmt(p):
    if p is None or (isinstance(p, float) and math.isnan(p)):
        return "–"
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def split_order(s):
    order = ["val", "test_small_fresh"] + SPLITS
    return order.index(s) if s in order else 99


def md_table(df: pd.DataFrame) -> str:
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |",
             "|" + "|".join("---" if i == 0 else "---:" for i in range(len(cols))) + "|"]
    for _, row in df.iterrows():
        lines.append("| " + " | ".join("" if pd.isna(v) else str(v) for v in row.values) + " |")
    return "\n".join(lines)


TEX_MAP = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "_": r"\_", "#": r"\#", "$": r"\$",
           "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
           "<": r"\textless{}", ">": r"\textgreater{}", "|": r"\textbar{}", "±": r"$\pm$",
           "†": r"$^\dagger$", "–": "--", "→": r"$\rightarrow$", "−": r"$-$", "Δ": r"$\Delta$",
           "×": r"$\times$", "≥": r"$\geq$", "·": r"$\cdot$", "ρ": r"$\rho$", "`": r"\textasciigrave{}"}


def tex_escape(s) -> str:
    s = "" if s is None or (isinstance(s, float) and math.isnan(s)) else str(s)
    return "".join(TEX_MAP.get(ch, ch) for ch in s)


def latex_table(df: pd.DataFrame, caption: str, label: str, colspec: str | None = None,
                note: str = "", wide: bool = False, group_rows: bool = True) -> str:
    env = "table*" if wide else "table"
    group_rows = group_rows and len(df) > 0 and bool(df.iloc[:, 0].duplicated().any())
    colspec = colspec or ("l" * 1 + "r" * (len(df.columns) - 1))
    out = [f"\\begin{{{env}}}[t]", "\\centering", "\\small", "\\setlength{\\tabcolsep}{4pt}",
           f"\\begin{{tabular}}{{{colspec}}}", "\\toprule",
           " & ".join(tex_escape(c) for c in df.columns) + r" \\", "\\midrule"]
    prev = None
    for _, row in df.iterrows():
        first = row.values[0]
        if group_rows and prev is not None and first != prev:
            out.append("\\addlinespace[2pt]")
        out.append(" & ".join(tex_escape(v) for v in row.values) + r" \\")
        prev = first
    out += ["\\bottomrule", "\\end{tabular}"]
    cap = tex_escape(caption) + ((" " + tex_escape(note)) if note else "")
    out += [f"\\caption{{{cap}}}", f"\\label{{{label}}}", f"\\end{{{env}}}", ""]
    return "\n".join(out)


def stacked_mcnemar(pairs: list[tuple[dict, dict]]):
    """McNemar over (rep, id) pairs stacked across repeats; also per-rep p-values."""
    xs, ys, per_rep = [], [], []
    for a, b in pairs:
        ids = sorted(set(a) & set(b))
        if not ids:
            continue
        xa, yb = [a[i] for i in ids], [b[i] for i in ids]
        per_rep.append(mcnemar(xa, yb)["p_value"])
        xs += xa
        ys += yb
    if not xs:
        return None
    r = mcnemar(xs, ys)
    r.update(n_pairs=len(xs), reps=len(per_rep), per_rep_p=per_rep,
             acc_x=sum(xs) / len(xs), acc_y=sum(ys) / len(ys))
    return r


def sig_flags(k_a, k_b, p, paired=True):
    flags = []
    if min(k_a, k_b) <= 1:
        flags.append("single run")
    if not paired or p is None:
        flags.append("no paired test")
    elif p >= ALPHA:
        flags.append(f"n.s., p={pfmt(p)}")
    else:
        flags.append(f"p={pfmt(p)}")
    return "[" + "; ".join(flags) + "]"


def runs_df(src: ModelSource, experiment: str) -> pd.DataFrame:
    rows = []
    for r in src.select(experiment):
        rows.append({"model": src.label, "harness": r.harness, "condition": r.condition,
                     "run": r.run_name, "split": r.split, "rep": r.rep, "n": r.n,
                     "accuracy": r.accuracy, "agent_error_rate": r.agent_error_rate,
                     "mean_nodes": r.mean_nodes, "has_pp": r.per_problem is not None})
    return pd.DataFrame(rows)


def agg_acc(df: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    g = df.groupby(keys, dropna=False)
    out = g["accuracy"].agg(k="count", mean="mean", std=lambda v: float(np.std(v, ddof=0)),
                            min="min", max="max").reset_index()
    out["n"] = g["n"].first().values
    if "agent_error_rate" in df:
        out["flagged_reps"] = g.apply(
            lambda x: ";".join(str(int(r)) for r, e in zip(x["rep"], x["agent_error_rate"]) if e > 0.05),
            include_groups=False).values
    if "mean_nodes" in df:
        out["mean_nodes"] = g["mean_nodes"].mean().values
    lo_hi = [wilson_ci(round(m * n), int(n)) if n else (np.nan, np.nan) for m, n in zip(out["mean"], out["n"])]
    out["wilson_lo"] = [a for a, _ in lo_hi]
    out["wilson_hi"] = [b for _, b in lo_hi]
    return out


def pp_map(src: ModelSource, experiment: str, key_attr: str = "harness"):
    """(key, split, rep) -> per-problem dict."""
    out = {}
    for r in src.select(experiment):
        if r.per_problem is not None:
            out[(getattr(r, key_attr) if key_attr != "condition" else r.condition, r.split, r.rep)] = r.per_problem
    return out


# ------------------------------------------------------------------ 1 scaling

def section_scaling(base: ModelSource, new: ModelSource) -> Section:
    sec = Section("scaling", "1. Scaling: accuracy by harness × split")
    df = pd.concat([runs_df(base, "scaling"), runs_df(new, "scaling")], ignore_index=True)
    if df.empty:
        return Section.missing(sec.key, sec.title, "no scaling runs found for either model")
    models = [m for m in (base.label, new.label) if m in set(df.model)]
    for m in (base.label, new.label):
        if m not in models:
            sec.notes.append(f"no scaling runs for {m}")
    agg = agg_acc(df, ["model", "harness", "split"])
    agg["split_ord"] = agg.split.map(split_order)
    agg = agg.sort_values(["harness", "model", "split_ord"]).drop(columns="split_ord")
    sec.csvs["scaling_long"] = df
    sec.csvs["scaling_summary"] = agg

    splits = sorted(set(agg.split), key=split_order)
    harnesses = [h for h in HARNESSES if h in set(agg.harness)] + sorted(set(agg.harness) - set(HARNESSES))
    rows = []
    for h in harnesses:
        for m in (base.label, new.label):
            a = agg[(agg.harness == h) & (agg.model == m)]
            if a.empty:
                continue
            row = {"harness": H_SHORT.get(h, h), "model": m}
            for s in splits:
                x = a[a.split == s]
                row[SPLIT_SHORT.get(s, s)] = pm(x["mean"].iloc[0], x["std"].iloc[0], int(x["k"].iloc[0])) if len(x) else "–"
            row["reps"] = "/".join(str(int(v)) for v in a.set_index("split").reindex(splits)["k"].fillna(0))
            rows.append(row)
    wide = pd.DataFrame(rows)
    sec.markdown.append("Accuracy (%) mean ± population std over repeats; † = single run; "
                        "`reps` = repeats per split (small/medium/large/stress).\n\n" + md_table(wide))
    sec.latex["tab_scaling_compare"] = latex_table(
        wide, "Accuracy (%) by harness and split, mean ± std over repeats, per actor model.",
        "tab:scaling-compare", note="† single run.", colspec="ll" + "r" * (len(wide.columns) - 2))

    # gen gaps
    gaps = []
    for m in models:
        for h in harnesses:
            a = agg[(agg.harness == h) & (agg.model == m)].set_index("split")
            if "test_small" not in a.index:
                continue
            sm = a.loc["test_small"]
            for other in ("test_large", "test_stress"):
                if other not in a.index:
                    continue
                o = a.loc[other]
                se = math.sqrt(sm["std"] ** 2 / sm["k"] + o["std"] ** 2 / o["k"])
                gaps.append({"model": m, "harness": h, "gap": f"small−{SPLIT_SHORT[other]}",
                             "delta_gen": sm["mean"] - o["mean"], "se": se,
                             "k_small": int(sm["k"]), "k_other": int(o["k"])})
    gaps = pd.DataFrame(gaps)
    sec.csvs["gen_gap"] = gaps
    if not gaps.empty:
        gw = []
        for h in harnesses:
            row = {"harness": H_SHORT.get(h, h)}
            for g in ("small−large", "small−stress"):
                for m in (base.label, new.label):
                    x = gaps[(gaps.harness == h) & (gaps.model == m) & (gaps.gap == g)]
                    k = int(min(x.k_small.iloc[0], x.k_other.iloc[0])) if len(x) else None
                    row[f"{g} {m}"] = (dpts(x.delta_gen.iloc[0]) + (f" ± {100 * x.se.iloc[0]:.1f}" if k and k > 1 else "†")) if len(x) else "–"
            gw.append(row)
        gw = pd.DataFrame(gw)
        sec.markdown.append("Generalization gap (points; positive = accuracy drops with size), ± combined standard error.\n\n" + md_table(gw))
        sec.latex["tab_gen_gap_compare"] = latex_table(gw, "Generalization gap (accuracy points, small minus large/stress) per model.",
                                                       "tab:gen-gap-compare", note="± is the combined standard error over repeats.")

    # McNemar within model
    within = []
    for src in (base, new):
        ppm = pp_map(src, "scaling")
        for x, y in combinations(harnesses, 2):
            for s in splits:
                reps = sorted({r for (h, sp, r) in ppm if h == x and sp == s} & {r for (h, sp, r) in ppm if h == y and sp == s})
                if not reps:
                    continue
                res = stacked_mcnemar([(ppm[(x, s, r)], ppm[(y, s, r)]) for r in reps])
                if res:
                    within.append({"model": src.label, "harness_x": x, "harness_y": y, "split": s,
                                   "reps": res["reps"], "n_pairs": res["n_pairs"], "acc_x": res["acc_x"],
                                   "acc_y": res["acc_y"], "x_only": res["a_only"], "y_only": res["b_only"],
                                   "p_stacked": res["p_value"],
                                   "p_per_rep": ";".join(pfmt(p) for p in res["per_rep_p"])})
    within = pd.DataFrame(within)
    sec.csvs["mcnemar_within_model"] = within
    if not within.empty:
        w = within.copy()
        w["pair"] = w.harness_x.map(lambda h: H_SHORT.get(h, h)) + " vs " + w.harness_y.map(lambda h: H_SHORT.get(h, h))
        w["split"] = w.split.map(lambda s: SPLIT_SHORT.get(s, s))
        w["acc x/y"] = [f"{pct(a)}/{pct(b)}" for a, b in zip(w.acc_x, w.acc_y)]
        w["x-only/y-only"] = [f"{a}/{b}" for a, b in zip(w.x_only, w.y_only)]
        w["p (stacked)"] = w.p_stacked.map(pfmt)
        sec.markdown.append("McNemar between harnesses within a model, paired by problem id and repeat "
                            "(pairs stacked over repeats; per-repeat p in CSV).\n\n" +
                            md_table(w[["model", "pair", "split", "reps", "acc x/y", "x-only/y-only", "p (stacked)"]]))
    else:
        sec.notes.append("no per-problem correctness available: within-model McNemar skipped")

    # McNemar between models
    between = []
    pb, pn = pp_map(base, "scaling"), pp_map(new, "scaling")
    for h in harnesses:
        for s in splits:
            reps = sorted({r for (hh, sp, r) in pb if hh == h and sp == s} & {r for (hh, sp, r) in pn if hh == h and sp == s})
            ab = agg[(agg.harness == h) & (agg.split == s) & (agg.model == base.label)]
            an = agg[(agg.harness == h) & (agg.split == s) & (agg.model == new.label)]
            if ab.empty or an.empty:
                continue
            row = {"harness": h, "split": s, "mean_base": ab["mean"].iloc[0], "mean_new": an["mean"].iloc[0],
                   "delta": an["mean"].iloc[0] - ab["mean"].iloc[0], "k_base": int(ab.k.iloc[0]),
                   "k_new": int(an.k.iloc[0]), "reps_paired": 0, "p_stacked": np.nan, "p_per_rep": "",
                   "base_only": np.nan, "new_only": np.nan}
            res = stacked_mcnemar([(pb[(h, s, r)], pn[(h, s, r)]) for r in reps]) if reps else None
            if res:
                row.update(reps_paired=res["reps"], p_stacked=res["p_value"], base_only=res["a_only"],
                           new_only=res["b_only"], p_per_rep=";".join(pfmt(p) for p in res["per_rep_p"]))
            between.append(row)
    between = pd.DataFrame(between)
    sec.csvs["mcnemar_between_models"] = between
    if not between.empty:
        b = between.copy()
        b["harness"] = b.harness.map(lambda h: H_SHORT.get(h, h))
        b["split"] = b.split.map(lambda s: SPLIT_SHORT.get(s, s))
        b[f"{base.label}"] = b.mean_base.map(pct)
        b[f"{new.label}"] = b.mean_new.map(pct)
        b["Δ pts"] = b.delta.map(dpts)
        b[f"{base.label}-only/{new.label}-only"] = [("–" if pd.isna(a) else f"{int(a)}/{int(c)}") for a, c in zip(b.base_only, b.new_only)]
        b["p (stacked)"] = b.p_stacked.map(pfmt)
        b["paired reps"] = b.reps_paired
        sec.markdown.append(f"{new.label} vs {base.label} for the same harness (McNemar paired by problem id; "
                            "repeat r of one model paired with repeat r of the other, stacked).\n\n" +
                            md_table(b[["harness", "split", base.label, new.label, "Δ pts",
                                        f"{base.label}-only/{new.label}-only", "paired reps", "p (stacked)"]]))
        for _, r in between.iterrows():
            verb = "improves" if r.delta > 0 else ("lowers" if r.delta < 0 else "leaves unchanged")
            flags = sig_flags(r.k_base, r.k_new, None if pd.isna(r.p_stacked) else r.p_stacked, r.reps_paired > 0)
            sec.observations.append(
                f"{new.label} {verb} {SPLIT_SHORT.get(r.split, r.split)} accuracy by {abs(100 * r.delta):.1f} points for "
                f"{r.harness} ({pct(r.mean_base)}→{pct(r.mean_new)}) {flags}")
        if not gaps.empty:
            for h in harnesses:
                for g in ("small−large", "small−stress"):
                    xb = gaps[(gaps.model == base.label) & (gaps.harness == h) & (gaps.gap == g)]
                    xn = gaps[(gaps.model == new.label) & (gaps.harness == h) & (gaps.gap == g)]
                    if len(xb) and len(xn):
                        d = xn.delta_gen.iloc[0] - xb.delta_gen.iloc[0]
                        se = math.hypot(xb.se.iloc[0], xn.se.iloc[0])
                        k = min(xb.k_small.iloc[0], xn.k_small.iloc[0], xb.k_other.iloc[0], xn.k_other.iloc[0])
                        flag = "single run" if k <= 1 else ("within 2 SE, not significant" if abs(d) < 2 * se else "beyond 2 SE")
                        sec.observations.append(
                            f"{g} gap for {h}: {dpts(xb.delta_gen.iloc[0])} ({base.label}) vs {dpts(xn.delta_gen.iloc[0])} "
                            f"({new.label}), change {dpts(d)} pts [{flag}]")
    flagged = agg[agg.get("flagged_reps", pd.Series(dtype=str)).fillna("") != ""] if "flagged_reps" in agg else pd.DataFrame()
    for _, r in flagged.iterrows():
        sec.notes.append(f"{r.model} {r.harness}/{r.split}: repeats {r.flagged_reps} have >5% agent errors (no prediction)")
    return sec


# ------------------------------------------------------------------ 2 per task

def section_per_task(base: ModelSource, new: ModelSource) -> Section:
    sec = Section("per_task", "2. Per-task × split accuracy")
    rows = []
    for src in (base, new):
        for r in src.select("scaling"):
            for t in r.by_task:
                rows.append({"model": src.label, "harness": r.harness, "split": r.split, "rep": r.rep,
                             "task": t["task"], "n": t.get("n"), "accuracy": t["accuracy"]})
    df = pd.DataFrame(rows)
    if df.empty:
        return Section.missing(sec.key, sec.title, "no per-task results (scaling summaries) found")
    agg = agg_acc(df, ["model", "harness", "task", "split"])
    sec.csvs["per_task_summary"] = agg
    models_present = set(agg.model)
    both = base.label in models_present and new.label in models_present
    splits = sorted(set(agg.split), key=split_order)
    diff_rows = []
    for h in [x for x in HARNESSES if x in set(agg.harness)]:
        tab = []
        for task in sorted(set(agg.task)):
            row = {"task": task}
            for s in splits:
                cell = []
                vals = {}
                for m in (base.label, new.label):
                    x = agg[(agg.harness == h) & (agg.task == task) & (agg.split == s) & (agg.model == m)]
                    vals[m] = (x["mean"].iloc[0], int(x.k.iloc[0]), int(x.n.iloc[0] or 0)) if len(x) else None
                    cell.append(pct(vals[m][0], 0) if vals[m] else "–")
                if both and vals[base.label] and vals[new.label]:
                    d = vals[new.label][0] - vals[base.label][0]
                    cell.append(f"({dpts(d, 0)})")
                    diff_rows.append({"harness": h, "task": task, "split": s, "base": vals[base.label][0],
                                      "new": vals[new.label][0], "delta": d,
                                      "k_base": vals[base.label][1], "k_new": vals[new.label][1],
                                      "n_task": vals[new.label][2]})
                row[SPLIT_SHORT.get(s, s)] = " / ".join(cell[:2]) + (" " + cell[2] if len(cell) > 2 else "")
            tab.append(row)
        tab = pd.DataFrame(tab)
        sec.markdown.append(f"**{h}** — cells: {base.label} / {new.label} (Δ pts), mean over repeats.\n\n" + md_table(tab))
    diff = pd.DataFrame(diff_rows)
    sec.csvs["per_task_delta"] = diff
    if not diff.empty:
        piv = diff.pivot_table(index="task", columns="split", values="delta", aggfunc="mean")
        piv = piv[[s for s in splits if s in piv.columns]]
        t = piv.reset_index()
        t.columns = ["task"] + [SPLIT_SHORT.get(c, c) for c in piv.columns]
        for c in t.columns[1:]:
            t[c] = t[c].map(lambda v: dpts(v))
        sec.markdown.append(f"Mean Δ ({new.label} − {base.label}, points) averaged over harnesses.\n\n" + md_table(t))
        sec.latex["tab_per_task_delta"] = latex_table(
            t, f"Per-task accuracy change {new.label} minus {base.label} (points), averaged over the three harnesses.",
            "tab:per-task-delta")
        top = diff.sort_values("delta", ascending=False)
        for _, r in top.head(3).iterrows():
            se = math.sqrt(max(r.base * (1 - r.base), 1e-9) / max(r.n_task, 1) / max(r.k_base, 1)
                           + max(r.new * (1 - r.new), 1e-9) / max(r.n_task, 1) / max(r.k_new, 1))
            note = "single run" if min(r.k_base, r.k_new) <= 1 else (
                f"~{abs(r.delta) / se:.1f} binomial SE" if se > 0 else "")
            sec.observations.append(f"Largest {new.label} gain: {r.harness} on {r.task}/{SPLIT_SHORT.get(r.split, r.split)} "
                                    f"{dpts(r.delta)} pts ({pct(r.base)}→{pct(r.new)}, n={r.n_task}/task) [{note}]")
        worst = diff.sort_values("delta").iloc[0]
        if worst.delta < 0:
            sec.observations.append(f"Largest {new.label} loss: {worst.harness} on {worst.task}/"
                                    f"{SPLIT_SHORT.get(worst.split, worst.split)} {dpts(worst.delta)} pts")
        bytask = diff.groupby("task").delta.mean().sort_values(ascending=False)
        sec.observations.append("Task ranking by mean gain: " + ", ".join(f"{t} {dpts(v)}" for t, v in bytask.items()))
    return sec


# ------------------------------------------------------------------ 3 tools

def section_tools(base: ModelSource, new: ModelSource) -> Section:
    sec = Section("tools", "3. Tools vs text-only")
    df = pd.concat([runs_df(base, "tools"), runs_df(new, "tools")], ignore_index=True)
    if df.empty:
        return Section.missing(sec.key, sec.title, "no tool-access runs found for either model")
    df["mode"] = df.condition.str.extract(r"_(tools|text)$")[0]
    df["harness"] = df.condition.str.replace(r"_(tools|text)$", "", regex=True)
    agg = agg_acc(df, ["model", "harness", "mode", "split"])
    sec.csvs["tools_long"] = df
    sec.csvs["tools_summary"] = agg
    splits = sorted(set(agg.split), key=split_order)
    rows = []
    for h in sorted(set(agg.harness)):
        for s in splits:
            row = {"harness": H_SHORT.get(h, h), "split": SPLIT_SHORT.get(s, s)}
            ns = []
            for m in (base.label, new.label):
                for mode in ("tools", "text"):
                    x = agg[(agg.model == m) & (agg.harness == h) & (agg.split == s) & (agg["mode"] == mode)]
                    row[f"{m} {mode}"] = pm(x["mean"].iloc[0], x["std"].iloc[0], int(x.k.iloc[0])) if len(x) else "–"
                    if len(x):
                        ns.append(int(x.n.iloc[0]))
                t = agg[(agg.model == m) & (agg.harness == h) & (agg.split == s)].set_index("mode")
                row[f"{m} Δ"] = dpts(t.loc["tools", "mean"] - t.loc["text", "mean"]) if {"tools", "text"} <= set(t.index) else "–"
            row["n"] = "/".join(str(v) for v in sorted(set(ns)))
            rows.append(row)
    wide = pd.DataFrame(rows)
    sec.markdown.append("Accuracy (%), mean ± std over repeats; Δ = tools − text (points).\n\n" + md_table(wide))
    sec.latex["tab_tools_compare"] = latex_table(wide, "Tool access: accuracy (%) with and without the Python sandbox, per model.",
                                                 "tab:tools-compare", wide=True, colspec="ll" + "r" * (len(wide.columns) - 2))
    # E11: text-only at 32k context on the full split
    nt = pd.concat([runs_df(base, "notools_32k"), runs_df(new, "notools_32k")], ignore_index=True)
    if not nt.empty:
        nagg = agg_acc(nt, ["model", "condition", "split"])
        sec.csvs["notools_32k_summary"] = nagg
        rows = []
        for c in sorted(set(nagg.condition)):
            for sp in sorted(set(nagg.split), key=split_order):
                row = {"condition": c, "split": SPLIT_SHORT.get(sp, sp)}
                for m in (base.label, new.label):
                    x = nagg[(nagg.model == m) & (nagg.condition == c) & (nagg.split == sp)]
                    row[m] = pm(x["mean"].iloc[0], x["std"].iloc[0], int(x.k.iloc[0])) + f" (n={int(x.n.iloc[0])})" if len(x) else "–"
                    xe = nt[(nt.model == m) & (nt.condition == c) & (nt.split == sp)]
                    row[f"{m} no-answer"] = f"{100 * xe.agent_error_rate.mean():.0f}%" if len(xe) else "–"
                rows.append(row)
        sec.markdown.append("Text-only at 32k context on the full split (E11); `no-answer` = share of problems with no "
                            "model response (e.g. prompt longer than the context).\n\n" + md_table(pd.DataFrame(rows)))
    # observations
    pb, pn = pp_map(base, "tools", "condition"), pp_map(new, "tools", "condition")
    for h in sorted(set(agg.harness)):
        for s in splits:
            for mode in ("tools", "text"):
                xb = agg[(agg.model == base.label) & (agg.harness == h) & (agg.split == s) & (agg["mode"] == mode)]
                xn = agg[(agg.model == new.label) & (agg.harness == h) & (agg.split == s) & (agg["mode"] == mode)]
                if xb.empty or xn.empty:
                    continue
                cond = f"{h}_{mode}"
                reps = sorted({r for (c, sp, r) in pb if c == cond and sp == s} & {r for (c, sp, r) in pn if c == cond and sp == s})
                res = stacked_mcnemar([(pb[(cond, s, r)], pn[(cond, s, r)]) for r in reps]) if reps else None
                d = xn["mean"].iloc[0] - xb["mean"].iloc[0]
                sec.observations.append(
                    f"{mode} {h} on {SPLIT_SHORT.get(s, s)}: {new.label} {dpts(d)} pts vs {base.label} "
                    f"({pct(xb['mean'].iloc[0])}→{pct(xn['mean'].iloc[0])}) "
                    f"{sig_flags(int(xb.k.iloc[0]), int(xn.k.iloc[0]), res['p_value'] if res else None, bool(res))}")
    return sec


# ------------------------------------------------------------------ 4 optimizers

def _start_ref(src: ModelSource, harness: str, split: str):
    exp = "heldout" if split == "test_small_fresh" else "scaling"
    vals = [r.accuracy for r in src.select(exp) if r.harness == harness and r.split == split]
    return (sum(vals) / len(vals), len(vals)) if vals else (None, 0)


def section_optimizers(base: ModelSource, new: ModelSource) -> Section:
    sec = Section("optimizers", "4. Harness optimizers")
    rows = []
    for src in (base, new):
        for o in src.optimizers:
            evals = {}
            for r in o["eval_runs"]:
                evals.setdefault(r.split, []).append(r.accuracy)
            row = {k: v for k, v in o.items() if k not in ("eval_runs",)}
            row["eval_is_start"] = False
            special = "probe" in str(o.get("group", "")).lower() or "mixed" in o["run"].lower()
            if not evals and not special and (o.get("eval_unchanged") or o.get("accepted") == 0):
                # no accepted edit: the resulting harness IS the start harness, so its evaluation
                # is the start harness's held-out / scaling runs (LAYOUT.md, UNCHANGED.json)
                row["eval_is_start"] = True
                for s in ["test_small_fresh"] + SPLITS[1:]:
                    ref, k = _start_ref(src, o["start"], s)
                    if ref is not None:
                        row[f"eval_{s}"], row[f"eval_{s}_k"], row[f"start_{s}"] = ref, k, ref
            for s, vals in evals.items():
                row[f"eval_{s}"] = sum(vals) / len(vals)
                row[f"eval_{s}_k"] = len(vals)
                ref, _ = _start_ref(src, o["start"], s)
                row[f"start_{s}"] = ref
            rows.append(row)
    df = pd.DataFrame(rows)
    if df.empty:
        return Section.missing(sec.key, sec.title, "no optimizer runs found for either model")
    for m in (base.label, new.label):
        if m not in set(df.model):
            sec.notes.append(f"no optimizer runs for {m}")
    sec.csvs["optimizers"] = df
    eval_splits = sorted({c[5:] for c in df.columns if c.startswith("eval_") and not c.endswith("_k")
                          and c not in ("eval_is_start", "eval_unchanged")}, key=split_order)
    tab = []
    morder = {base.label: 0, new.label: 1}
    df = df.assign(_m=df.model.map(morder)).sort_values(["optimizer", "_m", "group", "run"]).drop(columns="_m")
    for _, r in df.iterrows():
        row = {"optimizer": r.optimizer, "model": r.model, "run": f"{r.group}/{r.run}", "critic": r.critic or "?",
               "acc/rounds": f"{r.accepted}/{r.rounds}", "val init→best": f"{pct(r.init_val)}→{pct(r.best_val)}"}
        for s in eval_splits:
            v = r.get(f"eval_{s}")
            ref = r.get(f"start_{s}")
            if v is None or (isinstance(v, float) and math.isnan(v)):
                row[SPLIT_SHORT.get(s, s)] = "–"
            elif r.get("eval_is_start"):
                row[SPLIT_SHORT.get(s, s)] = f"={pct(v)}"
            else:
                k = int(r.get(f"eval_{s}_k") or 1)
                row[SPLIT_SHORT.get(s, s)] = pct(v) + ("†" if k == 1 else "") + (
                    f" ({dpts(v - ref)})" if ref is not None and not (isinstance(ref, float) and math.isnan(ref)) else "")
        row["tokens (M)"] = f"{r.tokens / 1e6:.2f}"
        row["wall (min)"] = f"{r.wall_s / 60:.1f}"
        tab.append(row)
    tab = pd.DataFrame(tab)
    sec.markdown.append("Accepted edits / rounds, validation accuracy at start → best, and evaluation of the resulting "
                        "harness. `=x` marks runs that accepted no edit: the resulting harness equals the start harness, so the start harness's own held-out/scaling mean is shown. Parentheses: change vs the start harness's mean "
                        "on the same split (held-out runs for `small (fresh)`, scaling runs otherwise). † single run.\n\n" + md_table(tab))
    keep = ~tab.run.str.contains("probe|mixed", case=False)
    sec.latex["tab_optimizers_compare"] = latex_table(
        tab[keep].drop(columns=["run"]), "Harness optimizers per actor model: accepted edits / rounds, validation accuracy "
        "(start → best) and evaluation of the resulting harness (parentheses: change vs. the start harness).",
        "tab:optimizers-compare", wide=True, colspec="llllrr" + "r" * (len(tab.columns) - 7),
        note="= no edit accepted, so the start harness's own accuracy is shown; † single run.")
    main = df[~df.group.str.contains("probe", case=False) & ~df.run.str.contains("mixed|probe", case=False)]
    if len(main) < len(df):
        sec.notes.append("observations exclude probe / mixed-split optimizer runs (still listed in the table)")
    for opt in sorted(set(main.optimizer)):
        parts, ks = [], []
        for m in (base.label, new.label):
            x = main[(main.optimizer == opt) & (main.model == m)]
            if len(x):
                ks.append(len(x))
                runs = ", ".join(f"{pct(a)}→{pct(b)}" for a, b in zip(x.init_val, x.best_val))
                parts.append(f"{m}: {int(x.accepted.sum())}/{int(x.rounds.sum())} edits accepted over {len(x)} run(s), "
                             f"val {runs}")
        flag = " [single run per model]" if len(ks) == 2 and min(ks) == 1 else ""
        sec.observations.append(f"{opt} — " + "; ".join(parts) + flag)
        if len(ks) == 2:
            for s in eval_splits:
                vb = main[(main.optimizer == opt) & (main.model == base.label)].get(f"eval_{s}")
                vn = main[(main.optimizer == opt) & (main.model == new.label)].get(f"eval_{s}")
                sel_b = main[(main.optimizer == opt) & (main.model == base.label)]
                sel_n = main[(main.optimizer == opt) & (main.model == new.label)]
                vb = sel_b.loc[~sel_b.eval_is_start.astype(bool)].get(f"eval_{s}")
                vn = sel_n.loc[~sel_n.eval_is_start.astype(bool)].get(f"eval_{s}")
                if vb is not None and vn is not None and vb.notna().any() and vn.notna().any():
                    sec.observations.append(f"{opt} resulting harness on {SPLIT_SHORT.get(s, s)}: "
                                            f"{pct(vb.dropna().iloc[0])} ({base.label}) vs {pct(vn.dropna().iloc[0])} "
                                            f"({new.label}) [single run]")
    for m in (base.label, new.label):
        x = df[df.model == m]
        if len(x):
            sat = int(((x.init_val >= 0.999)).sum())
            if sat:
                sec.observations.append(f"{m}: {sat} of {len(x)} optimizer runs started at 100% validation accuracy "
                                        "(no headroom for an accepted edit)")
    return sec


# ------------------------------------------------------------------ 5 ablation

def section_ablation(base: ModelSource, new: ModelSource) -> Section:
    sec = Section("ablation", "5. Rule ablation (leave-one-rule-out)")
    rows = []
    for src in (base, new):
        for a in src.ablations:
            for v in a["variants"]:
                res = None
                if a["full_per_problem"] and v["per_problem"]:
                    res = stacked_mcnemar([(a["full_per_problem"], v["per_problem"])])
                rows.append({"model": src.label, "label": a.get("label") or a["harness"], "split": a["split"],
                             "harness": a["harness"], "n": a["n"],
                             "rule_index": v["rule_index"], "rule": v["rule"], "full": a["full_accuracy"],
                             "variant": v["accuracy"], "acc_drop": a["full_accuracy"] - v["accuracy"],
                             "p_mcnemar": res["p_value"] if res else np.nan})
    df = pd.DataFrame(rows)
    if df.empty:
        return Section.missing(sec.key, sec.title, "no ablation_summary.json found for either model")
    sec.csvs["ablation_long"] = df
    sec.notes.append("drop = full − variant (positive: removing the rule hurts). Each ablation is a single run; "
                     "a rule is called notable when |drop| ≥ 2 binomial SE of a difference (≈2·sqrt(2p(1−p)/n)) "
                     "or McNemar p < 0.05 when per-problem results exist.")
    groups = sorted({(l, sp) for l, sp in zip(df.label, df.split)}, key=lambda g: (g[0] != "baseline_b_v2", g[0], split_order(g[1])))
    labels = sorted(set(df.label))
    for lab, s in groups:
        d = df[(df.split == s) & (df.label == lab)]
        tag = SPLIT_SHORT.get(s, s) if len(labels) == 1 else f"{lab}, {SPLIT_SHORT.get(s, s)}"
        piv = d.pivot_table(index=["rule_index"], columns="model", values="acc_drop", aggfunc="first")
        rules = d.groupby("rule_index").rule.first()
        t = pd.DataFrame({"rule": [f"{int(i)}: {str(rules[i])[:60]}" for i in piv.index]})
        info = []
        for m in (base.label, new.label):
            if m in piv.columns:
                dm = d[d.model == m]
                full, n = dm.full.iloc[0], int(dm.n.iloc[0] or 0)
                thr = 2 * math.sqrt(2 * full * (1 - full) / n) if n else np.nan
                t[f"{m} drop"] = [dpts(v) + ("*" if (not np.isnan(thr) and abs(v) >= thr) else "") for v in piv[m].values]
                pv = dm.set_index("rule_index").reindex(piv.index).p_mcnemar
                if pv.notna().any():
                    t[f"{m} p"] = pv.map(pfmt).values
                info.append(f"{m}: full {pct(full)}% (n={n}, notable threshold {100 * thr:.1f} pts)")
        hn = "/".join(sorted({str(h) for h in d.harness}))
        sec.markdown.append(f"**{tag}** (harness {hn}) — " + "; ".join(info) + ". `*` = notable.\n\n" + md_table(t))
        if s in ("test_large", "test_stress") or len(groups) == 1:
            slug = f"{lab}_{SPLIT_SHORT.get(s, s).split()[0]}"
            sec.latex[f"tab_ablation_{slug}_compare"] = latex_table(
                t.drop(columns=[c for c in t.columns if c.endswith(" p")]),
                f"Leave-one-rule-out ablation of {lab} on {SPLIT_SHORT.get(s, s)}: accuracy drop (points) when the rule is removed, per model.",
                f"tab:ablation-{slug.replace('_', '-')}-compare", note="* exceeds 2 binomial SE.",
                colspec="p{0.55\\linewidth}" + "r" * (len(t.columns) - 1 - sum(c.endswith(' p') for c in t.columns)))
        if base.label in piv.columns and new.label in piv.columns:
            both = piv[[base.label, new.label]].dropna()
            if len(both) >= 3:
                rho = both[base.label].rank().corr(both[new.label].rank())
                topb = set(both[base.label].nlargest(3).index)
                topn = set(both[new.label].nlargest(3).index)
                sec.observations.append(
                    f"Ablation ({tag}): Spearman ρ={rho:+.2f} between per-rule drops of {base.label} and "
                    f"{new.label}; top-3 rules {sorted(int(i) for i in topb)} vs {sorted(int(i) for i in topn)} "
                    f"(overlap {len(topb & topn)}/3) [single run each]")
            texts_b = d[d.model == base.label].set_index("rule_index").rule
            texts_n = d[d.model == new.label].set_index("rule_index").rule
            common = texts_b.index.intersection(texts_n.index)
            if (texts_b[common] != texts_n[common]).any():
                sec.notes.append(f"rule texts differ between models on {tag}; matched by index")
        for m in (base.label, new.label):
            dm = d[d.model == m]
            if len(dm):
                best = dm.sort_values("acc_drop", ascending=False).iloc[0]
                sec.observations.append(f"{m} ({tag}): removing rule {int(best.rule_index)} costs the most "
                                        f"({dpts(best.acc_drop)} pts); {int((dm.acc_drop < 0).sum())} of {len(dm)} removals "
                                        f"increase accuracy [single run]")
    return sec


# ------------------------------------------------------------------ 6 characteristics

def problem_rows(src: ModelSource, feats: dict) -> tuple[pd.DataFrame, list[str]]:
    rows, missing = [], []
    for r in src.select("scaling"):
        if r.per_problem is None:
            missing.append(f"{src.label} {r.harness}/{r.split}/rep{r.rep}")
            continue
        for pid, ok in r.per_problem.items():
            f = feats.get(pid)
            if f is None:
                continue
            rows.append({"model": src.label, "harness": r.harness, "rep": r.rep, "id": pid, "correct": bool(ok), **f})
    return pd.DataFrame(rows), missing


def section_characteristics(base: ModelSource, new: ModelSource, feats: dict) -> Section:
    sec = Section("characteristics", "6. Accuracy by graph characteristics")
    if not feats:
        return Section.missing(sec.key, sec.title, "split files unavailable: cannot attach graph characteristics")
    parts, missing = [], []
    for src in (base, new):
        d, mis = problem_rows(src, feats)
        parts.append(d)
        missing += mis
    df = pd.concat(parts, ignore_index=True)
    if df.empty:
        return Section.missing(sec.key, sec.title, "no runs with per-problem correctness")
    if missing:
        sec.notes.append("runs without per-problem correctness (excluded): " + ", ".join(missing))
    sec.notes.append("accuracy pools all (problem, repeat) outcomes; n = problem-repeat observations.")
    sec.csvs["characteristics_problem_level"] = df
    out = []
    orders = {"family": None, "density_bin": None, "size_bin": SIZE_ORDER}
    for dim, order in orders.items():
        for scope, sub in [("all harnesses", df)] + [(h, df[df.harness == h]) for h in HARNESSES if h in set(df.harness)]:
            g = sub.groupby(["model", dim]).correct.agg(["mean", "count"]).reset_index()
            for _, r in g.iterrows():
                out.append({"dimension": dim, "scope": scope, "value": r[dim], "model": r.model,
                            "accuracy": r["mean"], "n": int(r["count"])})
    long = pd.DataFrame(out)
    sec.csvs["characteristics_summary"] = long
    labels = {"family": "Graph family", "density_bin": "Density bin", "size_bin": "Node-count bin"}
    latex_rows = []
    for dim, order in orders.items():
        sub = long[long.dimension == dim]
        values = order if order else sorted(set(sub.value))
        values = [v for v in values if v in set(sub.value)]
        tab = []
        for v in values:
            row = {labels[dim]: v}
            for scope in ["all harnesses"] + [h for h in HARNESSES if h in set(sub.scope)]:
                vals = {}
                for m in (base.label, new.label):
                    x = sub[(sub.scope == scope) & (sub.value == v) & (sub.model == m)]
                    vals[m] = (x.accuracy.iloc[0], x.n.iloc[0]) if len(x) else None
                tag = "all" if scope == "all harnesses" else H_SHORT.get(scope, scope)
                cell = " / ".join(pct(vals[m][0]) if vals[m] else "–" for m in (base.label, new.label))
                if vals[base.label] and vals[new.label]:
                    cell += f" ({dpts(vals[new.label][0] - vals[base.label][0])})"
                row[tag] = cell
                if scope == "all harnesses":
                    row["n"] = "/".join(str(vals[m][1]) if vals[m] else "0" for m in (base.label, new.label))
                    latex_rows.append({"dimension": labels[dim], "value": v,
                                       base.label: pct(vals[base.label][0]) if vals[base.label] else "–",
                                       new.label: pct(vals[new.label][0]) if vals[new.label] else "–",
                                       "Δ": dpts(vals[new.label][0] - vals[base.label][0]) if vals[base.label] and vals[new.label] else "–"})
            tab.append(row)
        sec.markdown.append(f"**{labels[dim]}** — cells: {base.label} / {new.label} (Δ pts); n = observations "
                            f"{base.label}/{new.label} (all harnesses).\n\n" + md_table(pd.DataFrame(tab)))
        allh = sub[sub.scope == "all harnesses"]
        if {base.label, new.label} <= set(allh.model):
            p = allh.pivot_table(index="value", columns="model", values="accuracy")
            dd = (p[new.label] - p[base.label]).dropna()
            if len(dd):
                sec.observations.append(f"By {labels[dim].lower()}: largest {new.label} gain on '{dd.idxmax()}' "
                                        f"({dpts(dd.max())} pts), smallest on '{dd.idxmin()}' ({dpts(dd.min())} pts)")
    lt = pd.DataFrame(latex_rows)
    if not lt.empty:
        sec.latex["tab_characteristics_compare"] = latex_table(
            lt, "Accuracy (%) by graph characteristics, pooled over harnesses and repeats.",
            "tab:characteristics-compare", colspec="llrrr")
    # logistic regression with a model term (reuses scripts/final/e8_regression.fit_logit)
    if {base.label, new.label} <= set(df.model):
        try:
            reg = _regression(df, new.label)
            sec.csvs["characteristics_regression"] = reg
            t = reg.copy()
            for c in ("coef", "ci_lo", "ci_hi"):
                t[c] = t[c].map(lambda v: f"{v:+.3f}")
            t["odds_ratio"] = t.odds_ratio.map(lambda v: f"{v:.2f}")
            sec.markdown.append(f"Logistic regression `correct ~ log n + 10·density + task + harness + is_{new.label} + "
                                f"is_{new.label}:log n` (Newton-Raphson as in e8_regression; repeats pooled, so CIs are "
                                "optimistic).\n\n" + md_table(t[["term", "coef", "ci_lo", "ci_hi", "odds_ratio"]]))
            inter = reg[reg.term == f"is_{new.label}:log_n"].iloc[0]
            main = reg[reg.term == f"is_{new.label}"].iloc[0]
            sig = "CI excludes 0" if inter.ci_lo > 0 or inter.ci_hi < 0 else "CI includes 0, not significant"
            sec.observations.append(f"Size sensitivity: log n slope changes by {inter.coef:+.3f} for {new.label} "
                                    f"(model main effect {main.coef:+.3f}) [{sig}]")
        except Exception as exc:  # noqa: BLE001
            sec.notes.append(f"regression skipped: {exc}")
    return sec


def _regression(df: pd.DataFrame, new_label: str) -> pd.DataFrame:
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts" / "final"))
    from e8_regression import fit_logit  # noqa: E402
    tasks = sorted(set(df.task) - {"shortest_path"})
    hs = sorted(set(df.harness) - {"baseline_a"})
    names = ["intercept", "log_n", "density"] + [f"task[{t}]" for t in tasks] + [f"harness[{h}]" for h in hs] + \
        [f"is_{new_label}", f"is_{new_label}:log_n"]
    X = np.zeros((len(df), len(names)))
    X[:, 0] = 1
    X[:, 1] = np.log(df.n_nodes.values)
    X[:, 2] = df.density.values * 10
    j = 3
    for t in tasks:
        X[:, j] = (df.task.values == t)
        j += 1
    for h in hs:
        X[:, j] = (df.harness.values == h)
        j += 1
    isn = (df.model.values == new_label).astype(float)
    X[:, j] = isn
    X[:, j + 1] = isn * X[:, 1]
    y = df.correct.values.astype(float)
    beta, se = fit_logit(X, y)
    return pd.DataFrame({"term": names, "coef": beta, "se": se, "ci_lo": beta - 1.96 * se,
                         "ci_hi": beta + 1.96 * se, "odds_ratio": np.exp(beta)})


# ------------------------------------------------------------------ 7 cost

EXP_LABEL = {"scaling": "scaling (E2)", "heldout": "held-out (E1)", "tools": "tool access", "opt_eval": "optimizer evals"}


def section_cost(base: ModelSource, new: ModelSource) -> Section:
    sec = Section("cost", "7. Cost: tokens and wall time")
    rows = []
    for src in (base, new):
        for r in src.runs:
            rows.append({"model": src.label, "experiment": r.experiment,
                         "label": r.condition or (r.run_name if r.experiment == "opt_eval" else r.harness),
                         "split": r.split, "rep": r.rep, "n": r.n, "tokens_total": r.tokens_total,
                         "tokens_per_problem": r.tokens_per_problem, "agent_s_per_problem": r.agent_s_per_problem,
                         "wall_s": r.duration_s,
                         "wall_s_per_problem": (r.duration_s / r.n) if r.duration_s and r.n else np.nan,
                         "attempts": r.attempts})
    df = pd.DataFrame(rows)
    resumed = df[df.attempts > 1]
    if len(resumed):
        sec.notes.append(f"{len(resumed)} run(s) were resumed (attempts.log has >1 start); their summary tokens/time "
                         "cover only the last attempt, so they are excluded from per-problem cost: " +
                         ", ".join(f"{r.model} {r.label}/{r.split}/rep{r.rep}" for r in resumed.itertuples()))
    if df.empty:
        return Section.missing(sec.key, sec.title, "no runs found")
    sec.csvs["cost_per_run"] = df
    sec.notes.append("tokens/problem and agent s/problem come from summary.json (mean over problems, then over repeats); "
                     "wall s/problem = run duration / n and depends on --workers and GPU sharing, so compare it with care.")
    sc = df[(df.experiment == "scaling") & (df.attempts <= 1)]
    if not sc.empty:
        g = sc.groupby(["model", "label", "split"]).agg(tok=("tokens_per_problem", "mean"), agent=("agent_s_per_problem", "mean"),
                                                        wall=("wall_s_per_problem", "mean"), k=("rep", "count")).reset_index()
        sec.csvs["cost_per_problem_scaling"] = g
        tab = []
        for h in [x for x in HARNESSES if x in set(g.label)]:
            for s in sorted(set(g.split), key=split_order):
                row = {"harness": H_SHORT.get(h, h), "split": SPLIT_SHORT.get(s, s)}
                vals = {}
                for m in (base.label, new.label):
                    x = g[(g.model == m) & (g.label == h) & (g.split == s)]
                    vals[m] = x.iloc[0] if len(x) else None
                    row[f"tok {m}"] = f"{x.tok.iloc[0]:,.0f}" if len(x) and pd.notna(x.tok.iloc[0]) else "–"
                for m in (base.label, new.label):
                    x = vals[m]
                    row[f"agent s {m}"] = f"{x.agent:.1f}" if x is not None and pd.notna(x.agent) else "–"
                if vals[base.label] is not None and vals[new.label] is not None and vals[base.label].tok:
                    row["tok ratio"] = f"{vals[new.label].tok / vals[base.label].tok:.2f}×"
                    row["time ratio"] = (f"{vals[new.label].agent / vals[base.label].agent:.2f}×"
                                         if vals[base.label].agent else "–")
                tab.append(row)
        tab = pd.DataFrame(tab)
        sec.markdown.append("Per-problem cost on the scaling splits (mean tokens and mean agent seconds per problem).\n\n" + md_table(tab))
        sec.latex["tab_cost_per_problem_compare"] = latex_table(
            tab, "Per-problem cost on the scaling splits: mean tokens and agent seconds per problem, per model.",
            "tab:cost-compare", wide=True, colspec="ll" + "r" * (len(tab.columns) - 2))
        if {base.label, new.label} <= set(g.model):
            mb = g[g.model == base.label].tok.mean()
            mn = g[g.model == new.label].tok.mean()
            ab = g[g.model == base.label].agent.mean()
            an = g[g.model == new.label].agent.mean()
            sec.observations.append(f"Scaling runs: {new.label} uses {mn / mb:.2f}× the tokens per problem of {base.label} "
                                    f"({mn:,.0f} vs {mb:,.0f}) and {an / ab:.2f}× the agent time ({an:.1f}s vs {ab:.1f}s)")
    # per experiment totals
    tot = df.groupby(["model", "experiment"]).agg(runs=("n", "count"), problems=("n", "sum"),
                                                  tokens=("tokens_total", "sum"), wall_s=("wall_s", "sum")).reset_index()
    opt = []
    for src in (base, new):
        if src.optimizers:
            opt.append({"model": src.label, "experiment": "optimizer search", "runs": len(src.optimizers),
                        "problems": np.nan, "tokens": sum(o["tokens"] for o in src.optimizers),
                        "wall_s": sum(o["wall_s"] for o in src.optimizers)})
        if src.ablations:
            tk = sum(sum(v.get("tokens") or 0 for v in a["variants"]) for a in src.ablations)
            opt.append({"model": src.label, "experiment": "ablation", "runs": sum(len(a["variants"]) + 1 for a in src.ablations),
                        "problems": sum((a["n"] or 0) * (len(a["variants"]) + 1) for a in src.ablations),
                        "tokens": tk, "wall_s": np.nan})
    tot = pd.concat([tot, pd.DataFrame(opt)], ignore_index=True)
    sec.csvs["cost_per_experiment"] = tot
    t = []
    for e in sorted(set(tot.experiment)):
        row = {"experiment": EXP_LABEL.get(e, e)}
        for m in (base.label, new.label):
            x = tot[(tot.model == m) & (tot.experiment == e)]
            row[f"runs {m}"] = int(x.runs.iloc[0]) if len(x) else "–"
            row[f"tokens (M) {m}"] = f"{x.tokens.iloc[0] / 1e6:.1f}" if len(x) and pd.notna(x.tokens.iloc[0]) else "–"
            row[f"wall (h) {m}"] = f"{x.wall_s.iloc[0] / 3600:.2f}" if len(x) and pd.notna(x.wall_s.iloc[0]) and x.wall_s.iloc[0] else "–"
        t.append(row)
    t = pd.DataFrame(t)
    sec.markdown.append("Totals per experiment (sum over runs found; ablation wall time is not logged; optimizer search "
                        "tokens include actor + critic).\n\n" + md_table(t))
    sec.latex["tab_cost_per_experiment_compare"] = latex_table(
        t, "Total tokens and wall time per experiment, per model.", "tab:cost-experiment-compare", wide=True)
    return sec
