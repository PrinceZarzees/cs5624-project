#!/usr/bin/env python3
"""Mine a skill library from the model's OWN correct code (T2 'mined' variant).

    source scripts/qwen14b/env.sh
    python results/qwen3-14b/gh3/t2_skills/skills/mine.py --version v1

Input: trajectories of the base harness (baseline_c_scale_nolib) on the
training pools gh3_train_big and gh3_train_medium
(results/qwen3-14b/gh3/t2_skills/runs/mining/...).  Fully automatic stages:

 1. split   Each training problem goes to MINE (70%) or TEST (30%) by a hash
            of its id.  Only MINE problems are mined; TEST problems are only
            used to unit-test candidates.
 2. extract For every MINE problem the model solved correctly, every code run
            that finished without error is parsed; each top-level `def` becomes
            a candidate together with the other top-level defs/classes it calls
            (its closure) and the stdlib imports it uses.  Rejected: functions
            that read script variables or sandbox globals (`adj`, `params`, ...)
            instead of taking them as arguments, use `global`, or call
            sandbox-only helpers (save_answer/check_*).
 3. dedup   Closures are canonicalised (docstrings dropped, local names and
            function names alpha-renamed) and grouped; each group keeps the
            model's most frequent spelling and a count of how often the model
            wrote it.
 4. roles   The entry function's parameters are mapped by name to sandbox
            inputs (adj / source / target / nodes / edges / n).  Functions
            with an unmappable required parameter are internal helpers only.
 5. test    Each mappable group runs (child process, rlimits, no network) on
            TEST problems of the task it came from (up to 40 small + all
            medium held-out problems) and on synthetic 1000-2000 node graphs.
            The output is turned into an answer by a fixed adapter for its
            kind (node list, list of components, number, bool, distance dict)
            and scored with the task's own checker (or BFS distances).
            PASS = >= 95% correct on held-out problems, never mutates `adj`,
            and every synthetic large graph is solved correctly in <= 10 s.
 6. select  Per role (task, output kind) the passing group the model wrote
            most often is kept (ties: faster).  Names are kept unless they
            collide with sandbox names (then prefixed `my_`) or with each
            other (suffix).  Internal helpers get a unique suffix.
 7. emit    t2_mined_<version>.py (library) + mined_<version>_doc.txt (the
            comment block for the harness preamble) + a JSON/markdown log.

No manual edits happen in this script; any manual cleanup is recorded in
mined/MANUAL_CLEANUP.md.
"""
from __future__ import annotations

import argparse
import ast
import builtins
import collections
import json
import os
import random
import re
import resource
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path

import networkx as nx

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO / "src"))
from graphharness.data_loader import to_graph  # noqa: E402
from graphharness.sandbox import network_isolation_prefix  # noqa: E402
from graphharness.tasks import get_task  # noqa: E402

MINING_RUNS = REPO / "results/qwen3-14b/gh3/t2_skills/runs/mining/baseline_a_py_nolib"
POOLS = {"gh3_train_big": REPO / "data/gh3/gh3_train_big.jsonl",
         "gh3_train_medium": REPO / "data/gh3/gh3_train_medium.jsonl"}
OUT = HERE / "mined"

STDLIB_OK = {"collections", "itertools", "heapq", "math", "functools", "bisect",
             "random", "time", "sys", "operator", "copy"}
SANDBOX_GLOBALS = {"adj", "edge_list", "nodes", "params", "G", "graphs",
                   "adj1", "adj2", "edge_list1", "edge_list2"}
SANDBOX_HELPERS = {"save_answer"}
RESERVED = SANDBOX_GLOBALS | SANDBOX_HELPERS
BUILTINS = set(dir(builtins))

