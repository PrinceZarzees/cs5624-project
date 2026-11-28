#!/usr/bin/env python3
"""Build the T1 harness JSON files (knowledge-only: tool_preamble is always empty).

    python results/qwen3-14b/gh3/t1_engineer/tools/make_harnesses.py

Each harness is written to results/qwen3-14b/gh3/t1_engineer/harnesses/<name>.json.
Names: s* = "specific" (knowledge about the 5 seen tasks), g* = "general"
(task-agnostic workflow + algorithm-family playbook).
"""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "harnesses"

FLAGS = {
    "graph_view": "summary",
    "max_steps": 12,
    "tool_timeout_s": 60.0,
    "memory_mb": 4096,
    "max_output_bytes": 16000,
    "temperature": 0.0,
    "allow_tools": True,
    "block_networkx": True,
    "context_guard": True,
    "answer_file": True,
    "size_aware": True,
    "never_empty": True,
    "verify_helpers": True,
}

SYSTEM_SPECIFIC = (
    "You are an expert graph algorithms engineer. You solve graph problems by writing "
    "and running correct, efficient Python, never by guessing. Graphs have 4 to 2000 "
    "nodes; every problem below has an exact algorithm that runs in seconds in plain "
    "Python, so always compute the exact answer.\n\n"
    "Workflow:\n"
    "1. Identify the task and the size (n, m) given in the task text.\n"
    "2. In ONE code block: build `N = {v: set(adj[v]) for v in adj}`, compute the answer "
    "with the method in the rules, call the matching check_* helper, call "
    "`save_answer(ans)`, and print only `len(ans)`, the check result and a short preview.\n"
    "3. If the check says ok, reply exactly <answer>file</answer>. If it says INVALID or "
    "the code failed, fix the algorithm and run again.\n"
    "Your replies are cut off after about 700 tokens: reply with a single compact code "
    "block (no comments, no explanation)."
)

RULES_SPECIFIC = [
    # data/encoding
    "Use `adj` (or `N`) for neighbours and iterate nodes with `for v in adj`; `edge_list` "
    "misses isolated nodes. Node ids are arbitrary labels: never sort, filter or index "
    "nodes by their numeric value. Use `collections.deque` for queues (never list.pop(0)) "
    "and sets/dicts for membership; write DFS iteratively (recursion depth limit).",
    # shortest path
    "Shortest path: BFS from `params['source']` with a parent dict, stop when "
    "`params['target']` is reached, walk parents back from the target and reverse. The "
    "answer starts with the source and ends with the target; if the target is never "
    "reached answer [].",
    # components
    "Connected components: `seen=set(); reps=[]`; for every `s in adj` not in seen, "
    "append s to reps and BFS from s adding everything reached to seen. Isolated nodes "
    "are components too. Answer reps (one node per component).",
    # cycle
    "Cycle detection: union-find over edge_list while building a forest `T` of accepted "
    "edges. The first edge (u, v) with find(u) == find(v) closes a cycle: BFS from u to v "
    "inside T, and the cycle is that u..v path (the edge v-u closes it). If no edge "
    "closes a cycle, the graph is a forest: answer []. Equivalent test: a cycle exists "
    "iff m > n - (number of components).",
    # diameter
    "Diameter (graph is connected): eccentricity = largest BFS distance from a node; "
    "diameter = largest eccentricity. BFS from every node costs n*(n+m) steps, a few "
    "seconds for n <= 2000 with deque and dicts, so do it and keep the best (dist, s, t). "
    "If m == n - 1 (a tree) two BFS sweeps are exact: farthest node a from any node, then "
    "farthest b from a. Then BFS with parents from s, rebuild the s..t path, check it "
    "with check_diameter_path, save it. Never return an approximate pair.",
    # clique
    "Maximum clique: always exact; Bron-Kerbosch with pivoting is fast on these sparse "
    "graphs (2000 nodes in under a second). Use: `best=[]` and `def bk(R,P,X):` "
    "`global best`; `if not P: if len(R)>len(best): best=R` then return; "
    "`if len(R)+len(P)<=len(best): return`; `u=max(P|X,key=lambda w:len(P&N[w]))`; "
    "`for v in list(P-N[u]): bk(R+[v],P&N[v],X&N[v]); P.discard(v); X.add(v)`. "
    "Call `bk([],set(N),set())` and answer best (a graph with an edge has a clique of "
    "size >= 2; with no edges answer one node). Never answer a greedy clique.",
    # output
    "Always save the answer with save_answer(ans) and reply <answer>file</answer>; never "
    "type a long node list. Print only sizes, check results and at most 10 nodes.",
    "If a run times out, the algorithm is too slow or loops forever: fix it (deque, sets, "
    "visited marks), do not rerun it unchanged. Once a check prints ok, stop and answer.",
]

