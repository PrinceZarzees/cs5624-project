#!/usr/bin/env python3
"""C5: aggregate HDA phase-1 (accuracy) and phase-2 (quality, feasible) grids for 4B / 14B / gpt-oss-120b."""
import json, glob, statistics as st, collections, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
P1 = {"Qwen3-4B": "experiments/hda/optimizers/final/unoptimized", "Qwen3-14B": "results/qwen3-14b/hda/phase1",
      "gpt-oss-120b": "results/gpt-oss-120b/hda/phase1"}
P2 = {"Qwen3-4B (1 seed)": "experiments/hda/phase2_grid_3it", "Qwen3-14B": "results/qwen3-14b/hda/phase2",
      "gpt-oss-120b": "results/gpt-oss-120b/hda/phase2"}
SPL = ["test_small", "test_medium", "test_large", "test_xl", "test_stress"]
out = ["# C5: HDA (model writes one C++ solver per task) across models", "",
       "Protocol (all models): k=5 examples, 3 iterations, 8 tool steps, seeds 0-2, 32k context (gpt-oss 64k).",
       "Accuracy = share of test graphs solved exactly by the frozen program (no LLM at test time).", "",
       "## Phase 1: 10 polynomial tasks, mean over tasks and seeds", "",
       "| model | condition | runs | val | " + " | ".join(SPL) + " |", "|---|---|---:|---:|" + "---:|" * len(SPL)]
per_task = collections.defaultdict(dict)
for m, d in P1.items():
    for cond in ("given", "hidden"):
        fs = sorted(glob.glob(str(ROOT / d / f"*__{cond}__k5__s*/final.json")))
        if not fs: continue
        rs = [json.load(open(f)) for f in fs]
        cells = [f"{st.mean(max(0.0, r['best_val_acc']) for r in rs):.3f}"]
        for s in SPL:
            v = [r.get("test", {}).get(s, {}).get("accuracy", 0.0) for r in rs]   # no valid submission = 0
            cells.append(f"{st.mean(v):.3f}" if v else "–")
        out.append(f"| {m} | {cond} | {len(rs)} | " + " | ".join(cells) + " |")
        byt = collections.defaultdict(list)
        for f, r in zip(fs, rs):
            t = Path(f).parent.name.split("__")[0]
            byt[t].append(st.mean(r.get("test", {}).get(s, {}).get("accuracy", 0.0) for s in SPL))
        for t, v in byt.items(): per_task[(t, cond)][m] = st.mean(v)
out += ["", "## Phase 1 per task (mean test accuracy over 5 sizes and 3 seeds)", "",
        "| task | condition | " + " | ".join(P1) + " |", "|---|---|" + "---:|" * len(P1)]
for (t, c) in sorted(per_task):
    out.append(f"| {t} | {c} | " + " | ".join(f"{per_task[(t, c)].get(m, float('nan')):.2f}" for m in P1) + " |")
out += ["", "## Phase 2: NP-hard tasks, statement given (quality = value / best known; 0 if infeasible)", "",
        "| model | task | runs | " + " | ".join(SPL) + " |", "|---|---|---:|" + "---|" * len(SPL)]
for m, d in P2.items():
    for task in ("max_clique", "max_independent_set", "min_vertex_cover"):
        fs = sorted(glob.glob(str(ROOT / d / f"{task}*/final.json"))) or sorted(glob.glob(str(ROOT / d / task / "final.json")))
        if not fs: continue
        rs = [json.load(open(f)) for f in fs]
        cells = []
        for s in SPL:
            q = [r.get("test", {}).get(s, {}).get("quality", 0.0) for r in rs]
            fe = [r.get("test", {}).get(s, {}).get("feasible", 0.0) for r in rs]
            cells.append(f"{st.mean(q):.2f} (F {st.mean(fe):.2f})" if q else "–")
        out.append(f"| {m} | {task} | {len(rs)} | " + " | ".join(cells) + " |")
tok = {}
for m, d in P1.items():
    fs = glob.glob(str(ROOT / d / "*/final.json"))
    t = [json.load(open(f)).get("tokens", {}) for f in fs]
    pt = [x.get("prompt", 0) if isinstance(x, dict) else 0 for x in t]
    ct = [x.get("completion", 0) if isinstance(x, dict) else 0 for x in t]
    if pt: tok[m] = (st.mean(pt), st.mean(ct))
out += ["", "Mean tokens per phase-1 run (prompt / completion): " + "; ".join(f"{m} {p:,.0f} / {c:,.0f}" for m, (p, c) in tok.items())]
(ROOT / "analysis/C5_HDA_MODELS.md").write_text("\n".join(out) + "\n")
print("\n".join(out))
