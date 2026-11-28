#!/usr/bin/env python3
"""T3 analysis: optimizer run summaries, learning curves and cost.

    python scripts/gh3/t3_analyze.py                    # all runs under results/qwen3-14b/gh3/t3_optimize/opt
    python scripts/gh3/t3_analyze.py --curve            # + learning-curve rows per accepted checkpoint
    python scripts/gh3/t3_analyze.py --json out.json

Dev accuracy of a harness comes from <T3>/runs/<run>/<split>/rep*/summary.json (final
harness, 3 reps), <T3>/runs_curve/<run>__rNN/<split>/rep1 (intermediate checkpoints) and
the coordinator's baseline runs (round 0 = baseline_a_py_nolib for a_* runs, else
baseline_c_scale_nolib). A split that the run
used for acceptance is marked with '*' (not clean for that run).
"""
from __future__ import annotations

import argparse
import json
import statistics as st
from pathlib import Path

T3 = Path("results/qwen3-14b/gh3/t3_optimize")
BASES = Path("results/qwen3-14b/gh3/baselines/runs")


def base_dir(name: str) -> Path:
    """Round-0 harness of a run: baseline_a for a_* runs, else baseline_c."""
    return BASES / ("baseline_a_py_nolib" if name.startswith("a_") else "baseline_c_scale_nolib")
SPLITS = ["val", "val_medium", "gh3_dev_large"]


def dirty(name: str) -> set[str]:
    if "_vboth" in name:
        return {"val", "val_medium"}
    if "_vmed" in name:
        return {"val_medium"}
    if "_val" in name:
        return {"val"}
    return set()


def dev_acc(run_dir: Path, split: str) -> list[float]:
    accs = []
    for f in sorted((run_dir / split).glob("rep*/summary.json")):
        d = json.loads(f.read_text())
        if d.get("errors", 0) == 0:
            accs.append(d["overall"]["accuracy"])
    return accs


def dev_tokens(run_dir: Path, split: str) -> list[float]:
    out = []
    for f in sorted((run_dir / split).glob("rep*/summary.json")):
        d = json.loads(f.read_text())
        tok = d.get("tokens")
        if isinstance(tok, dict):
            tok = tok.get("total") or (tok.get("prompt", 0) + tok.get("completion", 0))
        if tok and d.get("n"):
            out.append(tok / d["n"])
    return out


def fmt(vals, mark=""):
    if not vals:
        return "-"
    m = 100 * st.mean(vals)
    sd = f"±{100 * st.stdev(vals):.1f}" if len(vals) > 1 else ""
    return f"{m:.1f}{sd}{mark}"


def load_summary(opt_dir: Path) -> dict | None:
    for name in ("optimization_summary.json", "gepa_summary.json"):
        f = opt_dir / name
        if f.exists():
            return json.loads(f.read_text())
    return None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--curve", action="store_true")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    rows, curves = [], []
    for opt_dir in sorted((T3 / "opt").iterdir()):
        if not opt_dir.is_dir():
            continue
        s = load_summary(opt_dir)
        hist = [json.loads(l) for l in (opt_dir / "history.jsonl").read_text().splitlines()
                ] if (opt_dir / "history.jsonl").exists() else []
        name = opt_dir.name
        accepted = [h["round"] for h in hist if h.get("round", 0) > 0 and h.get("accepted")]
        seen = max([h.get("train_problems_seen") or 0 for h in hist] or [0])
        row = {
            "run": name, "done": s is not None,
            "rounds": len([h for h in hist if h.get("round", 0) > 0]),
            "accepted_rounds": accepted,
            "train_seen": seen,
            "opt_init_val": s and s["initial_val_accuracy"],
            "opt_best_val": s and s["best_val_accuracy"],
            "opt_tokens": s and s["total_tokens"],
            "opt_hours": s and s.get("duration_s", 0) / 3600,
            "dirty": sorted(dirty(name)),
        }
        fin = T3 / "runs" / name
        for sp in SPLITS:
            row[sp] = dev_acc(fin, sp)
            row[sp + "_tok"] = dev_tokens(fin, sp)
        rows.append(row)
        if a.curve:
            pts = [(0, 0, base_dir(name))]
            for r in accepted:
                seen_r = next((h.get("train_problems_seen") for h in hist if h.get("round") == r), None)
                d = T3 / "runs_curve" / f"{name}__r{r:02d}"
                pts.append((r, seen_r, d if d.exists() else fin))
            if accepted:  # final checkpoint = final harness (3 reps)
                pts[-1] = (pts[-1][0], pts[-1][1], fin)
            for r, seen_r, d in pts:
                curves.append({"run": name, "round": r, "train_seen": seen_r,
                               **{sp: dev_acc(d, sp) for sp in SPLITS}})

    bases = {b: {sp: dev_acc(BASES / b, sp) for sp in SPLITS}
             for b in ("baseline_a_py_nolib", "baseline_c_scale_nolib")}
    print("| run | done | accepted rounds | train seen | opt val init->best | "
          + " | ".join(SPLITS) + " | opt tokens (M) | opt h |")
    print("|---|---|---|---|---|" + "---|" * len(SPLITS) + "---|---|")
    for b, accs in bases.items():
        print(f"| {b} | | | | | " + " | ".join(fmt(accs[sp]) for sp in SPLITS) + " | | |")
    for r in rows:
        ov = (f"{100 * r['opt_init_val']:.1f}->{100 * r['opt_best_val']:.1f}"
              if r["done"] else "-")
        cells = [fmt(r[sp], "*" if sp in r["dirty"] else "") for sp in SPLITS]
        tok = f"{r['opt_tokens'] / 1e6:.1f}" if r["opt_tokens"] else "-"
        hrs = f"{r['opt_hours']:.2f}" if r["opt_hours"] else "-"
        print(f"| {r['run']} | {'y' if r['done'] else 'n'} | {r['accepted_rounds']} | "
              f"{r['train_seen']} | {ov} | " + " | ".join(cells) + f" | {tok} | {hrs} |")
    print("\n'*' = split used for acceptance by this run (not clean).")
    if a.curve:
        print("\n| run | round | train problems seen | " + " | ".join(SPLITS) + " |")
        print("|---|---|---|" + "---|" * len(SPLITS))
        for c in curves:
            dset = dirty(c["run"])
            print(f"| {c['run']} | {c['round']} | {c['train_seen'] or 0} | "
                  + " | ".join(fmt(c[sp], "*" if sp in dset and c["round"] else "")
                               for sp in SPLITS) + " |")
    if a.json:
        Path(a.json).write_text(json.dumps({"runs": rows, "curves": curves, "baselines": bases},
                                           indent=2))


if __name__ == "__main__":
    main()