ROLE_NAMES = {
    "adj": {"adj", "graph", "g", "adjacency", "adj_list", "adjacency_list", "adj_dict",
            "neighbors", "neighbours", "adj_map", "graph_adj"},
    "source": {"source", "start", "src", "s", "start_node", "source_node", "begin",
               "origin", "root", "u"},
    "target": {"target", "end", "dst", "t", "goal", "end_node", "target_node", "dest",
               "destination", "v"},
    "nodes": {"nodes", "vertices", "node_list", "all_nodes", "vertex_list"},
    "edges": {"edges", "edge_list", "edgelist"},
    "n": {"n", "num_nodes", "num_vertices", "n_nodes"},
}
SEEN_TASKS = ["shortest_path", "connected_components", "cycle_detection", "diameter",
              "max_clique"]


def is_mine(pid: str) -> bool:
    return zlib.crc32(pid.encode()) % 10 < 7


# --------------------------------------------------------------------------
# 2. extraction
# --------------------------------------------------------------------------
class _Names(ast.NodeVisitor):
    def __init__(self):
        self.loads, self.stores, self.globals_ = set(), set(), False

    def visit_Name(self, n):
        (self.loads if isinstance(n.ctx, ast.Load) else self.stores).add(n.id)

    def visit_arg(self, n):
        self.stores.add(n.arg)

    def visit_FunctionDef(self, n):
        self.stores.add(n.name)
        self.generic_visit(n)

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, n):
        self.stores.add(n.name)
        self.generic_visit(n)

    def visit_Global(self, n):
        self.globals_ = True

    def visit_Import(self, n):
        for a in n.names:
            self.stores.add((a.asname or a.name).split(".")[0])

    def visit_ImportFrom(self, n):
        for a in n.names:
            self.stores.add(a.asname or a.name)

    def visit_ExceptHandler(self, n):
        if n.name:
            self.stores.add(n.name)
        self.generic_visit(n)


def free_names(fn: ast.AST) -> tuple[set[str], bool]:
    v = _Names()
    v.visit(fn)
    # the function's own name is bound in the module, not locally
    stores = v.stores - ({fn.name} if isinstance(fn, ast.FunctionDef) else set())
    return v.loads - stores - BUILTINS, v.globals_


def module_imports(tree: ast.Module) -> dict[str, str]:
    """name -> import statement source, stdlib allowlist only."""
    out = {}
    for n in tree.body:
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name.split(".")[0] in STDLIB_OK:
                    out[(a.asname or a.name).split(".")[0]] = ast.unparse(
                        ast.Import(names=[a]))
        elif isinstance(n, ast.ImportFrom) and n.module and n.module.split(".")[0] in STDLIB_OK:
            for a in n.names:
                if a.name != "*":
                    out[a.asname or a.name] = ast.unparse(
                        ast.ImportFrom(module=n.module, names=[a], level=0))
    return out


def strip_docstrings(node: ast.AST) -> ast.AST:
    for n in ast.walk(node):
        if isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)) and n.body \
                and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant) \
                and isinstance(n.body[0].value.value, str):
            n.body = n.body[1:] or [ast.Pass()]
    return node


