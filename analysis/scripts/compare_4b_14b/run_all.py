#!/usr/bin/env python3
"""Side-by-side comparison of two actor models (default: Qwen3-4B vs Qwen3-14B).

    PYTHONPATH=src python analysis/scripts/compare_4b_14b/run_all.py \
        --new results/qwen3-14b/harness_study --out analysis/compare_4b_14b

``--base`` defaults to the frozen 4B result roots (experiments/final plus the
legacy rep1 / ablation trees outside it).  Every section is computed from
whatever subset of results exists; missing ones are listed in SUMMARY.md.

Outputs under --out:
  SUMMARY.md          tables + auto-generated observations (+ caveats)
  csv/*.csv           every table in long form
  tables/*.tex        booktabs LaTeX for the main tables
  figures/*.{png,pdf} accuracy-vs-size, gen gap, per-task heatmap, tools, ablation
  base_reproduction.md  check of the recomputed base numbers vs experiments/final
                        (only when a base root contains E2_repeats/summary.csv)
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "src"))

import data as datamod  # noqa: E402
import figures  # noqa: E402
import tables  # noqa: E402
from layout import load_source  # noqa: E402
from verify_base import verify  # noqa: E402

DEFAULT_BASE = [
    "experiments/final",
    "experiments/qwen3_4b_scaling_full",
    "experiments/review_tool_access",
    "experiments/qwen3_4b_ablation_val",
    "experiments/qwen3_4b_ablation_full",
    "experiments/qwen3_4b_ablation_stress",
]


def _abs(p: str) -> Path:
    q = Path(p)
    return q if q.is_absolute() else (Path.cwd() / q)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", nargs="+", default=DEFAULT_BASE, help="result roots of the base model")
    ap.add_argument("--new", nargs="+", default=["results/qwen3-14b/harness_study"], help="result roots of the new model")
    ap.add_argument("--out", default="analysis/compare_4b_14b")
    ap.add_argument("--base-label", default="4B")
    ap.add_argument("--new-label", default="14B")
    ap.add_argument("--base-critic", default="Qwen2.5-7B-Instruct")
    ap.add_argument("--new-critic", default="Qwen3-14B (self)")
    ap.add_argument("--data-dir", default=str(ROOT / "data"))
    ap.add_argument("--no-figures", action="store_true")
    ap.add_argument("--no-verify", action="store_true", help="skip the base reproduction check")
    args = ap.parse_args(argv)

    out = _abs(args.out)
    for sub in ("csv", "tables", "figures"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    global_notes: list[str] = []

    data_dir = datamod.ensure_splits(_abs(args.data_dir), out / "_cache" / "data", global_notes)
    split_ids, feats = datamod.load_records(data_dir)

    base = load_source(args.base_label, [_abs(p) for p in args.base], args.base_critic, split_ids)
    new = load_source(args.new_label, [_abs(p) for p in args.new], args.new_critic, split_ids)

    shared = set(base.summary_models) & set(new.summary_models)
    if shared:
        global_notes.append(f"WARNING: both sources contain runs recorded with model name(s) {sorted(shared)}; "
                            "check that --new really points at the new model's results")
    sections = {}
    for fn in (tables.section_scaling, tables.section_per_task, tables.section_tools,
               tables.section_optimizers, tables.section_ablation):
        s = fn(base, new)
        sections[s.key] = s
    s = tables.section_characteristics(base, new, feats)
    sections[s.key] = s
    s = tables.section_cost(base, new)
    sections[s.key] = s

    for s in sections.values():
        for name, df in s.csvs.items():
            df.to_csv(out / "csv" / f"{name}.csv", index=False)
        for name, tex in s.latex.items():
            (out / "tables" / f"{name}.tex").write_text(tex)

    figs = []
    if not args.no_figures:
        F = out / "figures"
        sc, pt, tl, ab = (sections.get(k) for k in ("scaling", "per_task", "tools", "ablation"))
        figs += figures.fig_accuracy_vs_size(sc.csvs.get("scaling_summary"), base.label, new.label, F)
        figs += figures.fig_gen_gap(sc.csvs.get("gen_gap"), base.label, new.label, F)
        figs += figures.fig_per_task_heatmap(pt.csvs.get("per_task_delta"), base.label, new.label, F)
        figs += figures.fig_tools(tl.csvs.get("tools_summary"), base.label, new.label, F)
        figs += figures.fig_ablation_scatter(ab.csvs.get("ablation_long"), base.label, new.label, F)

    repro_bad = None
    if not args.no_verify:
        finals = [r for r in base.roots if (r / "E2_repeats" / "summary.csv").exists()]
        if finals:
            md, repro_bad = verify(base, finals[0], sections, feats)
            (out / "base_reproduction.md").write_text(md)

    write_summary(out, args, base, new, sections, figs, global_notes, repro_bad)
    print(f"wrote {out/'SUMMARY.md'}")
    for s in sections.values():
        print(f"  {s.title}: {'ok' if s.available else 'MISSING — ' + '; '.join(s.notes)}")
    if repro_bad is not None:
        print(f"  base reproduction: {len(repro_bad)} mismatch(es) (see base_reproduction.md)")
    return 0


def write_summary(out, args, base, new, sections, figs, global_notes, repro_bad):
    L = [f"# {args.new_label} vs {args.base_label}: comparison summary", "",
         f"Generated {dt.datetime.now().strftime('%Y-%m-%d %H:%M')} by `analysis/scripts/compare_4b_14b/run_all.py`.", "",
         f"- **{args.base_label}** roots: " + ", ".join(f"`{p}`" for p in args.base) + f" (critic: {args.base_critic})",
         f"- **{args.new_label}** roots: " + ", ".join(f"`{p}`" for p in args.new) + f" (critic: {args.new_critic})",
         "- Accuracy in %, mean ± population std over repeats; † marks a single run.",
         "- Observation flags: `single run` = at least one side has one repeat; `n.s.` = McNemar (paired by problem "
         f"id, stacked over repeats) p ≥ {tables.ALPHA}; `no paired test` = per-problem results unavailable.",
         ""]
    warns = [n for n in global_notes if n.startswith("WARNING")]
    if warns:
        L += [f"> **{w}**" for w in warns] + [""]
    cov = [("scaling (E2_repeats)", lambda m: len(m.select("scaling"))),
           ("held-out (E1)", lambda m: len(m.select("heldout"))),
           ("tool access (E2_tool_access)", lambda m: len(m.select("tools"))),
           ("no-tools 32k (E11)", lambda m: len(m.select("notools_32k"))),
           ("optimizer searches (E3/E4)", lambda m: len(m.optimizers)),
           ("optimizer evals", lambda m: len(m.select("opt_eval"))),
           ("ablations (label × split)", lambda m: len(m.ablations)),
           ("runs with per-problem correctness", lambda m: sum(r.per_problem is not None for r in m.runs))]
    L += ["## Coverage (runs found)", "", f"| results | {base.label} | {new.label} |", "|---|---:|---:|"]
    for name, fn in cov:
        nb, nn = fn(base), fn(new)
        L.append(f"| {name} | {nb} | {nn if nn else '**0 — not available yet**'} |")
    L.append("")
    missing = [s for s in sections.values() if not s.available]
    if missing:
        L += ["## Not available", ""] + [f"- {s.title}: {'; '.join(s.notes)}" for s in missing] + [""]

    obs = [(s.title, o) for s in sections.values() if s.available for o in s.observations]
    if obs:
        L += ["## Observations (auto-generated)", ""]
        cur = None
        for title, o in obs:
            if title != cur:
                L.append(f"\n**{title}**\n")
                cur = title
            L.append(f"- {o}")
        L.append("")

    for s in sections.values():
        if not s.available:
            continue
        L += [f"## {s.title}", ""]
        for block in s.markdown:
            L += [block, ""]
        for n in s.notes:
            L.append(f"> note: {n}")
        if s.notes:
            L.append("")

    if figs:
        L += ["## Figures", ""] + [f"- `{Path(p).relative_to(out)}`" for p in figs if p.endswith(".png")] + [""]
        L += ["LaTeX tables: " + ", ".join(f"`tables/{p.name}`" for p in sorted((out / 'tables').glob('*.tex'))), ""]
    L += ["## Data provenance and caveats", ""]
    for src in (base, new):
        for n in src.notes:
            L.append(f"- {src.label}: {n}")
    for n in global_notes:
        L.append(f"- {n}")
    if repro_bad is not None:
        L.append(f"- Base reproduction check vs experiments/final: {len(repro_bad)} mismatch(es); see `base_reproduction.md`.")
    (out / "SUMMARY.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
