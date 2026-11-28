"""Turn a frozen HDA programs dir into a code-tier harness (same style and the
same documented helper API as results/qwen3-14b/gh3/t2_skills/harnesses/t2_solvers.json,
so the only difference is who wrote the solver code: the model vs a human).

    python scripts/gh3/hda/make_skills.py results/qwen3-14b/gh3/t5_hda/programs/<name> <harness name> [--all]

Writes results/qwen3-14b/gh3/t5_hda/skills/<harness name>_lib.py (the program sources
embedded verbatim + thin wrappers) and results/qwen3-14b/gh3/t5_hda/harnesses/<harness name>.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
T2 = REPO / "results/qwen3-14b/gh3/t2_skills/harnesses/t2_solvers.json"
SEEN = ["shortest_path", "connected_components", "cycle_detection", "diameter", "max_clique"]

LIB_TAIL = '''

_SOLVERS = {}


def _solver(task):
    f = _SOLVERS.get(task)
    if f is None:
        ns = {"__name__": "hda_" + task}
        exec(compile(_SRC[task], "hda_" + task + ".py", "exec"), ns)
        f = _SOLVERS[task] = ns["solve"]
    return f


def _call(task, adj, params):
    a = {v: list(nb) for v, nb in adj.items()}
    nodes = list(a)
    idx = {v: i for i, v in enumerate(nodes)}
    edges = [(u, v) for u in nodes for v in a[u] if idx[u] < idx[v]]
    return _solver(task)(a, nodes, edges, dict(params))


def _as_list(r):
    return [] if r is None else list(r)


def shortest_path(adj, source, target):
    """A shortest (fewest edges) path [source, ..., target]; [] if none exists."""
    return _as_list(_call("shortest_path", adj, {"source": source, "target": target}))


def component_reps(adj):
    """One node from every connected component (isolated nodes included)."""
    return _as_list(_call("connected_components", adj, {}))


def find_cycle(adj):
    """One simple cycle as [a, b, c, ...] (closing edge implied); [] if the graph is a forest."""
    return _as_list(_call("cycle_detection", adj, {}))


def diameter_path(adj):
    """Shortest path between two farthest-apart nodes of a connected graph."""
    return _as_list(_call("diameter", adj, {}))


def max_clique(adj, time_limit=20.0):
    """A maximum clique (model-written search)."""
    return _as_list(_call("max_clique", adj, {}))


__all__ = ["shortest_path", "component_reps", "find_cycle", "diameter_path", "max_clique"]
'''


def _rel(p):
    try:
        return p.resolve().relative_to(REPO)
    except ValueError:
        return p


def main():
    pdir, name = Path(sys.argv[1]), sys.argv[2]
    srcs = {t: (pdir / f"{t}.py").read_text() for t in SEEN if (pdir / f"{t}.py").exists()}
    missing = [t for t in SEEN if t not in srcs]
    if missing:
        raise SystemExit(f"missing programs: {missing}")
    lib = REPO / "results/qwen3-14b/gh3/t5_hda/skills" / f"{name}_lib.py"
    lib.parent.mkdir(parents=True, exist_ok=True)
    head = (f'"""Model-written solvers (HDA, frozen from {_rel(pdir)}).\n'
            'Program sources are embedded verbatim; only the wrappers below are hand-written.\n"""\n')
    lib.write_text(head + "_SRC = " + json.dumps(srcs, indent=1) + "\n" + LIB_TAIL, encoding="utf-8")
    h = json.loads(T2.read_text())
    pre = h["tool_preamble"]
    old_import = pre.splitlines()[-1]
    assert "t2_solvers_v1" in old_import
    new_import = (f'import sys; sys.dont_write_bytecode = True; sys.path.insert(0, "{lib.parent}"); '
                  f"from {lib.stem} import *")
    h["tool_preamble"] = pre.replace(old_import, new_import)
    h["name"] = name
    h["notes"] = (f"T5 HDA skills: identical to t2_solvers (baseline_a_py_nolib + same helper doc) but the "
                  f"5 solvers are model-written programs frozen from {_rel(pdir)}.")
    out = REPO / "results/qwen3-14b/gh3/t5_hda/harnesses" / f"{name}.json"
    out.write_text(json.dumps(h, indent=2) + "\n")
    print("wrote", lib, "and", out)




