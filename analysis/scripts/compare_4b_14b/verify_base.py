"""Check that the base-model numbers recomputed here match experiments/final.

Compares against the frozen aggregates (E2_repeats/{summary,gen_gap,mcnemar}.csv,
E2_tool_access/summary.csv, E3_optimizers/summary.csv,
E8_characteristics/characteristics.csv) and the headline numbers quoted in
RESULTS_INDEX.md.  Writes nothing itself; returns markdown + mismatch list.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

from graphharness.stats import mcnemar

from layout import ModelSource

TOL = 0.0006  # accuracy units (0.06 points): rounding in the quoted numbers

# (description, harness/condition, split, expected mean %, expected std %) from RESULTS_INDEX.md
HEADLINES = [
    ("scaling A small", "scaling", "baseline_a", "test_small", 89.3, 1.6),
    ("scaling B large", "scaling", "baseline_b", "test_large", 90.7, 3.7),
    ("scaling v2 small", "scaling", "baseline_b_v2", "test_small", 95.8, 1.4),
    ("scaling v2 large", "scaling", "baseline_b_v2", "test_large", 85.3, 0.5),
    ("scaling B stress (k=4)", "scaling", "baseline_b", "test_stress", 74.5, 8.4),
    ("scaling v2 stress", "scaling", "baseline_b_v2", "test_stress", 73.3, 0.9),
    ("tools v2 small", "tools", "baseline_b_v2_tools", "test_small", 96.4, 0.3),
    ("text v2 small", "tools", "baseline_b_v2_text", "test_small", 35.8, 0.6),
    ("held-out A fresh", "heldout", "baseline_a", "test_small_fresh", 88.4, 1.3),
    ("held-out B fresh", "heldout", "baseline_b", "test_small_fresh", 93.8, 0.8),
    ("held-out v2 fresh", "heldout", "baseline_b_v2", "test_small_fresh", 95.8, 0.8),
]


def _close(a, b, tol=TOL):
    return a is not None and b is not None and not (isinstance(a, float) and math.isnan(a)) and abs(a - b) <= tol


def verify(base: ModelSource, final_dir: Path, sections: dict, feats: dict) -> tuple[str, list[str]]:
    lines = [f"# Base-model reproduction check ({base.label} vs `{final_dir}`)", ""]
    bad: list[str] = []

    # headline numbers
    lines += ["## Headline numbers (RESULTS_INDEX.md)", "", "| item | expected | recomputed | k | ok |", "|---|---:|---:|---:|---|"]
    for desc, exp, key, split, m, s in HEADLINES:
        runs = [r for r in base.select(exp) if (r.condition or r.harness) == key and r.split == split]
        if not runs:
            lines.append(f"| {desc} | {m}±{s} | missing | 0 | – |")
            continue
        v = np.array([r.accuracy for r in runs])
        mm, ss = 100 * v.mean(), 100 * v.std(ddof=0)
        ok = abs(mm - m) <= 0.051 and abs(ss - s) <= 0.051
        if not ok:
            bad.append(f"headline {desc}: expected {m}±{s}, got {mm:.2f}±{ss:.2f} (k={len(v)})")
        lines.append(f"| {desc} | {m}±{s} | {mm:.1f}±{ss:.1f} | {len(v)} | {'yes' if ok else '**NO**'} |")

    # E2 summary
    p = final_dir / "E2_repeats/summary.csv"
    sc = sections.get("scaling")
    if p.exists() and sc is not None and "scaling_summary" in sc.csvs:
        ref = pd.read_csv(p)
        mine = sc.csvs["scaling_summary"]
        mine = mine[mine.model == base.label]
        n_ok = 0
        for _, r in ref.iterrows():
            x = mine[(mine.harness == r.harness) & (mine.split == r.split)]
            if x.empty:
                bad.append(f"E2 {r.harness}/{r.split}: missing in recomputation")
                continue
            x = x.iloc[0]
            if _close(x["mean"], r["mean"]) and _close(x["std"], r["std"]) and int(x.k) == int(r.repeats):
                n_ok += 1
            else:
                bad.append(f"E2 {r.harness}/{r.split}: final {r['mean']:.4f}±{r['std']:.4f} (k={r.repeats}) vs "
                           f"recomputed {x['mean']:.4f}±{x['std']:.4f} (k={x.k})")
        lines += ["", f"- E2_repeats/summary.csv: {n_ok}/{len(ref)} cells match (mean, std, k)."]
    p = final_dir / "E2_repeats/gen_gap.csv"
    if p.exists() and sc is not None and "gen_gap" in sc.csvs:
        ref = pd.read_csv(p)
        g = sc.csvs["gen_gap"]
        g = g[(g.model == base.label) & (g.gap == "small−large")]
        n_ok = 0
        for _, r in ref.iterrows():
            x = g[g.harness == r.harness]
            if len(x) and _close(x.delta_gen.iloc[0], r.delta_gen) and _close(x.se.iloc[0], r["std"]):
                n_ok += 1
            else:
                bad.append(f"gen_gap {r.harness}: final {r.delta_gen:.4f}±{r['std']:.4f} vs recomputed "
                           f"{(x.delta_gen.iloc[0] if len(x) else float('nan')):.4f}")
        lines.append(f"- E2_repeats/gen_gap.csv: {n_ok}/{len(ref)} rows match.")

    # per-rep McNemar from reconstructed per-problem correctness
    p = final_dir / "E2_repeats/mcnemar.csv"
    if p.exists():
        ref = pd.read_csv(p)
        pp = {(r.harness, r.split, r.rep): r.per_problem for r in base.select("scaling") if r.per_problem is not None}
        n_ok = n_skip = 0
        for _, r in ref.iterrows():
            a, b = pp.get((r.harness_x, r.split, int(r["repeat"]))), pp.get((r.harness_y, r.split, int(r["repeat"])))
            if a is None or b is None:
                n_skip += 1
                continue
            ids = sorted(set(a) & set(b))
            res = mcnemar([a[i] for i in ids], [b[i] for i in ids])
            if res["a_only"] == r.a_only and res["b_only"] == r.b_only and abs(res["p_value"] - r.p_value) < 1e-9:
                n_ok += 1
            else:
                bad.append(f"mcnemar {r.harness_x} vs {r.harness_y} {r.split} rep{r['repeat']}: final "
                           f"{r.a_only}/{r.b_only} p={r.p_value:.4f} vs recomputed {res['a_only']}/{res['b_only']} p={res['p_value']:.4f}")
        lines.append(f"- E2_repeats/mcnemar.csv: {n_ok}/{len(ref)} rows reproduced exactly from reconstructed per-problem "
                     f"correctness ({n_skip} skipped: per-problem correctness not recoverable).")

    # tool access
    p = final_dir / "E2_tool_access/summary.csv"
    if p.exists():
        ref = pd.read_csv(p)
        runs = {(r.condition, r.split, r.rep): r.accuracy for r in base.select("tools")}
        n_ok = sum(1 for _, r in ref.iterrows() if _close(runs.get((r.condition, r.split, int(r["repeat"]))), r.accuracy, 1e-9))
        for _, r in ref.iterrows():
            if not _close(runs.get((r.condition, r.split, int(r["repeat"]))), r.accuracy, 1e-9):
                bad.append(f"tool access {r.condition}/{r.split}/rep{r['repeat']}: final {r.accuracy} vs {runs.get((r.condition, r.split, int(r['repeat'])))}")
        lines.append(f"- E2_tool_access/summary.csv: {n_ok}/{len(ref)} runs match.")

    # optimizers
    p = final_dir / "E3_optimizers/summary.csv"
    op = sections.get("optimizers")
    if p.exists() and op is not None and "optimizers" in op.csvs:
        ref = pd.read_csv(p)
        mine = op.csvs["optimizers"]
        mine = mine[mine.model == base.label]
        n_ok = 0
        for _, r in ref.iterrows():
            cand = mine[(mine.tokens == r.total_tokens)]
            if cand.empty:
                bad.append(f"optimizer {r.optimizer} ({r.total_tokens} tokens): not found")
                continue
            c = cand.iloc[0]
            ok = (int(c.accepted) == int(r.accepted) and int(c.rounds) == int(r.rounds)
                  and _close(c.init_val, r.init_val, 1e-9) and _close(c.best_val, r.best_val, 1e-9))
            for col, s in [("small_fresh", "test_small_fresh"), ("medium", "test_medium"),
                           ("large", "test_large"), ("stress", "test_stress")]:
                if pd.notna(r[col]):
                    ok &= _close(c.get(f"eval_{s}"), float(r[col]), 1e-9)
            n_ok += ok
            if not ok:
                bad.append(f"optimizer {r.optimizer} {c.run}: final row differs from recomputation")
        lines.append(f"- E3_optimizers/summary.csv: {n_ok}/{len(ref)} rows match (accepted, rounds, val, evals).")

    # characteristics on rep1 (E8 used the frozen rep1 scaling scores)
    p = final_dir / "E8_characteristics/characteristics.csv"
    if p.exists() and feats:
        ref = pd.read_csv(p)
        name = {"Baseline A": "baseline_a", "Baseline B": "baseline_b", "Baseline B v2": "baseline_b_v2"}
        rows = []
        for r in base.select("scaling"):
            if r.rep == 1 and r.per_problem is not None:
                for pid, ok in r.per_problem.items():
                    if pid in feats:
                        rows.append({"harness": r.harness, "correct": ok, **feats[pid]})
        df = pd.DataFrame(rows)
        n_ok = n_skip = 0
        key = {"by_density": "density_bin", "by_family": "family", "by_task": "task"}
        for _, r in ref.iterrows():
            h = name.get(r.run)
            if h is None or df.empty or key.get(r.section) is None:
                continue
            sub = df[(df.harness == h) & (df[key[r.section]] == r.value)]
            expected_total = 450
            if len(df[df.harness == h]) != expected_total:
                n_skip += 1
                continue
            if len(sub) == r.n and _close(sub.correct.mean(), r.accuracy, 1e-9):
                n_ok += 1
            else:
                bad.append(f"E8 {r.run} {r.section}={r.value}: final n={r.n} acc={r.accuracy:.4f} vs "
                           f"recomputed n={len(sub)} acc={(sub.correct.mean() if len(sub) else float('nan')):.4f}")
        lines.append(f"- E8_characteristics/characteristics.csv (rep1): {n_ok} rows match, {n_skip} skipped "
                     "(harness lacks complete per-problem rep1 data).")

    lines += ["", "## Mismatches", ""] + ([f"- {b}" for b in bad] if bad else ["- none"])
    return "\n".join(lines) + "\n", bad