def extract(code: str):
    """Yield (entry name, closure defs [ast], imports [str]) or (name, None, reason)."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return
    defs = {n.name: n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    imps = module_imports(tree)
    info = {}
    for name, d in defs.items():
        info[name] = free_names(d)
    for name, d in defs.items():
        if not isinstance(d, ast.FunctionDef):
            continue
        closure, todo, need_imp, reason = [], [name], set(), ""
        seen = set()
        while todo and not reason:
            k = todo.pop()
            if k in seen:
                continue
            seen.add(k)
            closure.append(k)
            free, uses_global = info[k]
            if uses_global:
                reason = "uses `global`"
                break
            for f in sorted(free):
                if f in defs:
                    todo.append(f)
                elif f in imps:
                    need_imp.add(imps[f])
                elif f in SANDBOX_HELPERS or f.startswith("check_"):
                    reason = f"calls sandbox helper {f}"
                elif f in SANDBOX_GLOBALS:
                    reason = f"reads sandbox global `{f}`"
                else:
                    reason = f"reads script variable `{f}`"
                if reason:
                    break
        if reason:
            yield name, None, reason
        else:
            order = [k for k in defs if k in set(closure)]  # source order
            yield name, [defs[k] for k in order], sorted(need_imp)


# --------------------------------------------------------------------------
# 3. canonical form
# --------------------------------------------------------------------------
class _Canon(ast.NodeTransformer):
    def __init__(self, fnames):
        self.map = {f: f"F{i}" for i, f in enumerate(fnames)}
        self.local = {}

    def _n(self, name):
        if name in self.map:
            return self.map[name]
        if name in BUILTINS:
            return name
        return self.local.setdefault(name, f"v{len(self.local)}")

    def visit_FunctionDef(self, n):
        n.name = self.map.get(n.name, n.name)
        self.generic_visit(n)
        return n

    def visit_ClassDef(self, n):
        n.name = self.map.get(n.name, n.name)
        self.generic_visit(n)
        return n

    def visit_arg(self, n):
        n.arg = self._n(n.arg)
        n.annotation = None
        return n

    def visit_Name(self, n):
        n.id = self._n(n.id) if n.id not in IMPORTED else n.id
        return n


IMPORTED: set[str] = set()


def canonical(closure: list[ast.AST], entry: str) -> str:
    import copy
    nodes_ = [strip_docstrings(copy.deepcopy(d)) for d in closure]
    names = [entry] + [d.name for d in closure if d.name != entry]
    c = _Canon(names)
    mod = ast.Module(body=[c.visit(d) for d in nodes_], type_ignores=[])
    return ast.dump(mod, annotate_fields=False)


# --------------------------------------------------------------------------
# 4. roles
# --------------------------------------------------------------------------
def map_args(fn: ast.FunctionDef):
    a = fn.args
    if a.vararg or a.kwonlyargs and any(d is None for d in a.kw_defaults):
        return None
    params = [p.arg for p in a.posonlyargs + a.args]
    n_required = len(params) - len(a.defaults)
    roles = []
    for i, p in enumerate(params):
        role = next((r for r, names in ROLE_NAMES.items() if p.lower() in names), None)
        if role is None:
            if i >= n_required:
                break  # leave optional parameters at their defaults
            return None
        roles.append(role)
    if len(set(roles)) != len(roles):
        return None
    return roles


# --------------------------------------------------------------------------
# 5. tests
# --------------------------------------------------------------------------
def load_pool(name):
    return [json.loads(l) for l in open(POOLS[name])]


def synthetic_large(task: str, rng: random.Random):
    """Synthetic 1000-2000 node graphs in the style of the gh3 generator."""
    out = []
    T = get_task(task)
    for k in range(4):
        n = rng.choice([1000, 1500, 2000])
        fam = ["er", "ws", "ba", "er"][k]  # the gh3 generator's families for these tasks
        if task == "connected_components":
            parts = []
            off = 0
            for _ in range(rng.randrange(3, 15)):
                m = rng.randrange(20, n // 4)
                H = nx.gnm_random_graph(m, int(1.5 * m), seed=rng.randrange(10**9))
                parts.append(nx.relabel_nodes(H, {i: i + off for i in range(m)}))
                off += m
            G = nx.union_all(parts)
        elif task == "cycle_detection":
            G = nx.random_labeled_tree(n, seed=rng.randrange(10**9)) if hasattr(nx, "random_labeled_tree") \
                else nx.random_tree(n, seed=rng.randrange(10**9))
            G = nx.Graph(G)
            for _ in range(k % 3):  # 0, 1 or 2 extra edges
                u, v = rng.sample(range(n), 2)
                G.add_edge(u, v)
        elif fam == "er":
            G = nx.gnm_random_graph(n, int(1.6 * n), seed=rng.randrange(10**9))
        elif fam == "ws":
            G = nx.connected_watts_strogatz_graph(n, 4, 0.2, seed=rng.randrange(10**9))
        elif fam == "ba":
            G = nx.barabasi_albert_graph(n, 2, seed=rng.randrange(10**9))
        else:
            G = nx.Graph(nx.random_tree(n, seed=rng.randrange(10**9))
                         if not hasattr(nx, "random_labeled_tree")
                         else nx.random_labeled_tree(n, seed=rng.randrange(10**9)))
        if task == "max_clique":
            planted = rng.sample(list(G.nodes), rng.randrange(4, 10))
            G.add_edges_from((a, b) for i, a in enumerate(planted) for b in planted[i + 1:])
        if task in ("diameter", "shortest_path") and not nx.is_connected(G):
            G = G.subgraph(max(nx.connected_components(G), key=len)).copy()
        out.append(G)
    # cycle detection / components: one deep, path-like graph (deep DFS recursion)
    n = 1500
    if task not in ("cycle_detection", "connected_components"):
        n = 0
    G = nx.path_graph(n)
    if task == "connected_components":
        G.remove_edges_from([(i, i + 1) for i in range(299, n - 1, 300)])
    elif task == "cycle_detection":
        G.add_edge(5, n - 5)
    if n:
        out.append(G)
    graphs_, out = out, []
    for k, G in enumerate(graphs_):
        ids = rng.sample(range(10 * len(G) + 10), len(G))
        G = nx.relabel_nodes(G, dict(zip(G.nodes, ids)))
        params = T.make_params(G, rng)
        truth = T.solve(G, params)
        out.append({"id": f"synthetic/{task}/{k}", "task": task, "G": G, "params": params,
                    "answer": truth,
                    "graph": {"nodes": list(G.nodes), "edges": [list(e) for e in G.edges]}})
    return out


def fill_pair(problems, rng):
    """Problems without a (source, target) get a random pair (may be unreachable)."""
    out = []
    for p in problems:
        params = dict(p.get("params") or {})
        if "source" not in params:
            vs = p["graph"]["nodes"]
            params["source"], params["target"] = rng.choice(vs), rng.choice(vs)
        out.append({**p, "params": params})
    return out


HARDEN = """
import sys as _gh_sys, functools as _gh_ft
def _deep(f):
    # mining pipeline: allow deep recursion during the call (restored afterwards)
    @_gh_ft.wraps(f)
    def _w(*a, **k):
        old = _gh_sys.getrecursionlimit()
        _gh_sys.setrecursionlimit(max(old, 20000))
        try:
            return f(*a, **k)
        finally:
            _gh_sys.setrecursionlimit(old)
    return _w