SYSTEM_GENERAL = (
    "You are an expert graph algorithms engineer. You solve graph problems by writing "
    "and running correct, efficient Python, never by guessing. Graphs have from 4 to a "
    "few thousand nodes and are usually sparse.\n\n"
    "Solve every problem with this workflow:\n"
    "1. Understand: what must the answer be (a path, a cycle, a set of nodes, one node "
    "per group, a number, yes/no)? What makes it valid? Must it be optimal (shortest, "
    "largest, smallest, all of them) or is any valid one enough? What is the answer "
    "when no solution exists?\n"
    "2. Plan: note n and m from the task text, pick the algorithm family from the rules "
    "and check its cost: O(n+m) or O(n*(n+m)) work is fine for a few thousand nodes; "
    "exponential search is fine only with the pruning in the rules.\n"
    "3. Compute: in ONE code block build `N = {v: set(adj[v]) for v in adj}`, compute "
    "the exact answer, verify it independently in the same run (validity, and "
    "optimality where cheap: e.g. a bound), call `save_answer(ans)` and print only the "
    "size/value, the check result and a short preview.\n"
    "4. Answer: if the check passed, reply exactly <answer>file</answer>. If it failed "
    "or the code errored or timed out, find the bug or use a faster algorithm and run "
    "again.\n"
    "Your replies are cut off after about 700 tokens: reply with a single compact code "
    "block (no comments, no explanation)."
)

RULES_GENERAL = [
    "Data: iterate nodes with `for v in adj` (`edge_list` misses isolated nodes). Node "
    "ids are arbitrary labels: never sort, filter or index nodes by numeric value, and "
    "never assume ids are 0..n-1. Use `collections.deque` for queues (never "
    "list.pop(0)), sets/dicts for membership, and iterative DFS (recursion depth limit).",
    "Paths and distances (unweighted): BFS from the source with a parent dict gives "
    "shortest paths to every node; rebuild a path by walking parents back from the "
    "target and reversing. A node not reached by BFS is in another component (no path). "
    "Eccentricity of v = largest BFS distance from v; the largest eccentricity over all "
    "nodes is the diameter, the smallest is the radius. BFS from every node costs "
    "n*(n+m), a few seconds for n <= 2000; in a tree two sweeps (farthest a from any "
    "node, then farthest b from a) give the longest shortest path exactly.",
    "Connectivity: loop over every node; each BFS/DFS started from an unvisited node "
    "discovers exactly one connected component (isolated nodes are components of size "
    "1). Union-find with path compression answers 'same component?' for many pairs.",
    "Cycles (undirected): add edges one by one to a union-find; the first edge (u, v) "
    "whose ends are already connected closes a cycle, which is the u..v path in the "
    "forest of earlier edges (find it by BFS in that forest). If no edge closes a "
    "cycle the graph is a forest; a cycle exists iff m > n - (number of components). "
    "Repeatedly deleting nodes of degree <= 1 leaves exactly the nodes that lie on or "
    "between cycles.",
    "Counting: count each object once by fixing an order (e.g. only count u < v < w by "
    "position in `nodes`, or divide by the number of times each object is seen). Count "
    "from the adjacency sets (len(N[v]), N[u] & N[v]) instead of enumerating paths.",
    "Exact search for hard subset problems (largest/smallest set of nodes with a "
    "pairwise or covering property, or an ordering that visits nodes): use branch and "
    "bound, not a greedy guess. Keep the best solution found so far; at each node of "
    "the search compute an optimistic bound (e.g. current size + candidates left) and "
    "prune when it cannot beat the best; branch on the most constrained node first. "
    "Shrink first: split into connected components and solve each; a set in which "
    "every pair is adjacent and has size k lies inside the (k-1)-core (repeatedly drop "
    "nodes of degree < k-1), and degeneracy + 1 bounds its size. Bron-Kerbosch with "
    "pivoting on Python sets lists maximal pairwise-adjacent sets fast on sparse "
    "graphs. Swapping 'adjacent' and 'non-adjacent' (the complement graph) or taking "
    "the complement of a node set turns one such problem into another.",
    "Verify independently: rebuild the answer's defining property from `adj` (every "
    "consecutive pair is an edge, no repeats, end points right, pairwise conditions, "
    "every group represented exactly once, counts recomputed a second way). If a "
    "check_* helper fits the task, print it too.",
    "Answer format: node-list answers list node ids (not edge pairs); a negative "
    "answer for a node-list task is []; numbers and yes/no go inside <answer> tags as "
    "the task shows. Save every answer with save_answer(ans) and reply "
    "<answer>file</answer>; never type long lists. Print only sizes, check results and "
    "at most 10 nodes.",
    "If a run times out, the algorithm is too slow or never terminates: fix it, do not "
    "rerun it unchanged. Once a verified result is printed, stop and answer.",
]


