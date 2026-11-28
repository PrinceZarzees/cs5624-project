#!/usr/bin/env python3
"""Failure triage for T1.  Usage:
  failures.py RUN_DIR [RUN_DIR ...]            # per-task table + auto-classified failures
  failures.py RUN_DIR --show ID [--full]       # print one trajectory compactly
Auto classes (first match wins):
  no_answer      empty/unparsed final answer
  timeout        a code run timed out and the answer is wrong
  code_error     last code run raised (stderr) and the answer is wrong
  truncated      a reply was cut off at the token limit
  infeasible     answer parsed but not a valid object (scorer note)
  suboptimal     valid object, wrong size/length/count
"""
import json, sys, collections
from pathlib import Path

def load(run):
    run = Path(run)
    scores = [json.loads(l) for l in open(run / "scores.jsonl")]
    return run, scores

def traj(run, pid):
    f = run / "trajectories" / (pid.replace("/", "__") + ".json")
    return json.loads(f.read_text()) if f.exists() else None

def classify(s, t):
    steps = (t or {}).get("steps", [])
    if not s.get("parsed") or not s.get("answer_nodes") and "empty" in (s.get("note") or ""):
        return "no_answer"
    if any(st.get("timed_out") for st in steps):
        return "timeout"
    code_steps = [st for st in steps if st.get("code") is not None]
    if code_steps and code_steps[-1].get("stderr") and "Error" in code_steps[-1]["stderr"]:
        return "code_error"
    if any(st.get("truncated") for st in steps):
        return "truncated"
    if not s.get("feasible"):
        return "infeasible"
    return "suboptimal"

def main(argv):
    if "--show" in argv:
        i = argv.index("--show"); run, pid = Path(argv[0]), argv[i + 1]
        full = "--full" in argv
        t = traj(run, pid)
        sc = [json.loads(l) for l in open(run / "scores.jsonl")]
        print([x for x in sc if x["id"] == pid][0])
        for m in t["messages"][1 if full else 1:]:
            c = m["content"]
            if m["role"] == "user" and not full and len(c) > 1500:
                c = c[:700] + "\n...[cut]...\n" + c[-700:]
            print(f"--- {m['role']} ---\n{c}")
        print("stopped:", t["stopped_reason"], "meta:", t.get("meta"))
        return
    for r in argv:
        run, scores = load(r)
        by = collections.defaultdict(list)
        for s in scores: by[s["task"]].append(s)
        print(f"== {run}")
        cls_all = collections.Counter()
        for task, ss in sorted(by.items()):
            fails = [s for s in ss if not s["correct"]]
            cls = collections.Counter()
            for s in fails:
                c = classify(s, traj(run, s["id"])); cls[c] += 1; cls_all[(task, c)] += 1
            print(f"  {task:22s} {sum(s['correct'] for s in ss)}/{len(ss)}  fails: {dict(cls)}")
        for s in scores:
            if not s["correct"]:
                t = traj(run, s["id"]) or {}
                st = t.get("steps", [])
                print(f"   {s['id']:45s} n={s.get('n_nodes')} {classify(s, t):11s} steps={len(st)} "
                      f"stop={t.get('stopped_reason')} src={(t.get('meta') or {}).get('answer_source','-')} note={s.get('note','')[:70]}")

if __name__ == "__main__":
    main(sys.argv[1:])
