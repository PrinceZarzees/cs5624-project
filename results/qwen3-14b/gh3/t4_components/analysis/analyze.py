#!/usr/bin/env python3
"""T4 analysis: effect of each component vs the base harness, with cost.

    python results/qwen3-14b/gh3/t4_components/analysis/analyze.py [--base baseline_c_scale_nolib]
        [--roots results/qwen3-14b/gh3/t4_components/runs] [--by-task] [--sc]

Accuracy: mean over reps (sd over reps).  "all" pools the three dev splits
(300 problems: 150 val + 100 val_medium + 50 gh3_dev_large) per rep.
Effect: mean(variant) - mean(base) in points, with the standard error of the
difference sqrt(sd_v^2/n_v + sd_b^2/n_b) over reps.
Cost: mean total tokens per problem (prompt + completion, all turns and
samples) and mean wall time per run (summary.json duration_s, 32 workers).
--sc: offline re-vote of the t4_sc5 runs (k = 1..5, majority / verified / retry).
"""
from __future__ import annotations

import argparse
import json
import math
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

SPLITS = ["val", "val_medium", "gh3_dev_large"]
TASKS = ["connected_components", "cycle_detection", "diameter", "max_clique", "shortest_path"]


def load(roots):
    runs = defaultdict(dict)  # (harness, split) -> {rep: summary}
    for root in roots:
        for f in Path(root).glob("*/*/rep*/summary.json"):
            h, s, r = f.parts[-4], f.parts[-3], f.parts[-2]
            d = json.loads(f.read_text())
            if d.get("errors"):
                d["_incomplete"] = True
            runs[(h, s)][r] = d
    return runs


def msd(xs):
    if not xs:
        return None, None
    return st.mean(xs), (st.stdev(xs) if len(xs) > 1 else 0.0)


def fmt(m, sd, scale=100.0, nd=1):
    if m is None:
        return "-"
    return f"{scale * m:.{nd}f}±{scale * sd:.{nd}f}"


def pooled(runs, h, splits):
    """per-rep accuracy over the union of splits (only reps present in all)."""
    reps = None
    for s in splits:
        r = set(runs.get((h, s), {}))
        reps = r if reps is None else reps & r
    out = []
    for r in sorted(reps or []):
        c = n = 0
        for s in splits:
            d = runs[(h, s)][r]
            c += d["overall"]["accuracy"] * d["n"]
            n += d["n"]
        out.append(c / n)
    return out


def task_acc(runs, h, splits, task):
    vals = []
    reps = None
    for s in splits:
        r = set(runs.get((h, s), {}))
        reps = r if reps is None else reps & r
    for r in sorted(reps or []):
        c = n = 0
        for s in splits:
            bt = runs[(h, s)][r]["by_task"]
            row = bt.get(task) if isinstance(bt, dict) else next(
                (x for x in bt if x.get("task") == task), None)
            if row:
                c += row["accuracy"] * row["n"]
                n += row["n"]
        if n:
            vals.append(c / n)
    return vals


def effect(v, b):
    mv, sv = msd(v)
    mb, sb = msd(b)
    if mv is None or mb is None:
        return "-"
    se = math.sqrt(sv ** 2 / len(v) + sb ** 2 / len(b))
    return f"{100 * (mv - mb):+.1f}±{100 * se:.1f}"


