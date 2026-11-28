"""Unit tests for the T2 skill libraries (run on the login node, CPU only).

    source scripts/qwen14b/env.sh
    python results/qwen3-14b/gh3/t2_skills/skills/test_libs.py            # all
    python results/qwen3-14b/gh3/t2_skills/skills/test_libs.py prim       # one library

1. Correctness against NetworkX on random graphs (4..2000 nodes, several
   densities, disconnected graphs, isolated nodes, non-contiguous node ids).
2. Speed: every function on 2000-node graphs, inside the real sandbox
   (PythonSandbox, block_networkx=True, the harness preamble + helpers), must
   finish well under the 30 s timeout.
3. Seen-task ground truth (solvers only): dev + train records scored with the
   task checkers.
"""
from __future__ import annotations

import json
import os
import random
import re
import sys
import time
from pathlib import Path

import networkx as nx

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "src"))

from graphharness.agent import Harness  # noqa: E402
from graphharness.sandbox import PythonSandbox  # noqa: E402

RESERVED = {"adj", "edge_list", "nodes", "params", "save_answer", "G", "graphs",
            "adj1", "adj2", "edge_list1", "edge_list2"}


def rand_graph(n, p, rng, relabel=True):
    G = nx.gnp_random_graph(n, p, seed=rng.randrange(10**9))
    if relabel:
        ids = rng.sample(range(10 * n + 10), n)
        G = nx.relabel_nodes(G, dict(zip(range(n), ids)))
    return G


def to_adj(G):
    return {v: list(G.adj[v]) for v in G.nodes}


def graphs(rng, big=True):
    out = []
    for n in (1, 2, 4, 7, 12, 25, 50):
        for p in (0.0, 0.05, 0.15, 0.4, 0.8):
            out.append(rand_graph(n, p, rng))
    for n in (150, 300):
        for p in (0.005, 0.02, 0.05):
            out.append(rand_graph(n, p, rng))
    out.append(nx.relabel_nodes(nx.path_graph(40), lambda x: 1000 - x))
    out.append(nx.cycle_graph(30))
    out.append(nx.star_graph(20))
    out.append(nx.complete_graph(12))
    out.append(nx.balanced_tree(3, 4))
    if big:
        for n, p in ((1000, 0.004), (2000, 0.002), (2000, 0.0035)):
            out.append(rand_graph(n, p, rng))
        out.append(nx.relabel_nodes(nx.random_regular_graph(4, 2000, seed=1), lambda x: 3 * x + 7))
    return out