"""


def harden(src, entry):
    return HARDEN + "\n" + src + f"\n{entry} = _deep({entry})\n"


def run_driver(code, func, args, problems, timeout_s, wall_s):
    code = harden(code, func)
    spec = {"code": code, "func": func, "args": args, "timeout_s": timeout_s,
            "problems": [{"id": p["id"], "nodes": p["graph"]["nodes"],
                          "edges": [e[:2] for e in p["graph"]["edges"]],
                          "params": p.get("params") or {}} for p in problems]}
    with tempfile.TemporaryDirectory() as d:
        sp, op = Path(d) / "spec.json", Path(d) / "out.json"
        sp.write_text(json.dumps(spec))

        def limits():
            resource.setrlimit(resource.RLIMIT_AS, (3 * 1024**3,) * 2)
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        try:
            subprocess.run(network_isolation_prefix() + [sys.executable, "-I", str(HERE / "mine_driver.py"),
                                                         str(sp), str(op)],
                           cwd=d, timeout=wall_s, capture_output=True, preexec_fn=limits,
                           env={"PATH": os.environ.get("PATH", ""), "PYTHONHASHSEED": "0"})
            return json.loads(op.read_text())
        except (subprocess.TimeoutExpired, OSError, ValueError):
            return [{"id": p["id"], "status": "timeout"} for p in problems]


def unsafe(x):
    if isinstance(x, dict) and "__set__" in x:
        return set(unsafe(v) for v in x["__set__"])
    if isinstance(x, dict) and "__dict__" in x:
        return {unsafe(k): unsafe(v) for k, v in x["__dict__"]}
    if isinstance(x, list):
        return [unsafe(v) for v in x]
    return x


def kind_of(x):
    if isinstance(x, bool):
        return "bool"
    if isinstance(x, int):
        return "number"
    if isinstance(x, dict):
        return "distances"
    if isinstance(x, (list, set)):
        xs = list(x)
        if xs and all(isinstance(v, (list, set)) for v in xs):
            return "components"
        if all(isinstance(v, (int, str)) and not isinstance(v, bool) for v in xs):
            return "nodes"
        if all(isinstance(v, list) and len(v) == 2 for v in xs):
            return "pairs"
    if x is None:
        return "none"
    return "other"


def oracle_of(task, args):
    """Which reference the output is compared with, from the entry's inputs."""
    if args and "source" in args and "target" in args:
        return "st"          # a question about the pair (source, target)
    if args and "source" in args:
        return "from_source"
    return task              # whole-graph function: the origin task's checker


