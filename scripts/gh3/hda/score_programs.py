"""Score frozen HDA programs (one <task>.py per task) on a gh3 split, CPU only,
no LLM.  Each program runs once per problem in the no-NetworkX sandbox
(30 s wall / 2 GiB per problem) and is scored with the gh3 scorer.

    source scripts/qwen14b/env.sh
    python scripts/gh3/hda/score_programs.py results/qwen3-14b/gh3/t5_hda/programs/<name> <split> \
        [--out DIR] [--workers N] [--limit-per-task N] [--tasks t1 t2 ...]

Writes DIR/summary.json (overall, by_task: acc, status counts, solve time) and
DIR/scores.jsonl (one row per problem). Default DIR:
results/qwen3-14b/gh3/t5_hda/scores/<programs dir name>/<split>.
Tasks of the split without a program file count as missing (score 0) in
`overall_all_tasks`; `overall` covers only tasks that have a program.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hda_common as hc  # noqa: E402


def load_programs(pdir: Path) -> dict[str, str]:
    return {p.stem: p.read_text(encoding="utf-8") for p in sorted(pdir.glob("*.py"))
            if p.stem in hc.TASKS}


def score_split(programs: dict[str, str], split: str, limit_per_task=None, workers=None,
                tasks=None) -> tuple[dict, list[dict]]:
    recs = hc.load_records(split)
    split_tasks = sorted({r["task"] for r in recs})
    if tasks:
        recs = [r for r in recs if r["task"] in tasks]
    if limit_per_task:
        cnt: dict[str, int] = {}
        kept = []
        for r in recs:
            if cnt.get(r["task"], 0) < limit_per_task:
                kept.append(r)
                cnt[r["task"]] = cnt.get(r["task"], 0) + 1
        recs = kept
    workers = workers or max(1, len(os.sched_getaffinity(0)) - 1)
    rows: list[dict] = []
    by_task = {}
    for task in sorted({r["task"] for r in recs}):
        tr = [r for r in recs if r["task"] == task]
        if task not in programs:
            by_task[task] = {"n": len(tr), "correct": 0, "acc": 0.0, "missing_program": True}
            continue
        t0 = time.time()
        rr = hc.score_program(programs[task], tr, workers=workers)
        s = hc.summarize_rows(rr)
        s["wall_total_s"] = round(time.time() - t0, 1)
        by_task[task] = s
        rows += rr
    have = [t for t in by_task if not by_task[t].get("missing_program")]
    n = sum(by_task[t]["n"] for t in have)
    c = sum(by_task[t]["correct"] for t in have)
    n_all = sum(v["n"] for v in by_task.values())
    summary = {"split": split, "n": n, "correct": c, "acc": c / n if n else 0.0,
               "overall": {"n": n, "correct": c, "acc": c / n if n else 0.0},
               "overall_all_tasks": {"n": n_all, "correct": c, "acc": c / n_all if n_all else 0.0},
               "tasks_in_split": split_tasks, "by_task": by_task,
               "time_limit_s": hc.TIME_LIMIT_S, "memory_mb": hc.MEMORY_MB}
    return summary, rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("programs_dir")
    ap.add_argument("split")
    ap.add_argument("--out")
    ap.add_argument("--workers", type=int)
    ap.add_argument("--limit-per-task", type=int)
    ap.add_argument("--tasks", nargs="*")
    a = ap.parse_args()
    pdir = Path(a.programs_dir)
    progs = load_programs(pdir)
    if not progs:
        raise SystemExit(f"no <task>.py programs in {pdir}")
    out = Path(a.out) if a.out else hc.REPO / "results/qwen3-14b/gh3/t5_hda/scores" / pdir.name / a.split
    out.mkdir(parents=True, exist_ok=True)
    summary, rows = score_split(progs, a.split, a.limit_per_task, a.workers, a.tasks)
    summary["programs_dir"] = str(pdir)
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    with open(out / "scores.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps({k: v for k, v in r.items() if k != "trace"}) + "\n")
    print(f"{pdir.name} on {a.split}: {summary['correct']}/{summary['n']} = {100 * summary['acc']:.1f}%"
          f"  (all tasks in split: {100 * summary['overall_all_tasks']['acc']:.1f}%)")
    for t, s in summary["by_task"].items():
        if s.get("missing_program"):
            print(f"  {t:<22} no program ({s['n']} problems)")
            continue
        mt = f"{s['mean_t']:.3f}" if s.get("mean_t") is not None else "-"
        xt = f"{s['max_t']:.2f}" if s.get("max_t") is not None else "-"
        print(f"  {t:<22} {s['correct']:>4}/{s['n']:<4} {100 * s['acc']:5.1f}%  solve mean {mt}s max {xt}s  {s['status']}")
    print(f"wrote {out}/summary.json")


if __name__ == "__main__":
    main()
