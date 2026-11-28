#!/usr/bin/env python3
"""Cost and helper-usage analysis for T2 runs.

    python results/qwen3-14b/gh3/t2_skills/tools/analyze.py [ROOT ...] [--harness h ...] [--by-task]

For every (harness, split): accuracy (mean ± sd over reps), tokens per problem
(total, prompt, completion), code runs per problem, and helper usage read from
the trajectories:

  use%   share of problems where at least one code run CALLS a preloaded helper
         (a call by name; a name the model re-defined in that code run is not
         counted as a helper call)
  calls  helper calls per problem (static count over all code runs)
  own%   share of problems where the model wrote its own graph traversal
         (a `def` or a loop over a queue/stack containing `adj[`) in any run
  top    most called helpers

Helper names come from the `__all__` of every library imported by the harness
preamble (`from <module> import *`).
"""
from __future__ import annotations

import argparse
import ast
import collections
import importlib.util
import json
import re
import statistics as st
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
DEFAULT_ROOTS = [REPO / "results/qwen3-14b/gh3/t2_skills/runs",
                 REPO / "results/qwen3-14b/gh3/baselines/runs"]
SPLITS = ["train", "gh3_train_big", "gh3_train_medium", "val", "val_medium", "gh3_dev_large"]


def helper_names(preamble: str) -> set[str]:
    names = set()
    m = re.search(r'sys\.path\.insert\(0, "([^"]+)"\)', preamble or "")
    for mod in re.findall(r"from (\w+) import \*", preamble or ""):
        if not m:
            continue
        path = Path(m.group(1)) / f"{mod}.py"
        spec = importlib.util.spec_from_file_location(mod, path)
        lib = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(lib)
        names |= set(getattr(lib, "__all__", []))
    # explicit imports: from <module> import a, b, c (round 2: t2_prim_small)
    for mod, lst in re.findall(r"from (\w+) import ([\w, ]+?)\s*$", preamble or "", re.M):
        if lst.strip() != "*":
            names |= {x.strip() for x in lst.split(",") if x.strip()}
    return names


def code_stats(code: str, helpers: set[str]):
    """(helper calls Counter, wrote_own_traversal)"""
    calls = collections.Counter()
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return calls, False
    defined = {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            if n.func.id in helpers and n.func.id not in defined:
                calls[n.func.id] += 1
    own = bool(defined - helpers) or bool(
        re.search(r"(popleft\(\)|\.pop\(\))", code) and "adj[" in code)
    return calls, own


def analyze_run(run_dir: Path, helpers: set[str]):
    summ = json.loads((run_dir / "summary.json").read_text())
    out = {"acc": summ["overall"]["accuracy"], "n": summ["n"],
           "tok": summ["tokens"]["mean_total_per_problem"],
           "prompt": summ["tokens"]["prompt"] / max(1, summ["n"]),
           "compl": summ["tokens"]["completion"] / max(1, summ["n"]),
           "runs": summ.get("tool_calls", 0) / max(1, summ["n"]),
           "dur": summ.get("mean_agent_duration_s", 0.0)}
    tdir = run_dir / "trajectories"
    used = own = 0
    ncalls = 0
    per = collections.Counter()
    by_task = collections.defaultdict(lambda: [0, 0])
    k = 0
    if tdir.exists():
        for f in tdir.glob("*.json"):
            t = json.loads(f.read_text())
            k += 1
            c = collections.Counter()
            o = False
            for s in t.get("steps", []):
                if s.get("code"):
                    cc, oo = code_stats(s["code"], helpers)
                    c += cc
                    o = o or oo
            used += bool(c)
            own += o
            ncalls += sum(c.values())
            per += c
            by_task[t.get("task", "?")][0] += bool(c)
            by_task[t.get("task", "?")][1] += 1
    out.update({"use": used / k if k else float("nan"), "calls": ncalls / k if k else float("nan"),
                "own": own / k if k else float("nan"), "per": per,
                "use_by_task": {t: a / b for t, (a, b) in by_task.items()}})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("roots", nargs="*")
    ap.add_argument("--harness", nargs="*")
    ap.add_argument("--splits", nargs="*", default=["val", "val_medium", "gh3_dev_large"])
    ap.add_argument("--by-task", action="store_true", help="helper use%% per task")
    a = ap.parse_args(argv)
    roots = [Path(r) for r in a.roots] or DEFAULT_ROOTS
    groups = collections.defaultdict(list)
    for root in roots:
        for f in root.glob("**/summary.json"):
            rel = f.relative_to(root).parts
            if len(rel) < 4 or not rel[-2].startswith("rep"):
                continue
            h, s = rel[-4], rel[-3]
            if a.harness and h not in a.harness:
                continue
            if a.splits and s not in a.splits:
                continue
            groups[(h, s)].append(f.parent)
    print("| harness | split | acc% (reps) | tok/prob | prompt | compl | code runs | sec/prob | use% | calls | own% | top helpers |")
    print("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    helpers_cache = {}
    for (h, s) in sorted(groups, key=lambda x: (x[0], SPLITS.index(x[1]) if x[1] in SPLITS else 99)):
        runs = []
        for d in sorted(groups[(h, s)]):
            cfg = json.loads((d / "summary.json").read_text()).get("harness_config", {})
            pre = cfg.get("tool_preamble", "")
            if pre not in helpers_cache:
                helpers_cache[pre] = helper_names(pre)
            runs.append(analyze_run(d, helpers_cache[pre]))
        accs = [r["acc"] for r in runs]
        sd = f"±{100 * st.stdev(accs):.1f}" if len(accs) > 1 else ""
        mean = lambda k: st.mean(r[k] for r in runs)  # noqa: E731
        per = sum((r["per"] for r in runs), collections.Counter())
        top = ", ".join(f"{k} {v / sum(r['n'] for r in runs):.2f}" for k, v in per.most_common(4))
        print(f"| {h} | {s} | {100 * mean('acc'):.1f}{sd} ({len(runs)}) | {mean('tok'):.0f} | "
              f"{mean('prompt'):.0f} | {mean('compl'):.0f} | {mean('runs'):.2f} | {mean('dur'):.1f} | "
              f"{100 * mean('use'):.0f} | {mean('calls'):.2f} | {100 * mean('own'):.0f} | {top} |")
        if a.by_task:
            tasks = sorted({t for r in runs for t in r["use_by_task"]})
            print("|  |  | use% by task: " + "; ".join(
                f"{t} {100 * st.mean(r['use_by_task'].get(t, 0) for r in runs):.0f}" for t in tasks)
                + " | | | | | | | | | |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