def score(task, prob, out, kind, args=None):
    """True/False: the adapted output is correct for this problem."""
    G = prob.get("G") or to_graph(prob)
    truth = prob["answer"]
    params = prob.get("params") or {}
    T = get_task(task)
    orc = oracle_of(task, args)
    if orc == "st":
        s, t = params["source"], params["target"]
        reach = nx.has_path(G, s, t)
        if kind in ("none", "nodes") and not (out or []):
            return not reach
        if kind == "nodes":
            p = list(out)
            return (reach and p[0] == s and p[-1] == t and len(set(p)) == len(p)
                    and all(G.has_edge(a, b) for a, b in zip(p, p[1:]))
                    and len(p) - 1 == nx.shortest_path_length(G, s, t))
        if kind == "number":
            return reach and out == nx.shortest_path_length(G, s, t) or (not reach and out in (-1, None))
        if kind == "bool":
            return out == reach
        return False
    if orc == "from_source":
        if kind == "distances":
            return out == dict(nx.single_source_shortest_path_length(G, params["source"]))
        if kind == "nodes":  # the nodes reachable from source (order ignored)
            out = list(out)
            return len(set(out)) == len(out) and \
                set(out) == nx.node_connected_component(G, params["source"])
        return False
    if kind == "none":
        out, kind = [], "nodes"  # None = "nothing found" (only right for negative cases)
    if kind == "nodes":
        nodes = list(out)
        if task in ("connected_components",):
            return T.check(G, params, truth, nodes).correct
        return T.check(G, params, truth, nodes).correct
    if kind == "components" and task == "connected_components":
        return T.check(G, params, truth, [next(iter(c)) for c in out if c]).correct
    if kind == "number":
        want = {"shortest_path": truth.get("length"), "connected_components": truth.get("count"),
                "diameter": truth.get("diameter"), "max_clique": truth.get("size")}.get(task)
        return want is not None and out == want
    if kind == "bool":
        want = {"cycle_detection": truth.get("has_cycle"),
                "shortest_path": truth.get("length", -1) != -1}.get(task)
        return want is not None and out == want
    return False


