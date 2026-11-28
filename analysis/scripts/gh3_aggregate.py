#!/usr/bin/env python3
"""Summarize gh3 run directories (<root>/<harness>/<split>/rep<R>/summary.json).

    python analysis/scripts/gh3_aggregate.py results/qwen3-14b/gh3/t1_engineer/runs            # split table
    python analysis/scripts/gh3_aggregate.py ROOT --by-task                              # + per-task rows
    python analysis/scripts/gh3_aggregate.py ROOT --harness h1 h2 --splits val val_medium
    python analysis/scripts/gh3_aggregate.py ROOT --csv out.csv

Accuracy is the mean over reps (sd over reps when >1). `err` counts problems
with no model result (infrastructure errors); a run with err>0 is incomplete.
Several roots can be given; harness names must then be unique across them.
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

SPLIT_ORDER = ["train", "val", "val_medium", "gh3_dev_large",
               "test_small_fresh", "test_medium", "test_large30", "test_stress30",
               "gh3_unseen_small", "gh3_unseen_medium", "gh3_unseen_large", "gh3_unseen_np_medium",
               "grapharena_easy", "grapharena_hard", "graphqa_test"]


def load(roots, harnesses=None, splits=None):
    rows = defaultdict(list)  # (harness, split) -> [summary]
    for root in roots:
        for f in Path(root).glob("**/summary.json"):
            rel = f.relative_to(root).parts
            if len(rel) < 4 or not rel[-2].startswith("rep"):
                continue
            h, s = rel[-4], rel[-3]
            if harnesses and h not in harnesses:
                continue
            if splits and s not in splits:
                continue
            rows[(h, s)].append(json.loads(f.read_text()))
    return rows


def fmt(vals):
    if not vals:
        return "-"
    m = 100 * st.mean(vals)
    return f"{m:.1f}±{100 * st.stdev(vals):.1f}" if len(vals) > 1 else f"{m:.1f}"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("roots", nargs="+")
    ap.add_argument("--harness", nargs="*")
    ap.add_argument("--splits", nargs="*")
    ap.add_argument("--by-task", action="store_true")
    ap.add_argument("--csv")
    a = ap.parse_args(argv)
    rows = load(a.roots, a.harness, a.splits)
    if not rows:
        print("no runs found", file=sys.stderr)
        return 1
    hs = sorted({h for h, _ in rows})
    ss = sorted({s for _, s in rows}, key=lambda s: (SPLIT_ORDER.index(s) if s in SPLIT_ORDER else 99, s))
    out_csv = []
    print("| harness | " + " | ".join(ss) + " |")
    print("|---|" + "---:|" * len(ss))
    for h in hs:
        cells = []
        for s in ss:
            sums = rows.get((h, s), [])
            accs = [d["overall"]["accuracy"] for d in sums]
            err = sum(d.get("errors", 0) for d in sums)
            n = sums[0]["n"] if sums else 0
            cell = fmt(accs) + (f" (n={n}x{len(sums)}{', err=' + str(err) if err else ''})" if sums else "")
            cells.append(cell)
            if sums:
                out_csv.append({"harness": h, "split": s, "task": "ALL", "n": n, "reps": len(sums),
                                "acc_mean": st.mean(accs), "acc_sd": st.stdev(accs) if len(accs) > 1 else 0.0,
                                "errors": err})
        print(f"| {h} | " + " | ".join(cells) + " |")
    if a.by_task:
        print()
        for s in ss:
            tasks = sorted({t["task"] for h in hs for d in rows.get((h, s), []) for t in d["by_task"]
                            if t["task"] != "ALL"})
            if not tasks:
                continue
            print(f"\n### {s}\n")
            print("| harness | " + " | ".join(tasks) + " |")
            print("|---|" + "---:|" * len(tasks))
            for h in hs:
                sums = rows.get((h, s), [])
                if not sums:
                    continue
                cells = []
                for t in tasks:
                    accs = [x["accuracy"] for d in sums for x in d["by_task"] if x["task"] == t]
                    cells.append(fmt(accs))
                    if accs:
                        out_csv.append({"harness": h, "split": s, "task": t, "n": None, "reps": len(accs),
                                        "acc_mean": st.mean(accs),
                                        "acc_sd": st.stdev(accs) if len(accs) > 1 else 0.0, "errors": None})
                print(f"| {h} | " + " | ".join(cells) + " |")
    if a.csv:
        with open(a.csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(out_csv[0]))
            w.writeheader()
            w.writerows(out_csv)
    return 0


if __name__ == "__main__":
    sys.exit(main())
