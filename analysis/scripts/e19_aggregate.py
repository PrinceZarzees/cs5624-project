"""Aggregate E19: 14B optimizer seeds (SkillOpt / GEPA / RRSI from harness A, small vs medium val).

Usage (repo root):
    python3 analysis/scripts/e19_aggregate.py [--out results/qwen3-14b/harness_study/E19_optimizer_seeds]

Writes <out>/e19_per_run.csv (one row per optimizer run = method x val x seed) and
<out>/e19_summary.csv / .md (mean +- sd over seeds per method x val). Accuracy = % exactly right,
mean over the 3 test repeats; stress30 uses the 5 original tasks (reachability excluded, as E18).

Where the numbers come from:
  - seeds 5625/5626: E19_optimizer_seeds/<run>/eval/rep<R>/<split>/scores.jsonl
  - seed 5624 (the original E3 runs, linked as E19_optimizer_seeds/<run>_s5624/opt):
      valmed  stress30   E18_big_splits/rep<R>/<method>_baseline_a_valmed/test_stress30
              small      E3_optimizers/eval_<method>_baseline_a_valmed/rep<R>/test_small_fresh
      skillopt small: stress30 from E19 eval (job 1059359), small from E3_optimizers/eval_skillopt_baseline_a
  - runs that accepted no edit (UNCHANGED) = harness A:
      stress30 E18_big_splits/rep<R>/baseline_a/test_stress30
      small    E19_optimizer_seeds/start_baseline_a/rep<R>/test_small_fresh
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics as st
from pathlib import Path

Q14 = Path("results/qwen3-14b/harness_study")
E19 = Q14 / "E19_optimizer_seeds"
TASKS5 = {"shortest_path", "connected_components", "cycle_detection", "diameter", "max_clique"}
METHODS = ["skillopt", "gepa", "rrsi"]
VALS = ["small", "valmed"]
SEEDS = [5624, 5625, 5626]
REPS = [1, 2, 3]


def acc(scores: Path, tasks=TASKS5) -> dict | None:
    if not scores.is_file():
        return None
    rows = [json.loads(l) for l in scores.open() if l.strip()]
    rows = [r for r in rows if r.get("task") in tasks]
    if not rows:
        return None
    by_task: dict[str, list[bool]] = {}
    for r in rows:
        by_task.setdefault(r["task"], []).append(bool(r.get("correct")))
    return {"acc": 100 * sum(bool(r.get("correct")) for r in rows) / len(rows), "n": len(rows),
            "by_task": {t: 100 * sum(v) / len(v) for t, v in by_task.items()}}


def opt_info(opt: Path, method: str) -> dict:
    name = "gepa_summary.json" if method == "gepa" else "optimization_summary.json"
    f = opt / name
    if not f.is_file():
        return {}
    d = json.loads(f.read_text())
    hist = [json.loads(l) for l in (opt / "history.jsonl").open() if l.strip()] \
        if (opt / "history.jsonl").is_file() else d.get("history", [])
    best, improving = None, 0
    for h in hist:
        b = h.get("best_val_accuracy")
        if b is None:
            continue
        if best is not None and b > best + 1e-9:
            improving += 1
        best = b if best is None else max(best, b)
    return {"val_start": 100 * d.get("initial_val_accuracy", float("nan")),
            "val_best": 100 * d.get("best_val_accuracy", float("nan")),
            "edits_kept": improving, "rounds": len([h for h in hist if h.get("round", 0) > 0]),
            "opt_tokens_M": d.get("total_tokens", 0) / 1e6, "opt_min": d.get("duration_s", 0) / 60}


def split_paths(method: str, val: str, seed: int, unchanged: bool) -> dict[str, list[Path]]:
    run = f"{method}_baseline_a_{val}_s{seed}"
    ev = E19 / run / "eval"
    p = {s: [ev / f"rep{r}" / s / "scores.jsonl" for r in REPS] for s in ("test_stress30", "test_small_fresh")}
    if unchanged:
        p["test_stress30"] = [Q14 / f"E18_big_splits/rep{r}/baseline_a/test_stress30/scores.jsonl" for r in REPS]
        p["test_small_fresh"] = [E19 / f"start_baseline_a/rep{r}/test_small_fresh/scores.jsonl" for r in REPS]
    elif seed == 5624:
        suf = "_valmed" if val == "valmed" else ""
        p["test_small_fresh"] = [Q14 / f"E3_optimizers/eval_{method}_baseline_a{suf}/rep{r}/test_small_fresh/scores.jsonl" for r in REPS]
        if val == "valmed":
            p["test_stress30"] = [Q14 / f"E18_big_splits/rep{r}/{method}_baseline_a_valmed/test_stress30/scores.jsonl" for r in REPS]
    return p


def is_unchanged(method: str, val: str, seed: int) -> bool | None:
    run = E19 / f"{method}_baseline_a_{val}_s{seed}"
    if (run / "eval" / "UNCHANGED.json").is_file():
        return True
    if seed == 5624:
        suf = "_valmed" if val == "valmed" else ""
        return (Q14 / f"E3_optimizers/eval_{method}_baseline_a{suf}/UNCHANGED.json").is_file()
    if (run / "eval" / "harness.json").is_file():
        return False
    return None  # not evaluated yet


def fmt(xs: list[float]) -> str:
    xs = [x for x in xs if x == x]
    if not xs:
        return "–"
    if len(xs) == 1:
        return f"{xs[0]:.1f}"
    return f"{st.mean(xs):.1f} ± {st.stdev(xs):.1f}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(E19))
    out = Path(ap.parse_args().out)
    rows = []
    for m in METHODS:
        for v in VALS:
            for s in SEEDS:
                run = f"{m}_baseline_a_{v}_s{s}"
                unch = is_unchanged(m, v, s)
                info = opt_info(E19 / run / "opt", m)
                row = {"method": m, "val": v, "seed": s, "status": {True: "unchanged", False: "edited", None: "pending"}[unch], **info}
                if unch is not None:
                    for split, paths in split_paths(m, v, s, unch).items():
                        accs = [a for a in (acc(p) for p in paths) if a]
                        key = "stress30" if split == "test_stress30" else "small"
                        row[f"{key}_reps"] = len(accs)
                        row[key] = st.mean(a["acc"] for a in accs) if accs else float("nan")
                        if key == "stress30" and accs:
                            row["stress30_clique"] = st.mean(a["by_task"].get("max_clique", float("nan")) for a in accs)
                            row["stress30_diameter"] = st.mean(a["by_task"].get("diameter", float("nan")) for a in accs)
                rows.append(row)
    cols = ["method", "val", "seed", "status", "edits_kept", "rounds", "val_start", "val_best", "small", "small_reps",
            "stress30", "stress30_reps", "stress30_clique", "stress30_diameter", "opt_tokens_M", "opt_min"]
    with (out / "e19_per_run.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()})
    # seed summary
    lines = ["| Optimizer | val | seeds done | edits kept | val best | small (fresh) | stress30 (5 tasks) | stress30 max clique |",
             "|---|---|---|---|---|---|---|---|"]
    summ = []
    for m in METHODS:
        for v in VALS:
            rs = [r for r in rows if r["method"] == m and r["val"] == v and r["status"] != "pending" and r.get("stress30_reps")]
            g = lambda k: [r.get(k, float("nan")) for r in rs]
            lines.append(f"| {m} | {v} | {len(rs)} | {fmt(g('edits_kept'))} | {fmt(g('val_best'))} | {fmt(g('small'))} | "
                         f"{fmt(g('stress30'))} | {fmt(g('stress30_clique'))} |")
            summ.append({"method": m, "val": v, "n_seeds": len(rs),
                         "stress30_mean": st.mean(g("stress30")) if rs else "",
                         "stress30_sd": st.stdev(g("stress30")) if len(rs) > 1 else "",
                         "small_mean": st.mean(g("small")) if rs else "",
                         "small_sd": st.stdev(g("small")) if len(rs) > 1 else ""})
    with (out / "e19_summary.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summ[0]))
        w.writeheader(); w.writerows(summ)
    md = "\n".join(["# E19 optimizer seeds (Qwen3-14B, start harness A)", "",
                    "Mean ± sd over optimizer seeds (each seed = mean of 3 test repeats). "
                    "Seeds 5624 (original E3), 5625, 5626. Unchanged runs count as harness A.", ""] + lines)
    (out / "e19_summary.md").write_text(md + "\n")
    print(md)
    print(f"\nper-run: {out/'e19_per_run.csv'}")


if __name__ == "__main__":
    main()
