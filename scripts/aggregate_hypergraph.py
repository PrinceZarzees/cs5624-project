#!/usr/bin/env python3
"""Aggregate E_hypergraph baseline, repeat, and optimized harness evaluations."""
from __future__ import annotations

import csv
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from graphharness.stats import mcnemar, wilson_ci  # noqa: E402

ROOT = Path("experiments/final/E_hypergraph")
SPLITS = ["test_small_fresh", "test_medium", "test_large"]

HARNESS_PATHS: dict[str, dict[int, Path]] = {
    "hg_baseline_a": {
        1: ROOT / "baselines/hg_baseline_a",
        2: ROOT / "repeats/hg_baseline_a/rep2",
        3: ROOT / "repeats/hg_baseline_a/rep3",
    },
    "hg_baseline_b_v2": {
        1: ROOT / "baselines/hg_baseline_b_v2",
        2: ROOT / "repeats/hg_baseline_b_v2/rep2",
        3: ROOT / "repeats/hg_baseline_b_v2/rep3",
    },
    "hg_optimized": {
        1: ROOT / "eval_optimized/rep1",
        2: ROOT / "eval_optimized/rep2",
        3: ROOT / "eval_optimized/rep3",
    },
    "hg_skillopt": {
        1: ROOT / "eval_skillopt/rep1",
    },
}


def read_summary(path: Path, canonical_harness: str) -> dict:
    d = json.loads(path.read_text(encoding="utf-8"))
    o = d["overall"]
    n = d["n"]
    err = d.get("errors") or 0
    tok = d.get("tokens") or {}
    return {
        "harness": canonical_harness,
        "harness_id": d["harness"],
        "split": d["split"],
        "n": n,
        "accuracy": o["accuracy"],
        "parsed": o["parsed"],
        "feasible": o["feasible"],
        "errors": err,
        "agent_error_rate": err / n if n else 0.0,
        "tool_calls": d.get("tool_calls", 0),
        "duration_s": d.get("duration_s", 0.0),
        "prompt_tokens": tok.get("prompt", 0),
        "completion_tokens": tok.get("completion", 0),
        "tokens": tok.get("total", 0),
        "mean_tokens_per_problem": tok.get("mean_total_per_problem", 0.0),
    }


def read_scores(path: Path) -> dict[str, bool]:
    out: dict[str, bool] = {}
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            out[row["id"]] = bool(row.get("correct"))
    return out


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clean = [{k: r.get(k) for k in fields} for r in rows]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(clean)