# ---------------------------------------------------------------------------
# "all tasks" variant: one dispatcher over every frozen program in the dir
# (seen + statement-only unseen programs). The doc lines are generated from the
# task statements (first sentence), nothing is written by hand per task.
# ---------------------------------------------------------------------------

ALL_TAIL = '''

_SOLVERS = {}


def _solver(task):
    f = _SOLVERS.get(task)
    if f is None:
        ns = {"__name__": "hda_" + task}
        exec(compile(_SRC[task], "hda_" + task + ".py", "exec"), ns)
        f = _SOLVERS[task] = ns["solve"]
    return f


def hda_solve(task, adj, params=None):
    """Run the frozen solver for `task` on the graph; returns its answer."""
    if task not in _SRC:
        raise KeyError("unknown task %r; known: %s" % (task, ", ".join(sorted(_SRC))))
    a = {v: list(nb) for v, nb in adj.items()}
    nodes = list(a)
    idx = {v: i for i, v in enumerate(nodes)}
    edges = [(u, v) for u in nodes for v in a[u] if idx[u] < idx[v]]
    return _solver(task)(a, nodes, edges, dict(params or {}))


__all__ = ["hda_solve"]
'''


def main_all(pdir: Path, name: str):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import re
    from hda_common import statement
    srcs = {p.stem: p.read_text() for p in sorted(pdir.glob("*.py"))}
    lib = REPO / "results/qwen3-14b/gh3/t5_hda/skills" / f"{name}_lib.py"
    head = (f'"""Model-written solvers for all tasks (HDA, frozen from {_rel(pdir)}).\n'
            'Program sources are embedded verbatim; only hda_solve is hand-written.\n"""\n')
    lib.write_text(head + "_SRC = " + json.dumps(srcs, indent=1) + "\n" + ALL_TAIL, encoding="utf-8")
    lines = ["# Solver functions written for each problem type, already imported (fast on 2000-node",
             "# graphs); use them instead of re-writing these algorithms. They never modify `adj`.",
             "# ans = hda_solve(task, adj, params)   # returns the answer (node list, int or bool)",
             "# task is one of:"]
    for t in srcs:
        sents = re.split(r"(?<=[.?])\s", statement(t))
        first = sents[0] if len(sents[0]) >= 30 else sents[0] + " " + sents[1]
        first = first.replace("params['", "").replace("']", "")
        if len(first) > 95:
            first = first[:92] + "..."
        keys = re.findall(r"params\['(\w+)'\] \(a node id\)", statement(t))
        lines.append(f"#   {t!r:<24} {first}" + (f" [params: {', '.join(keys)}]" if keys else ""))
    lines.append(f'import sys; sys.dont_write_bytecode = True; sys.path.insert(0, "{lib.parent}"); '
                 f"from {lib.stem} import *")
    h = json.loads(T2.read_text())
    h["tool_preamble"] = "\n".join(lines) + "\n"
    h["name"] = name
    h["notes"] = (f"T5 HDA all-task skills: baseline_a_py_nolib + one dispatcher hda_solve over the "
                  f"{len(srcs)} model-written programs frozen from {_rel(pdir)} (doc generated from statements).")
    out = REPO / "results/qwen3-14b/gh3/t5_hda/harnesses" / f"{name}.json"
    out.write_text(json.dumps(h, indent=2) + "\n")
    print("wrote", lib, "and", out)


if __name__ == "__main__":
    if len(sys.argv) > 3 and sys.argv[3] == "--all":
        main_all(Path(sys.argv[1]), sys.argv[2])
    else:
        main()