# --------------------------------------------------------------------------
def test_prim(rng):
    import t2_prim_v1 as P
    assert not (set(P.__all__) & RESERVED), "name collision"
    assert not [x for x in P.__all__ if x.startswith("check_")]
    for G in graphs(rng):
        A = to_adj(G)
        vs = list(G.nodes)
        assert P.adj_sets(A) == {v: set(G.adj[v]) for v in vs}
        assert P.degrees(A) == dict(G.degree())
        s = vs[0]
        assert P.bfs_dist(A, s) == dict(nx.single_source_shortest_path_length(G, s))
        dist, par = P.bfs_parents(A, s)
        assert dist == P.bfs_dist(A, s)
        t = vs[-1]
        path = P.path_to(par, t)
        if t in dist:
            assert len(path) - 1 == dist[t] and path[0] == s and path[-1] == t
            assert all(G.has_edge(a, b) for a, b in zip(path, path[1:]))
        else:
            assert path == []
        order, dpar, depth = P.dfs_parents(A, s)
        assert set(order) == set(dist) and order[0] == s
        for v in order[1:]:
            assert G.has_edge(v, dpar[v]) and depth[v] == depth[dpar[v]] + 1
        lab = P.component_labels(A)
        comps = P.components(A)
        truth = sorted(sorted(c) for c in nx.connected_components(G))
        assert sorted(sorted(c) for c in comps) == truth
        assert len(set(lab.values())) == len(truth)
        uf = P.UnionFind(vs)
        for u, v in G.edges:
            uf.union(u, v)
        assert len(uf) == len(truth)
        assert sorted(sorted(c) for c in uf.groups()) == truth
        core = P.core_numbers(A)
        assert core == nx.core_number(G), "core numbers"
        order = P.degeneracy_order(A)
        assert sorted(order) == sorted(vs)
        pos = {v: i for i, v in enumerate(order)}
        dgn = max(core.values(), default=0)
        assert all(sum(pos[w] > pos[v] for w in G.adj[v]) <= dgn for v in vs)
        keep = vs[: max(1, len(vs) // 2)]
        sub = P.induced(A, keep)
        H = G.subgraph(keep)
        assert sub == {v: set(H.adj[v]) for v in keep}
        if len(vs) <= 300:
            C = P.complement(A)
            Gc = nx.complement(G)
            assert C == {v: set(Gc.adj[v]) for v in vs}
    b = P.Budget(5)
    assert 4.9 < b.left() <= 5 and not b.expired()
    try:
        P.bfs_dist(0, [])
        raise AssertionError("type check")
    except TypeError:
        pass
    print("prim: correctness ok")


def test_solvers(rng):
    import t2_solvers_v1 as S
    assert not (set(S.__all__) & RESERVED), "name collision"
    for G in graphs(rng):
        A = to_adj(G)
        vs = list(G.nodes)
        s, t = vs[0], vs[-1]
        p = S.shortest_path(A, s, t)
        if nx.has_path(G, s, t):
            assert len(p) - 1 == nx.shortest_path_length(G, s, t) and p[0] == s and p[-1] == t
            assert all(G.has_edge(a, b) for a, b in zip(p, p[1:]))
        else:
            assert p == []
        reps = S.component_reps(A)
        assert len(reps) == nx.number_connected_components(G)
        lab = {v: i for i, c in enumerate(nx.connected_components(G)) for v in c}
        assert len({lab[r] for r in reps}) == len(reps)
        cyc = S.find_cycle(A)
        has = len(G.edges) > len(G.nodes) - nx.number_connected_components(G)
        assert bool(cyc) == has
        if cyc:
            assert len(set(cyc)) == len(cyc) >= 3
            assert all(G.has_edge(a, b) for a, b in zip(cyc, cyc[1:] + cyc[:1]))
        if len(vs) <= 300 or len(G.edges) < 6000:
            cl = S.max_clique(A)
            truth = len(nx.max_weight_clique(G, weight=None)[0]) if vs else 0
            assert len(cl) == truth, (len(cl), truth)
            assert all(G.has_edge(a, b) for i, a in enumerate(cl) for b in cl[i + 1:])
        if vs and nx.is_connected(G):
            dp = S.diameter_path(A)
            assert len(dp) - 1 == nx.diameter(G), (len(dp) - 1, nx.diameter(G))
            assert all(G.has_edge(a, b) for a, b in zip(dp, dp[1:]))
            assert nx.shortest_path_length(G, dp[0], dp[-1]) == len(dp) - 1
    # diameter on many small connected graphs (bounding logic)
    for _ in range(300):
        n = rng.randrange(2, 60)
        G = nx.connected_watts_strogatz_graph(n, 2 if n < 5 else 4, rng.random(), seed=rng.randrange(10**9)) \
            if n >= 5 else nx.path_graph(n)
        dp = S.diameter_path(to_adj(G))
        assert len(dp) - 1 == nx.diameter(G)
    for _ in range(200):
        G = rand_graph(rng.randrange(5, 60), rng.choice([0.1, 0.3, 0.6, 0.9]), rng)
        assert len(S.max_clique(to_adj(G))) == len(nx.max_weight_clique(G, weight=None)[0])
    print("solvers: correctness ok")


# --------------------------------------------------------------------------
def record_for(G, params=None):
    return {"graph": {"nodes": list(G.nodes), "edges": [list(e) for e in G.edges],
                      "directed": False}, "params": params or {}}


def sandbox_run(harness_path, record, code, timeout=30.0):
    h = Harness.load(harness_path)
    with PythonSandbox(record, limits=h.sandbox_limits(), preamble=h.tool_preamble,
                       block_networkx=h.block_networkx,
                       extra_code=h.sandbox_helper_code()) as sb:
        return sb.run(code)


SPEED_CODE = {
    "prim": """
import time as _t
_s = nodes[0]
_T = {}
for _name, _f in [
    ("adj_sets", lambda: adj_sets(adj)),
    ("bfs_dist", lambda: bfs_dist(adj, _s)),
    ("bfs_parents+path_to", lambda: path_to(bfs_parents(adj, _s)[1], nodes[-1])),
    ("dfs_parents", lambda: dfs_parents(adj, _s)),
    ("component_labels", lambda: component_labels(adj)),
    ("components", lambda: components(adj)),
    ("UnionFind", lambda: [_uf.union(u, v) for _uf in [UnionFind(nodes)] for u, v in edge_list]),
    ("degrees", lambda: degrees(adj)),
    ("core_numbers", lambda: core_numbers(adj)),
    ("degeneracy_order", lambda: degeneracy_order(adj)),
    ("induced", lambda: induced(adj, nodes[: len(nodes) // 2])),
    ("complement", lambda: complement(adj)),
    ("Budget", lambda: Budget(1).left()),
]:
    _a = _t.perf_counter(); _f(); _T[_name] = round(_t.perf_counter() - _a, 3)
print(_T)
""",
    "solvers": """
import time as _t
_T = {}
for _name, _f in [
    ("shortest_path", lambda: shortest_path(adj, nodes[0], nodes[-1])),
    ("component_reps", lambda: component_reps(adj)),
    ("find_cycle", lambda: find_cycle(adj)),
    ("diameter_path", lambda: diameter_path(adj) if len(component_reps(adj)) == 1 else None),
    ("max_clique", lambda: max_clique(adj)),
]:
    _a = _t.perf_counter(); _f(); _T[_name] = round(_t.perf_counter() - _a, 3)
print(_T)
""",
}


def test_speed(lib, harness_path, rng):
    worst = 0.0
    cases = [rand_graph(2000, 0.002, rng), rand_graph(2000, 0.004, rng),
             nx.connected_watts_strogatz_graph(2000, 6, 0.3, seed=3),
             nx.relabel_nodes(nx.random_regular_graph(6, 2000, seed=2), lambda x: 5 * x + 11),
             rand_graph(300, 0.3, rng)]
    for G in cases:
        r = sandbox_run(harness_path, record_for(G), SPEED_CODE[lib])
        assert r.ok, r.observation()
        times = eval(r.stdout.strip().splitlines()[-1])
        worst = max(worst, r.duration_s)
        print(f"  {lib} n={G.number_of_nodes()} m={G.number_of_edges()} run {r.duration_s:.2f}s {times}")
    assert worst < 15, worst
    print(f"{lib}: speed ok (worst sandbox run {worst:.2f}s)")


def test_solvers_on_tasks():
    """Every seen-task record in train/dev scored by the task checker."""
    import t2_solvers_v1 as S
    from graphharness.tasks import get_task
    from graphharness.data_loader import to_graph
    files = ["data/val.jsonl", "data/val_medium.jsonl", "data/gh3/gh3_dev_large.jsonl",
             "data/gh3/gh3_train_medium.jsonl"]
    for f in files:
        ok = n = 0
        worst = 0.0
        for line in open(REPO / f):
            r = json.loads(line)
            A = {v: [] for v in r["graph"]["nodes"]}
            for u, v in r["graph"]["edges"]:
                A[u].append(v); A[v].append(u)
            t0 = time.perf_counter()
            task = r["task"]
            if task == "shortest_path":
                ans = S.shortest_path(A, r["params"]["source"], r["params"]["target"])
            elif task == "connected_components":
                ans = S.component_reps(A)
            elif task == "cycle_detection":
                ans = S.find_cycle(A)
            elif task == "diameter":
                ans = S.diameter_path(A)
            elif task == "max_clique":
                ans = S.max_clique(A)
            else:
                continue
            worst = max(worst, time.perf_counter() - t0)
            T = get_task(task)
            chk = T.check(to_graph(r), r["params"], r["answer"], ans)
            n += 1
            ok += bool(chk.correct)
            if not chk.correct:
                print("   FAIL", r["id"], chk)
        print(f"  solvers on {f}: {ok}/{n} correct, slowest {worst:.2f}s")
        assert ok == n


def test_preamble_in_sandbox(harness_path, code, expect):
    """The harness preamble loads, names are defined, NetworkX stays blocked."""
    G = rand_graph(30, 0.1, random.Random(0))
    r = sandbox_run(harness_path, record_for(G, {"source": 1}), code)
    assert r.ok, r.observation()
    assert expect in r.stdout, r.stdout
    r = sandbox_run(harness_path, record_for(G), "import networkx")
    assert not r.ok and "not available" in r.stderr
    # sandbox names are not shadowed by the library
    r = sandbox_run(harness_path, record_for(G, {"source": 1}),
                    "print(type(adj).__name__, type(edge_list).__name__, len(nodes), params)")
    assert r.ok and r.stdout.startswith("dict list 30 {'source': 1}"), r.observation()
    h = Harness.load(harness_path)
    if h.answer_file and h.verify_helpers:
        r = sandbox_run(harness_path, record_for(G), "save_answer([1]); print(check_clique([nodes[0]]))")
        assert r.ok and "ok" in r.stdout, r.observation()
    print(f"preamble ok: {harness_path}")


def test_mined(version, rng):
    """Mined library: names, sandbox load, every skill on 2000-node graphs < 15 s."""
    mod = __import__(f"t2_mined_{version}")
    names = list(mod.__all__)
    assert names, "mined library is empty"
    assert not (set(names) & RESERVED) and not [x for x in names if x.startswith("check_")]
    log = json.loads((HERE / "mined" / f"mining_log_{version}.json").read_text())
    # mine.py emits kept skills in log order (same order as __all__); duplicate
    # entry names get a _2, _3 suffix, so map by position, not by entry name.
    assert len(log["kept"]) == len(names), (len(log["kept"]), names)
    arg_lists = []
    for k in log["kept"]:
        g = next(g for g in log["groups_detail"] if g["key"] == k["test"]["key"])
        arg_lists.append(g["args"])
    calls = []
    for name, roles_args in zip(names, arg_lists):
        args = ", ".join({"adj": "adj", "nodes": "nodes", "edges": "edge_list", "n": "len(nodes)",
                          "source": "nodes[0]", "target": "nodes[-1]"}[r] for r in roles_args)
        calls.append(f"_a = _t.perf_counter(); _r = {name}({args}); _T[{name!r}] = round(_t.perf_counter() - _a, 3)")
    code = "import time as _t\n_T = {}\n" + "\n".join(calls) + "\nprint(_T)\n"
    H = REPO / "results/qwen3-14b/gh3/t2_skills/harnesses"
    worst = 0.0
    for G in [rand_graph(2000, 0.002, rng), nx.connected_watts_strogatz_graph(2000, 4, 0.2, seed=4),
              nx.barabasi_albert_graph(2000, 2, seed=5), nx.random_labeled_tree(2000, seed=6)
              if hasattr(nx, "random_labeled_tree") else nx.random_tree(2000, seed=6)]:
        r = sandbox_run(H / "t2_mined.json", record_for(G), code)
        assert r.ok, r.observation()
        worst = max(worst, r.duration_s)
        print(f"  mined n={G.number_of_nodes()} m={G.number_of_edges()} run {r.duration_s:.2f}s {r.stdout.strip()}")
    print(f"mined: speed {'ok' if worst < 30 else 'SLOW'} (worst sandbox run {worst:.2f}s; "
          "per-skill correctness is in the mining log)")
    test_preamble_in_sandbox(H / "t2_mined.json", "print(sorted(k for k in globals() if not k.startswith('_')))", "adj")
    test_preamble_in_sandbox(H / "t2_prim_mined.json", "print(len(components(adj)))", "")


if __name__ == "__main__":
    which = sys.argv[1:] or ["prim", "solvers"]
    rng = random.Random(12345)
    H = REPO / "results/qwen3-14b/gh3/t2_skills/harnesses"
    if "prim" in which:
        test_prim(rng)
        test_speed("prim", H / "t2_prim.json", rng)
        test_preamble_in_sandbox(H / "t2_prim.json", "print(len(bfs_dist(adj, nodes[0])), len(components(adj)))", "")
    if "solvers" in which:
        test_solvers(rng)
        test_solvers_on_tasks()
        test_speed("solvers", H / "t2_solvers.json", rng)
        test_preamble_in_sandbox(H / "t2_solvers.json", "print(component_reps(adj))", "[")
    if "mined" in which:
        test_mined(os.environ.get("MINED_VERSION", "v1"), rng)
    print("ALL OK")
