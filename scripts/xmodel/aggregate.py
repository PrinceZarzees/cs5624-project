"""Aggregate cross-model runs: accuracy mean +- sd over repeats per harness x split.

  python scripts/xmodel/aggregate.py results/mistral-small-24b [results/gpt-oss-20b ...]

Reads <root>/{scaling,transfer,optimized}/<harness>/<split>/rep<R>/scores.jsonl.
Prints a markdown table (5-task accuracy = without reachability, so *30 splits compare
with the 14B/32B tables; 6-task in brackets where reachability exists) and writes
<root>/summary.csv with one row per (group, harness, split, rep).
"""
from __future__ import annotations

import csv
import glob
import json
import os
import statistics
import sys
from collections import defaultdict

SPLITS = ["test_small_fresh", "test_medium", "test_large30", "test_stress30"]


def acc(rows: list[dict], drop_reach: bool) -> float | None:
    rs = [r for r in rows if not (drop_reach and r["task"] == "reachability")]
    return 100.0 * sum(bool(r["correct"]) for r in rs) / len(rs) if rs else None


def fmt(vals: list[float]) -> str:
    if not vals:
        return "–"
    m = statistics.mean(vals)
    return f"{m:.1f}" + (f" ± {statistics.stdev(vals):.1f}" if len(vals) > 1 else "") + f" (n={len(vals)})"


def main(roots: list[str]) -> None:
    for root in roots:
        out_rows = []
        table: dict = defaultdict(lambda: defaultdict(lambda: ([], [])))
        for f in sorted(glob.glob(os.path.join(root, "*", "*", "*", "rep*", "scores.jsonl"))):
            rep_dir = os.path.dirname(f)
            split_dir = os.path.dirname(rep_dir)
            h_dir = os.path.dirname(split_dir)
            group = os.path.basename(os.path.dirname(h_dir))
            if group not in ("scaling", "transfer", "optimized"):
                continue
            summ = os.path.join(rep_dir, "summary.json")
            if not os.path.exists(summ):
                continue  # run still in progress
            rows = [json.loads(line) for line in open(f) if line.strip()]
            a5, a6 = acc(rows, True), acc(rows, False)
            key = (group, os.path.basename(h_dir))
            split = os.path.basename(split_dir)
            table[key][split][0].append(a5)
            table[key][split][1].append(a6)
            out_rows.append({"group": group, "harness": key[1], "split": split,
                             "rep": os.path.basename(rep_dir), "n": len(rows),
                             "acc_5task": round(a5, 2) if a5 is not None else "",
                             "acc_all": round(a6, 2) if a6 is not None else "",
                             "errors": json.load(open(summ)).get("errors")})
        print(f"\n## {root}\n")
        print("| group | harness | " + " | ".join(SPLITS) + " |")
        print("|---|---|" + "---|" * len(SPLITS))
        for (group, h), by in sorted(table.items()):
            cells = []
            for s in SPLITS:
                v5, v6 = by[s] if s in by else ([], [])
                c = fmt(v5)
                if v6 and v5 and abs(statistics.mean(v6) - statistics.mean(v5)) > 1e-9:
                    c += f" [6-task {statistics.mean(v6):.1f}]"
                cells.append(c)
            print(f"| {group} | {h} | " + " | ".join(cells) + " |")
        for u in sorted(glob.glob(os.path.join(root, "optimized", "*", "UNCHANGED"))):
            print(f"\nno edit accepted: {os.path.basename(os.path.dirname(u))} (harness = A)")
        if out_rows:
            with open(os.path.join(root, "summary.csv"), "w", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=list(out_rows[0]))
                w.writeheader()
                w.writerows(out_rows)


if __name__ == "__main__":
    main(sys.argv[1:] or ["results/mistral-small-24b", "results/gpt-oss-20b"])