def write(name, system, rules, notes, **over):
    h = {"version": 1, "name": name, "system_prompt": system, "rules": rules,
         **FLAGS, "tool_backend": "python", "tool_preamble": "", "c_library": False,
         "notes": notes}
    h.update(over)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(h, indent=2) + "\n")
    return h


VARIANTS = {}


def variant(fn):
    VARIANTS[fn.__name__] = fn
    return fn


@variant
def t1_s1():
    return write("t1_s1", SYSTEM_SPECIFIC, RULES_SPECIFIC,
                 "T1 specific v1: workflow + exact per-task recipes for the 5 seen tasks.")


@variant
def t1_g1():
    return write("t1_g1", SYSTEM_GENERAL, RULES_GENERAL,
                 "T1 general v1: task-agnostic workflow + algorithm-family playbook.")


LEAN = {"size_aware": False, "never_empty": False}


@variant
def t1_s1a():
    return write("t1_s1a", SYSTEM_SPECIFIC, RULES_SPECIFIC,
                 "t1_s1 without size_aware and never_empty (answer_file + verify kept).", **LEAN)


@variant
def t1_g1a():
    return write("t1_g1a", SYSTEM_GENERAL, RULES_GENERAL,
                 "t1_g1 without size_aware and never_empty (answer_file + verify kept).", **LEAN)


def no_helpers(text):
    """Remove references to the check_* helpers (absent when verify_helpers is off)."""
    for a, b in [("call the matching check_* helper", "check the answer's validity in code"),
                 ("check it with check_diameter_path, save it", "check it is a shortest path, save it"),
                 (" If a check_* helper fits the task, print it too.", ""),
                 ("If the check says ok", "If the check passes"),
                 (" Check it with check_cycle.", " Check it in code before saving."),
                 ("call the matching check_* helper, assert", "assert")]:
        text = text.replace(a, b)
    return text


MIN = {"size_aware": False, "never_empty": False, "verify_helpers": False, "context_guard": False}


@variant
def t1_s1b():
    return write("t1_s1b", no_helpers(SYSTEM_SPECIFIC), [no_helpers(r) for r in RULES_SPECIFIC],
                 "t1_s1 with only answer_file among the scale flags.", **MIN)