def main() -> None:
    long_rows: list[dict] = []
    for h, reps in HARNESS_PATHS.items():
        for rep, base in sorted(reps.items()):
            for split in SPLITS:
                p = base / split / "summary.json"
                if p.exists():
                    row = read_summary(p, h)
                    row["repeat"] = rep
                    long_rows.append(row)

    write_csv(
        ROOT / "summary_long.csv",
        long_rows,
        [
            "harness",
            "harness_id",
            "repeat",
            "split",
            "n",
            "accuracy",
            "parsed",
            "feasible",
            "errors",
            "agent_error_rate",
            "tool_calls",
            "duration_s",
            "prompt_tokens",
            "completion_tokens",
            "tokens",
            "mean_tokens_per_problem",
        ],
    )

    agg_rows: list[dict] = []
    for h in HARNESS_PATHS:
        for split in SPLITS:
            sub = [r for r in long_rows if r["harness"] == h and r["split"] == split]
            if not sub:
                continue
            vals = [r["accuracy"] for r in sub]
            n = sub[0]["n"]
            mean_acc = statistics.mean(vals)
            lo, hi = wilson_ci(round(mean_acc * n), n)
            agg_rows.append(
                {
                    "harness": h,
                    "split": split,
                    "repeats": len(vals),
                    "mean": mean_acc,
                    "std": statistics.pstdev(vals) if len(vals) > 1 else 0.0,
                    "min": min(vals),
                    "max": max(vals),
                    "n": n,
                    "wilson_lo": lo,
                    "wilson_hi": hi,
                    "mean_parsed": statistics.mean(r["parsed"] for r in sub),
                    "mean_feasible": statistics.mean(r["feasible"] for r in sub),
                    "mean_tokens": statistics.mean(r["tokens"] for r in sub),
                    "mean_tokens_per_problem": statistics.mean(
                        r["mean_tokens_per_problem"] for r in sub
                    ),
                    "mean_tool_calls": statistics.mean(r["tool_calls"] for r in sub),
                    "mean_duration_s": statistics.mean(r["duration_s"] for r in sub),
                    "flagged_runs": ";".join(
                        str(r["repeat"]) for r in sub if r["agent_error_rate"] > 0.05
                    ),
                }
            )

    write_csv(
        ROOT / "summary.csv",
        agg_rows,
        [
            "harness",
            "split",
            "repeats",
            "mean",
            "std",
            "min",
            "max",
            "n",
            "wilson_lo",
            "wilson_hi",
            "mean_parsed",
            "mean_feasible",
            "mean_tokens",
            "mean_tokens_per_problem",
            "mean_tool_calls",
            "mean_duration_s",
            "flagged_runs",
        ],
    )

    # Per-task aggregation
    task_rows: list[dict] = []
    for h, reps in HARNESS_PATHS.items():
        for split in SPLITS:
            by_task: dict[str, list[dict]] = {}
            for rep, base in sorted(reps.items()):
                p = base / split / "summary.json"
                if not p.exists():
                    continue
                d = json.loads(p.read_text(encoding="utf-8"))
                for t in d["by_task"]:
                    by_task.setdefault(t["task"], []).append(t)
            for task, items in sorted(by_task.items()):
                accs = [t["accuracy"] for t in items]
                task_rows.append(
                    {
                        "harness": h,
                        "split": split,
                        "task": task,
                        "repeats": len(accs),
                        "n_per_run": items[0]["n"],
                        "accuracy_mean": statistics.mean(accs),
                        "accuracy_std": statistics.pstdev(accs) if len(accs) > 1 else 0.0,
                        "accuracy_min": min(accs),
                        "accuracy_max": max(accs),
                        "parsed_mean": statistics.mean(t["parsed"] for t in items),
                        "feasible_mean": statistics.mean(t["feasible"] for t in items),
                    }
                )

    write_csv(
        ROOT / "summary_by_task.csv",
        task_rows,
        [
            "harness",
            "split",
            "task",
            "repeats",
            "n_per_run",
            "accuracy_mean",
            "accuracy_std",
            "accuracy_min",
            "accuracy_max",
            "parsed_mean",
            "feasible_mean",
        ],
    )

    # Generalization gap
    gap_rows: list[dict] = []
    for h in HARNESS_PATHS:
        s_row = next((a for a in agg_rows if a["harness"] == h and a["split"] == "test_small_fresh"), None)
        m_row = next((a for a in agg_rows if a["harness"] == h and a["split"] == "test_medium"), None)
        l_row = next((a for a in agg_rows if a["harness"] == h and a["split"] == "test_large"), None)
        if s_row and m_row and l_row:
            se_sl = (s_row["std"] ** 2 / s_row["repeats"] + l_row["std"] ** 2 / l_row["repeats"]) ** 0.5
            gap_rows.append(
                {
                    "harness": h,
                    "repeat": "mean",
                    "delta_gen": s_row["mean"] - l_row["mean"],
                    "std": se_sl,
                    "small_mean": s_row["mean"],
                    "medium_mean": m_row["mean"],
                    "large_mean": l_row["mean"],
                    "delta_gen_small_minus_medium": s_row["mean"] - m_row["mean"],
                    "n_small_runs": s_row["repeats"],
                    "n_medium_runs": m_row["repeats"],
                    "n_large_runs": l_row["repeats"],
                }
            )

    write_csv(
        ROOT / "gen_gap.csv",
        gap_rows,
        [
            "harness",
            "repeat",
            "delta_gen",
            "std",
            "small_mean",
            "medium_mean",
            "large_mean",
            "delta_gen_small_minus_medium",
            "n_small_runs",
            "n_medium_runs",
            "n_large_runs",
        ],
    )

    # Paired McNemar tests across identical problem IDs
    mcnemar_rows: list[dict] = []
    pairs = [
        ("hg_optimized", "hg_baseline_b_v2"),
        ("hg_optimized", "hg_baseline_a"),
        ("hg_baseline_b_v2", "hg_baseline_a"),
        ("hg_optimized", "hg_skillopt"),
        ("hg_skillopt", "hg_baseline_b_v2"),
        ("hg_skillopt", "hg_baseline_a"),
    ]
    for hx, hy in pairs:
        reps_x = HARNESS_PATHS[hx]
        reps_y = HARNESS_PATHS[hy]
        common_reps = sorted(set(reps_x) & set(reps_y))
        for split in SPLITS:
            per_rep_scores_x: list[dict[str, bool]] = []
            per_rep_scores_y: list[dict[str, bool]] = []
            for rep in common_reps:
                px = reps_x[rep] / split / "scores.jsonl"
                py = reps_y[rep] / split / "scores.jsonl"
                if not (px.exists() and py.exists()):
                    continue
                sx, sy = read_scores(px), read_scores(py)
                per_rep_scores_x.append(sx)
                per_rep_scores_y.append(sy)
                ids = sorted(set(sx) & set(sy))
                if ids:
                    res = mcnemar([sx[i] for i in ids], [sy[i] for i in ids])
                    res.update(
                        harness_x=hx,
                        harness_y=hy,
                        split=split,
                        repeat=str(rep),
                        n=len(ids),
                        acc_x=sum(sx[i] for i in ids) / len(ids),
                        acc_y=sum(sy[i] for i in ids) / len(ids),
                    )
                    mcnemar_rows.append(res)
            # Majority vote across repeats on identical 140 independent problems
            if len(per_rep_scores_x) >= 3 and len(per_rep_scores_y) >= 3:
                ids = sorted(
                    set.intersection(*(set(s) for s in per_rep_scores_x + per_rep_scores_y))
                )
                if ids:
                    maj_x = [
                        sum(s[i] for s in per_rep_scores_x) > len(per_rep_scores_x) / 2
                        for i in ids
                    ]
                    maj_y = [
                        sum(s[i] for s in per_rep_scores_y) > len(per_rep_scores_y) / 2
                        for i in ids
                    ]
                    res = mcnemar(maj_x, maj_y)
                    res.update(
                        harness_x=hx,
                        harness_y=hy,
                        split=split,
                        repeat="majority",
                        n=len(ids),
                        acc_x=sum(maj_x) / len(ids),
                        acc_y=sum(maj_y) / len(ids),
                    )
                    mcnemar_rows.append(res)

        # Across-all-scales majority vote (n=420 independent problems)
        if len(common_reps) >= 3:
            all_x: dict[str, bool] = {}
            all_y: dict[str, bool] = {}
            for split in SPLITS:
                sx_reps = [read_scores(reps_x[r] / split / "scores.jsonl") for r in common_reps]
                sy_reps = [read_scores(reps_y[r] / split / "scores.jsonl") for r in common_reps]
                common_ids = sorted(set.intersection(*(set(s) for s in sx_reps + sy_reps)))
                for pid in common_ids:
                    all_x[pid] = sum(s[pid] for s in sx_reps) > len(sx_reps) / 2
                    all_y[pid] = sum(s[pid] for s in sy_reps) > len(sy_reps) / 2
            ids = sorted(set(all_x) & set(all_y))
            if ids:
                res = mcnemar([all_x[i] for i in ids], [all_y[i] for i in ids])
                res.update(
                    harness_x=hx,
                    harness_y=hy,
                    split="all_scales",
                    repeat="majority",
                    n=len(ids),
                    acc_x=sum(all_x[i] for i in ids) / len(ids),
                    acc_y=sum(all_y[i] for i in ids) / len(ids),
                )
                mcnemar_rows.append(res)

    write_csv(
        ROOT / "mcnemar.csv",
        mcnemar_rows,
        [
            "harness_x",
            "harness_y",
            "split",
            "repeat",
            "n",
            "acc_x",
            "acc_y",
            "a_only",
            "b_only",
            "p_value",
        ],
    )
    print(f"Wrote aggregated CSVs to {ROOT}")


if __name__ == "__main__":
    main()
