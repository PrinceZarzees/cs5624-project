"""Build the T2 harness JSONs.

Base: baseline_a_py_nolib (coordinator update 2026-11-24: baseline_c_scale_nolib
is much weaker without NetworkX).  Only `tool_preamble` changes: a commented
list of the helpers (shown to the model in the system prompt as "Helper code
already loaded in the sandbox") plus one line that imports the frozen library
file.  Rules, system prompt and flags are untouched (baseline_a has no rules).

    python results/qwen3-14b/gh3/t2_skills/tools/make_harnesses.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
SKILLS = REPO / "results/qwen3-14b/gh3/t2_skills/skills"
OUT = REPO / "results/qwen3-14b/gh3/t2_skills/harnesses"
BASE = REPO / "results/qwen3-14b/gh3/harnesses/baselines/baseline_a_py_nolib.json"



def loader(*modules: str, names: list[str] | None = None) -> str:
    if names:   # import only the listed helpers (single module)
        assert len(modules) == 1
        imports = f"from {modules[0]} import {', '.join(names)}"
    else:
        imports = "; ".join(f"from {m} import *" for m in modules)
    return (f'import sys; sys.dont_write_bytecode = True; sys.path.insert(0, "{SKILLS}"); '
            f"{imports}")


PRIM_DOC = """\
# Graph helper functions, already imported (tested, fast on 2000-node graphs); use them
# instead of re-writing these algorithms. Pass `adj` first; they never modify it.
# A = adj_sets(adj)                   # {node: set of neighbours}; edge test: v in A[u]
# dist = bfs_dist(adj, s)             # {node: hop distance from s}, reachable nodes only
# dist, parent = bfs_parents(adj, s)  # BFS distances + BFS-tree parents (parent[s] is None)
# path = path_to(parent, t)           # [s, ..., t] from a parent dict; [] if t was not reached
# order, parent, depth = dfs_parents(adj, s)  # iterative DFS: preorder, tree parents, depths
# label = component_labels(adj)       # {node: component id 0, 1, ...}
# comps = components(adj)             # list of components, each a list of nodes
# uf = UnionFind(nodes)               # uf.union(u, v) -> True if merged; uf.find(v);
#                                     # uf.same(u, v); uf.groups(); len(uf) = number of sets
# deg = degrees(adj)                  # {node: degree}
# core = core_numbers(adj)            # {node: k-core number}; max(core.values()) = degeneracy
# order = degeneracy_order(adj)       # smallest-last order: each node has <= degeneracy
#                                     # neighbours later in the order
# sub = induced(adj, keep)            # {v: set(neighbours in keep)} for v in keep
# comp = complement(adj, keep=None)   # {v: set(non-neighbours)}; only for <= 3000 nodes
# b = Budget(20)                      # b.left() seconds remaining, b.expired(); stop long
#                                     # searches before the time limit, keep the best so far
"""

# Round 2 (2026-11-24): same library, doc indexed by need, return shapes spelled out.
# Motivation: with PRIM_DOC the model answered diameter with only the two endpoints
# (110/180 dev diameter problems) instead of the full path.
PRIM_DOC2 = """\
# Graph helper functions, already imported (tested, fast on 2000-node graphs). Pass `adj`
# first; they never modify `adj`. Pick the helper by what you need:
# - neighbour sets, edge test:  A = adj_sets(adj); v in A[u]
# - hop distances from s:       dist = bfs_dist(adj, s)   # {node: hops}, reachable nodes only
#                               far = max(dist, key=dist.get)   # a farthest node from s
# - a shortest path s -> t:     dist, parent = bfs_parents(adj, s)
#                               path = path_to(parent, t) # full node list [s, ..., t], not
#                               # just the endpoints; len(path) - 1 == dist[t]; [] if unreachable
# - DFS tree from s:            order, parent, depth = dfs_parents(adj, s)
#                               path_to(parent, v)        # tree path [s, ..., v]
# - connected components:       comps = components(adj)   # list of node lists
#                               label = component_labels(adj)   # {node: component id 0, 1, ...}
# - merging sets:               uf = UnionFind(nodes); uf.union(u, v) -> False if u and v were
#                               already in one set; uf.find(v); uf.groups(); len(uf) = #sets
# - degrees, dense parts:       deg = degrees(adj); core = core_numbers(adj)  # k-core numbers
#                               order = degeneracy_order(adj)  # each node has <= max(core)
#                               # neighbours later in this order
# - subgraphs:                  sub = induced(adj, keep)  # {v: set(neighbours in keep)}
#                               comp = complement(adj, keep=None)   # <= 3000 nodes
# - time limit for searches:    b = Budget(20); stop when b.expired(), keep the best so far
"""

# Round 2: smaller set (7 helpers), same need-indexed style.
PRIM_SMALL_NAMES = ["adj_sets", "bfs_dist", "bfs_parents", "path_to", "components", "degrees", "Budget"]
PRIM_SMALL_DOC = """\
# Graph helper functions, already imported (tested, fast on 2000-node graphs). Pass `adj`
# first; they never modify `adj`. Pick the helper by what you need:
# - neighbour sets, edge test:  A = adj_sets(adj); v in A[u]
# - hop distances from s:       dist = bfs_dist(adj, s)   # {node: hops}, reachable nodes only
#                               far = max(dist, key=dist.get)   # a farthest node from s
# - a shortest path s -> t:     dist, parent = bfs_parents(adj, s)
#                               path = path_to(parent, t) # full node list [s, ..., t], not
#                               # just the endpoints; len(path) - 1 == dist[t]; [] if unreachable
# - connected components:       comps = components(adj)   # list of node lists
# - degrees:                    deg = degrees(adj)        # {node: degree}
# - time limit for searches:    b = Budget(20); stop when b.expired(), keep the best so far
"""

SOLVER_DOC = """\
# Graph helper functions, already imported (tested, fast on 2000-node graphs); use them
# instead of re-writing these algorithms. Pass `adj` first; they never modify it.
# path = shortest_path(adj, s, t)  # fewest-edge path [s, ..., t]; [] if t is unreachable
# reps = component_reps(adj)       # one node from every connected component
# cyc = find_cycle(adj)            # one simple cycle [a, b, c, ...]; [] if there is none
# dpath = diameter_path(adj)       # exact: shortest path between two farthest-apart nodes
#                                  # (connected graphs; len(dpath) - 1 = diameter)
# clique = max_clique(adj)         # exact maximum clique (branch and bound, 20 s cap)
"""


def build(name: str, doc: str, modules: list[str], notes: str,
          names: list[str] | None = None) -> Path:
    h = json.loads(BASE.read_text())
    for m in modules:
        assert (SKILLS / f"{m}.py").exists(), m
    h["name"] = name
    h["tool_preamble"] = doc + loader(*modules, names=names) + "\n"
    h["notes"] = notes
    out = OUT / f"{name}.json"
    out.write_text(json.dumps(h, indent=2) + "\n")
    return out


MV = os.environ.get("MINED_VERSION", "v1")


def mined_doc(version: str) -> str:
    f = SKILLS / "mined" / f"mined_{version}_doc.txt"
    return f.read_text() if f.exists() else ""


VARIANTS = {
    "t2_prim": (PRIM_DOC, ["t2_prim_v1"],
                "T2 primitives: baseline_a_py_nolib + generic building blocks (t2_prim_v1)."),
    "t2_solvers": (SOLVER_DOC, ["t2_solvers_v1"],
                   "T2 solvers (upper-bound reference): baseline_a_py_nolib + full solvers "
                   "for the 5 seen tasks (t2_solvers_v1)."),
    "t2_mined": (mined_doc(MV), [f"t2_mined_{MV}"],
                 "T2 mined skills: baseline_a_py_nolib + functions mined automatically from "
                 "the model's own correct code on gh3_train_big/gh3_train_medium (t2_mined_" + MV + ")."),
    "t2_prim_mined": (PRIM_DOC + mined_doc(MV).split("\n", 1)[-1], ["t2_prim_v1", f"t2_mined_{MV}"],
                      "T2 combination: primitives (t2_prim_v1) + mined skills (t2_mined_" + MV + ")."),
    "t2_prim_doc2": (PRIM_DOC2, ["t2_prim_v1"],
                     "T2 round 2: t2_prim library, need-indexed doc with return shapes (PRIM_DOC2)."),
    "t2_prim_small": (PRIM_SMALL_DOC, ["t2_prim_v1"],
                      "T2 round 2: 7 of the t2_prim_v1 helpers only, need-indexed doc.",
                      PRIM_SMALL_NAMES),
}

if __name__ == "__main__":
    names = sys.argv[1:] or list(VARIANTS)
    for n in names:
        print(build(n, *VARIANTS[n]))