@variant
def t1_g1b():
    return write("t1_g1b", no_helpers(SYSTEM_GENERAL), [no_helpers(r) for r in RULES_GENERAL],
                 "t1_g1 with only answer_file among the scale flags.", **MIN)


# ---------------------------------------------------------------------------
# Round 2 (from training-pool failures of round 1; see STATUS.md):
#  * diameter: the model applied the two-sweep shortcut to non-trees, or lost
#    the start node of the best pair -> drop the shortcut, keep (dist, s, t)
#    together, assert len(path)-1 == dist.
#  * cycles: the model ran the u..v BFS in `adj` instead of the forest T and
#    saved [u, v] or [u] -> replace union-find + forest with "peel leaves, then
#    walk", which has no second graph to confuse.
#  * one more generic self-check line in the workflow.

DIAM_S2 = (
    "Diameter (graph is connected): BFS from EVERY node (n*(n+m) steps: a few seconds "
    "for n <= 2000 with deque and dicts). Keep the best triple together: "
    "`best=(-1,None,None)`; for each s: `d=bfs(s)`; `t=max(d,key=d.get)`; "
    "`if d[t]>best[0]: best=(d[t],s,t)`. Then BFS with parents from best[1], rebuild the "
    "path to best[2], `assert len(path)-1==best[0]`, check it with check_diameter_path, "
    "save it. Never use a two-sweep shortcut or a sample of start nodes: they can miss "
    "the true diameter.")

CYCLE_S2 = (
    "Cycle detection: peel leaves, then walk. `deg={v:len(N[v]) for v in N}`; put every v "
    "with deg<=1 in a deque; pop v (skip it if already removed), mark it removed, and for "
    "each neighbour w not removed do `deg[w]-=1` and queue w when deg[w]==1. If every node "
    "is removed the graph is a forest: answer []. Otherwise each remaining node has >= 2 "
    "remaining neighbours: start at any remaining node, keep `prev`, always step to a "
    "remaining neighbour != prev, and store each node's position in the walk; the first "
    "time the next node is already in the walk, the cycle is walk[pos[next]:] (>= 3 "
    "distinct nodes, last adjacent to first). Check it with check_cycle.")

SYSTEM_SPECIFIC2 = SYSTEM_SPECIFIC.replace(
    "call the matching check_* helper,",
    "call the matching check_* helper, assert the answer agrees with what you computed "
    "(e.g. path length = distance found),")

RULES_SPECIFIC2 = [CYCLE_S2 if r.startswith("Cycle detection:") else
                   DIAM_S2 if r.startswith("Diameter") else r for r in RULES_SPECIFIC]

PATHS_G2 = (
    "Paths and distances (unweighted): BFS from the source with a parent dict gives "
    "shortest paths to every node; rebuild a path by walking parents back from the "
    "target and reversing. A node not reached by BFS is in another component (no path). "
    "Eccentricity of v = largest BFS distance from v. For the largest (or smallest) "
    "distance over all pairs, BFS from EVERY node (n*(n+m) steps, a few seconds for "
    "n <= 2000) and keep the triple (distance, source, target) together; then rebuild "
    "the path for that exact pair and assert its length equals the distance. Never "
    "shortcut with two sweeps or a sample of sources.")

CYCLES_G2 = (
    "Cycles (undirected): peel leaves: repeatedly delete nodes with <= 1 remaining "
    "neighbour (a deque of degree counts). If nothing remains the graph is a forest "
    "(no cycle). Otherwise every remaining node has >= 2 remaining neighbours, so a "
    "walk inside the remaining nodes that never steps straight back to the previous "
    "node must revisit a node; the part of the walk from the first visit of that node "
    "to the end is a cycle (>= 3 distinct nodes, consecutive nodes adjacent, last "
    "adjacent to first). The remaining nodes are exactly those on or between cycles.")

VERIFY_G2 = (
    "Verify independently: rebuild the answer's defining property from `adj` (every "
    "consecutive pair is an edge, no repeats, end points right, pairwise conditions, "
    "every group represented exactly once, counts recomputed a second way), and assert "
    "the answer agrees with the value you computed (e.g. len(path)-1 == distance found, "
    "len(answer) == size found). If a check_* helper fits the task, print it too.")