ROLE_DOC = {
    ("st", "nodes"): "a shortest path [source, ..., target] as a node list{empty}",
    ("st", "number"): "the shortest-path distance between the two nodes",
    ("st", "bool"): "True if target is reachable from source",
    ("from_source", "distances"): "{node: hop distance from the start node}",
    ("from_source", "nodes"): "the nodes reachable from the start node (its component)",
    ("shortest_path", "nodes"): "a shortest path [source, ..., target] as a node list",
    ("shortest_path", "number"): "the shortest-path length (number of edges)",
    ("shortest_path", "distances"): "{node: hop distance from the start node}",
    ("shortest_path", "bool"): "True if target is reachable from source",
    ("connected_components", "components"): "the connected components (each a collection of nodes)",
    ("connected_components", "nodes"): "one node from each connected component",
    ("connected_components", "number"): "the number of connected components",
    ("cycle_detection", "nodes"): "one cycle as a node list{empty}",
    ("cycle_detection", "bool"): "True if the graph has a cycle",
    ("diameter", "nodes"): "a shortest path between two farthest-apart nodes (length = diameter)",
    ("diameter", "number"): "the diameter (largest shortest-path distance)",
    ("diameter", "distances"): "{node: hop distance from the start node}",
    ("max_clique", "nodes"): "a maximum clique as a node list",
    ("max_clique", "number"): "the size of a maximum clique",
}


# --------------------------------------------------------------------------
def collect(trajectory_roots):
    """MINE-side candidates from correct problems."""
    cands = []
    rejects = collections.Counter()
    n_correct = n_prob = 0
    for pool, root in trajectory_roots.items():
        if not (root / "trajectories").exists():
            print(f"[extract] no trajectories for {pool} yet")
            continue
        scores = {}
        sf = root / "scores.jsonl"
        if sf.exists():
            for line in open(sf):
                s = json.loads(line)
                scores[s["id"]] = s
        else:  # run still in progress: score the predictions written so far
            from graphharness.evaluate_answer import score_response
            recs = {r["id"]: r for r in load_pool(pool)}
            for line in open(root / "predictions.jsonl"):
                pr = json.loads(line)
                scores[pr["id"]] = score_response(recs[pr["id"]], pr["response"])
        for f in sorted((root / "trajectories").glob("*.json")):
            t = json.loads(f.read_text())
            pid = t["id"]
            if not is_mine(pid):
                continue
            n_prob += 1
            if not scores.get(pid, {}).get("correct"):
                continue
            n_correct += 1
            for st in t.get("steps", []):
                if not st.get("code") or not st.get("ok"):
                    continue
                for name, closure, imps in extract(st["code"]):
                    if closure is None:
                        rejects[imps.split("`")[0].strip() if "`" in imps else imps] += 1
                        rejects["total"] += 1
                        continue
                    cands.append({"pool": pool, "pid": pid, "task": t["task"], "entry": name,
                                  "closure": closure, "imports": imps})
    return cands, rejects, n_prob, n_correct