def cost(runs, h, splits):
    toks, secs = [], []
    for s in splits:
        for d in runs.get((h, s), {}).values():
            toks.append((d["tokens"]["mean_total_per_problem"], d["n"]))
            secs.append(d["duration_s"])
    if not toks:
        return None, None
    tpp = sum(t * n for t, n in toks) / sum(n for _, n in toks)
    reps = max(1, len(secs) // max(1, len(splits)))
    return tpp, sum(secs) / reps   # seconds per full dev pass


def main_table(runs, base, harnesses):
    print("| harness | val | val_medium | gh3_dev_large | all (300) | effect vs base | tok/problem | min per dev pass |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    b_all = pooled(runs, base, SPLITS)
    for h in harnesses:
        cells = []
        for s in SPLITS:
            accs = [d["overall"]["accuracy"] for d in runs.get((h, s), {}).values()]
            m, sd = msd(accs)
            inc = any(d.get("_incomplete") for d in runs.get((h, s), {}).values())
            cells.append(fmt(m, sd) + (f" ({len(accs)})" if accs else "") + ("*" if inc else ""))
        a = pooled(runs, h, SPLITS)
        m, sd = msd(a)
        tpp, secs = cost(runs, h, SPLITS)
        print(f"| {h} | " + " | ".join(cells) + f" | {fmt(m, sd)} | "
              f"{effect(a, b_all) if h != base else '0'} | "
              f"{tpp:.0f} | {secs / 60:.1f} |" if tpp else f"| {h} | " + " | ".join(cells) + " | - | - | - | - |")


def task_table(runs, base, harnesses, splits=SPLITS, title="all dev splits"):
    print(f"\nPer-task accuracy ({title}); effect vs base in brackets")
    print("| harness | " + " | ".join(TASKS) + " |")
    print("|---|" + "---:|" * len(TASKS))
    for h in harnesses:
        cells = []
        for t in TASKS:
            v = task_acc(runs, h, splits, t)
            b = task_acc(runs, base, splits, t)
            m, sd = msd(v)
            if m is None:
                cells.append("-")
                continue
            cells.append(f"{100 * m:.0f}" + ("" if h == base else f" ({effect(v, b)})"))
        print(f"| {h} | " + " | ".join(cells) + " |")


# --------------------------------------------------------------------------
# offline self-consistency
# --------------------------------------------------------------------------

def sc_offline(root, harness="t4_sc5"):
    sys.path.insert(0, "src")
    from graphharness.agent import _max_tier, select_answer, verify_candidate
    from graphharness.data_loader import load_split
    from graphharness.evaluate_answer import score_response

    data_dir = {"val": "data", "val_medium": "data", "gh3_dev_large": "data/gh3"}
    res = defaultdict(lambda: defaultdict(list))  # mode -> split -> [(acc, tok)]
    for s in SPLITS:
        recs = {r["id"]: r for r in load_split(s, data_dir[s])}
        for rep_dir in sorted((Path(root) / harness / s).glob("rep*")):
            pred = rep_dir / "predictions.jsonl"
            if not pred.exists():
                continue
            rows = [json.loads(l) for l in pred.open()]
            modes = defaultdict(lambda: [0, 0, 0])  # correct, tokens, n
            for row in rows:
                rec = recs[row["id"]]
                samples = (row.get("meta") or {}).get("samples")
                if not samples:
                    continue
                resp = [x["response"] for x in samples]
                tok = [x["prompt_tokens"] + x["completion_tokens"] for x in samples]
                for k in range(1, len(resp) + 1):
                    for vote in ("majority", "verified"):
                        i, _ = select_answer(rec, resp[:k], vote)
                        m = modes[f"{vote}_k{k}"]
                        m[0] += bool(score_response(rec, resp[i] or None)["correct"])
                        m[1] += sum(tok[:k])
                        m[2] += 1
                target = _max_tier(rec)
                for k in (2, 3, 5):
                    used = k
                    for j in range(k):
                        if verify_candidate(rec, resp[j])[0] >= target:
                            used = j + 1
                            break
                    i, _ = select_answer(rec, resp[:used], "verified")
                    m = modes[f"retry_k{k}"]
                    m[0] += bool(score_response(rec, resp[i] or None)["correct"])
                    m[1] += sum(tok[:used])
                    m[2] += 1
                # oracle: any sample correct (upper bound of any selector)
                for k in (3, 5):
                    m = modes[f"oracle_k{k}"]
                    m[0] += any(score_response(rec, r or None)["correct"] for r in resp[:k])
                    m[1] += sum(tok[:k])
                    m[2] += 1
            for mode, (c, t, n) in modes.items():
                res[mode][s].append((c / n, t / n, n))
    if not res:
        print("no sc runs found")
        return
    print(f"\nOffline self-consistency from {harness} (attempt 1 greedy, 2-5 at T=0.7)")
    print("| mode | val | val_medium | gh3_dev_large | all | tok/problem |")
    print("|---|---:|---:|---:|---:|---:|")
    order = sorted(res, key=lambda m: (m.split("_k")[0], int(m.split("_k")[1])))
    for mode in order:
        cells, allc, alln, allt = [], [], [], 0
        per_rep_all = defaultdict(lambda: [0, 0])
        for s in SPLITS:
            v = res[mode].get(s, [])
            m, sd = msd([a for a, _, _ in v])
            cells.append(fmt(m, sd))
            for i, (a, t, n) in enumerate(v):
                per_rep_all[i][0] += a * n
                per_rep_all[i][1] += n
                allt += t * n
                alln.append(n)
        pr = [c / n for c, n in per_rep_all.values() if n]
        m, sd = msd(pr)
        print(f"| {mode} | " + " | ".join(cells) + f" | {fmt(m, sd)} | {allt / max(1, sum(alln)):.0f} |")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--roots", nargs="*", default=["results/qwen3-14b/gh3/t4_components/runs"])
    ap.add_argument("--base", default="baseline_c_scale_nolib")
    ap.add_argument("--harness", nargs="*")
    ap.add_argument("--by-task", action="store_true")
    ap.add_argument("--by-split-task", action="store_true")
    ap.add_argument("--sc", action="store_true")
    a = ap.parse_args(argv)
    runs = load(a.roots)
    hs = a.harness or sorted({h for h, _ in runs}, key=lambda h: (h != a.base, h))
    main_table(runs, a.base, hs)
    if a.by_task:
        task_table(runs, a.base, hs)
    if a.by_split_task:
        for s in SPLITS:
            task_table(runs, a.base, hs, [s], s)
    if a.sc:
        sc_offline(a.roots[0])


if __name__ == "__main__":
    main()