RULES_GENERAL2 = [PATHS_G2 if r.startswith("Paths and distances") else
                  CYCLES_G2 if r.startswith("Cycles (undirected)") else
                  VERIFY_G2 if r.startswith("Verify independently") else r
                  for r in RULES_GENERAL]


@variant
def t1_s2():
    return write("t1_s2", SYSTEM_SPECIFIC2, RULES_SPECIFIC2,
                 "T1 specific v2 (s1a flags): diameter all-node BFS with (d,s,t) triple and "
                 "assert, no two-sweep; cycle by leaf peeling + walk; self-check line.", **LEAN)


@variant
def t1_g2():
    return write("t1_g2", no_helpers(SYSTEM_GENERAL), [no_helpers(r) for r in RULES_GENERAL2],
                 "T1 general v2 (g1b flags): no two-sweep, (d,s,t) triple + assert, cycles by "
                 "leaf peeling + walk, assert answer agrees with computed value.", **MIN)


@variant
def t1_h2():
    rec = [no_helpers(r) for r in RULES_SPECIFIC2[1:6]]
    rules = [no_helpers(r) for r in RULES_GENERAL2]
    rules = rules[:1] + ["Recipes for common tasks follow; for any other task use the "
                         "algorithm-family rules after them."] + rec + rules[1:]
    return write("t1_h2", no_helpers(SYSTEM_GENERAL), rules,
                 "T1 hybrid v2 (g1b flags): t1_g2 general workflow + playbook plus the 5 "
                 "seen-task recipes of t1_s2.", **MIN)


# ---------------------------------------------------------------------------
# Round 3 (from the s2/h2 collapse; see REPORT.md "Negative finding"):
#  * s2's self-check line made the model write `assert check_path(...) == 'ok'`;
#    the helpers return "ok: ..." so the assert always fails -> dropped.
#  * s2's diameter recipe led to a parent BFS with `parent={}` used as the
#    visited set and no root entry -> the walk back never ends (MemoryError /
#    60 s timeout) -> spell out `par={s: None}` and the walk.
#  * s2's cycle walk text was worse than v1's union-find text -> keep v1.
# So t1_s3 = t1_s1a with only the diameter rule replaced.

DIAM_S3 = (
    "Diameter (graph is connected): BFS from EVERY node (n*(n+m) steps: a few seconds "
    "for n <= 2000 with deque and dicts). Keep the best triple together: "
    "`best=(-1,None,None)`; for each s: `d=bfs(s)`; `t=max(d,key=d.get)`; "
    "`if d[t]>best[0]: best=(d[t],s,t)`. Then rebuild the path with one more BFS from "
    "`s=best[1]` that starts with `par={s: None}` (the root must be in par, or the walk "
    "back never stops) and does `if w not in par: par[w]=u`; walk back from best[2] with "
    "`while v is not None: path.append(v); v=par[v]`, reverse, check it with "
    "check_diameter_path, save it. Never use a two-sweep shortcut or a sample of start "
    "nodes: they can miss the true diameter.")

RULES_SPECIFIC3 = [DIAM_S3 if r.startswith("Diameter") else r for r in RULES_SPECIFIC]


@variant
def t1_s3():
    return write("t1_s3", SYSTEM_SPECIFIC, RULES_SPECIFIC3,
                 "T1 specific v3 = t1_s1a with only the diameter rule replaced (all-node BFS, "
                 "(d,s,t) triple, rooted parent dict); no extra assert line; v1 cycle rule.",
                 **LEAN)


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "src"))
    from graphharness.agent import Harness
    for name, fn in VARIANTS.items():
        h = fn()
        H = Harness.from_dict(h)
        msg = H.system_message()
        print(f"{name}: {len(msg)} chars, ~{len(msg)//4} tokens, {len(H.effective_rules())} rules")