def closure_source(c):
    return "\n".join(c["imports"]) + ("\n\n" if c["imports"] else "") + \
        "\n\n".join(ast.unparse(d) for d in c["closure"]) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="v1")
    ap.add_argument("--small-per-task", type=int, default=40)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--runs", default=str(MINING_RUNS),
                    help="harness run dir holding <pool>/rep1/trajectories")
    a = ap.parse_args(argv)
    rng = random.Random(a.seed)
    OUT.mkdir(exist_ok=True)
    t_start = time.time()

    roots = {p: Path(a.runs) / p / "rep1" for p in POOLS}
    cands, rejects, n_prob, n_correct = collect(roots)
    print(f"[extract] MINE problems {n_prob}, solved correctly {n_correct}, "
          f"candidate functions {len(cands)}, rejected {rejects['total']}")

    # 3. dedup
    global IMPORTED
    groups = {}
    for c in cands:
        IMPORTED = {s.split()[-1] for s in c["imports"]}
        key = canonical(c["closure"], c["entry"])
        g = groups.setdefault(key, {"members": [], "tasks": collections.Counter(),
                                    "spellings": collections.Counter()})
        g["members"].append(c)
        g["tasks"][c["task"]] += 1
        g["spellings"][closure_source(c)] += 1
    print(f"[dedup] {len(groups)} distinct closures")

    # 4. roles + representative spelling
    reps = []
    for key, g in groups.items():
        src, _ = g["spellings"].most_common(1)[0]
        c = next(m for m in g["members"] if closure_source(m) == src)
        entry = next(d for d in c["closure"] if getattr(d, "name", None) == c["entry"])
        args = map_args(entry)
        reps.append({"key": zlib.crc32(key.encode()), "entry": c["entry"], "source": src,
                     "count": len(g["members"]), "tasks": dict(g["tasks"]),
                     "task": g["tasks"].most_common(1)[0][0], "args": args,
                     "docstring": ast.get_docstring(entry) or ""})
    mappable = [r for r in reps if r["args"] is not None]
    print(f"[roles] {sum(r['args'] is not None for r in reps)} groups with mappable signature")

    # 5. tests
    pools = {p: load_pool(p) for p in POOLS}
    test_sets = {}
    for task in SEEN_TASKS:
        small = [r for r in pools["gh3_train_big"] if r["task"] == task and not is_mine(r["id"])]
        rng.shuffle(small)
        medium = [r for r in pools["gh3_train_medium"] if r["task"] == task and not is_mine(r["id"])]
        test_sets[task] = (fill_pair(small[: a.small_per_task] + medium, rng),
                           fill_pair(synthetic_large(task, rng), rng))
        print(f"[test] {task}: {len(test_sets[task][0])} held-out training problems, "
              f"{len(test_sets[task][1])} synthetic large graphs")
    results = []
    for r in sorted(mappable, key=lambda r: -r["count"]):
        if r["args"] is None:
            continue
        task = r["task"]
        held, large = test_sets[task]
        res = {"key": r["key"], "entry": r["entry"], "task": task, "count": r["count"]}
        out_h = run_driver(r["source"], r["entry"], r["args"], held, 10.0, 600)
        kinds = collections.Counter()
        empties = set()
        ok = mut = 0
        status = collections.Counter()
        for prob, o in zip(held, out_h):
            status[o["status"]] += 1
            mut += bool(o.get("mutated"))
            if o["status"] != "ok":
                continue
            val = unsafe(o["out"])
            k = kind_of(val)
            kinds[k] += 1
            if val is None or val == [] or val == set():
                empties.add(repr(val))
            ok += bool(score(task, prob, val, k, r["args"]))
        kind = next((k for k, _ in kinds.most_common() if k != "none"), "none")
        res.update({"oracle": oracle_of(task, r["args"]), "kind": kind, "held_n": len(held), "held_correct": ok,
                    "held_acc": ok / len(held), "status": dict(status), "mutates": mut > 0,
                    "empty_outputs": sorted(empties)})
        if res["held_acc"] >= 0.95 and not mut:
            out_l = run_driver(r["source"], r["entry"], r["args"], large, 10.0, 120)
            lok = 0
            times = []
            for prob, o in zip(large, out_l):
                if o["status"] == "ok":
                    val = unsafe(o["out"])
                    lok += bool(score(task, prob, val, kind_of(val), r["args"]))
                    times.append(o["time_s"])
            res.update({"large_correct": lok, "large_n": len(large),
                        "large_max_s": max(times) if times else None})
            res["pass"] = lok == len(large)
        else:
            res["pass"] = False
        r["test"] = res
        results.append(res)
        print(f"[test] {r['entry']:<28} {task:<21} x{r['count']:<4} kind={res['kind']:<10} "
              f"held {res['held_correct']}/{res['held_n']} "
              f"large {res.get('large_correct', '-')}/{res.get('large_n', '-')} "
              f"max {res.get('large_max_s') or 0:.2f}s -> {'PASS' if res['pass'] else 'fail'}")

    # 6. select
    by_role = collections.defaultdict(list)
    for r in mappable:
        t = r.get("test")
        if t and t["pass"]:
            by_role[(t["oracle"], t["kind"])].append(r)
    kept = []
    for role, rs in sorted(by_role.items()):
        rs.sort(key=lambda r: (-r["count"], r["test"].get("large_max_s") or 0))
        kept.append((role, rs[0]))

    # 7. emit
    exported, lib_parts, doc_lines = [], [], []
    used_names = set()
    for i, (role, r) in enumerate(kept):
        tree = ast.parse(r["source"])
        defs = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))]
        imps = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]
        name = r["entry"]
        if name in RESERVED or name.startswith("check_"):
            name = "my_" + name
        base, j = name, 2
        while name in used_names:
            name, j = f"{base}_{j}", j + 1
        used_names.add(name)
        rename = {r["entry"]: name}
        for d in defs:
            if d.name != r["entry"]:
                rename[d.name] = f"_{d.name}_k{i}"

        class _R(ast.NodeTransformer):
            def visit_Name(self, n):
                n.id = rename.get(n.id, n.id)
                return n

            def visit_FunctionDef(self, n):
                n.name = rename.get(n.name, n.name)
                self.generic_visit(n)
                return n

            def visit_ClassDef(self, n):
                n.name = rename.get(n.name, n.name)
                self.generic_visit(n)
                return n
        mod = ast.fix_missing_locations(_R().visit(ast.Module(body=imps + defs, type_ignores=[])))
        entry = next(d for d in mod.body if getattr(d, "name", None) == name)
        argnames = [p.arg for p in entry.args.posonlyargs + entry.args.args]
        defaults = [None] * (len(argnames) - len(entry.args.defaults)) + \
            [ast.unparse(d) for d in entry.args.defaults]
        sig = ", ".join(a_ if d is None else f"{a_}={d}" for a_, d in zip(argnames, defaults))
        what = ROLE_DOC.get(role, f"{role[1]} for {role[0]}")
        emp = r["test"].get("empty_outputs") or []
        what = what.replace("{empty}", f" ({' or '.join(emp)} if there is none)" if emp else "")
        header = (f"# --- mined skill {name}: role {role[0]}/{role[1]}; written {r['count']}x "
                  f"by the model; held-out {r['test']['held_correct']}/{r['test']['held_n']}, "
                  f"large {r['test']['large_correct']}/{r['test']['large_n']} "
                  f"(max {r['test']['large_max_s']:.2f}s)")
        lib_parts.append(header + "\n" + ast.unparse(mod) + f"\n{name} = _deep({name})")
        exported.append(name)
        doc_lines.append((f"{name}({sig})", f"returns {what}"))

    width = max((len(a_) for a_, _ in doc_lines), default=0)
    doc = ("# Functions mined from your own earlier correct solutions, already imported (tested on\n"
           "# held-out problems); use them instead of re-writing these algorithms.\n") + \
        "".join(f"# {a_:<{width}}  # {b}\n" for a_, b in doc_lines)
    lib = (f'"""T2 mined skill library {a.version}: generated by mine.py from the model\'s own\n'
           f"correct code on the training pools ({time.strftime('%Y-%m-%d')}). Do not edit.\"\"\"\n"
           f"__all__ = {exported!r}\n" + HARDEN + "\n\n" + "\n\n\n".join(lib_parts) + "\n")
    (HERE / f"t2_mined_{a.version}.py").write_text(lib)
    (OUT / f"mined_{a.version}_doc.txt").write_text(doc)
    log = {"version": a.version, "mine_problems": n_prob, "mine_correct": n_correct,
           "candidates": len(cands), "rejects": dict(rejects), "groups": len(groups),
           "mappable": len(mappable), "tested": results,
           "kept": [{"role": list(role), "entry": r["entry"], "count": r["count"],
                     "test": r["test"]} for role, r in kept],
           "groups_detail": [{k: v for k, v in r.items() if k != "test"} for r in
                             sorted(reps, key=lambda r: -r["count"])],
           "seconds": time.time() - t_start}
    (OUT / f"mining_log_{a.version}.json").write_text(json.dumps(log, indent=1, default=str))
    print(doc)
    print(f"[emit] {HERE / f't2_mined_{a.version}.py'}: {len(exported)} skills: {exported}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
