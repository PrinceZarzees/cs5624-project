"""Shared pieces of the gh3 HDA track (T5): task statements, the program
contract, running a model-written program on gh3 records inside the
no-NetworkX sandbox, and scoring with the gh3 scorer.

A "program" is Python source that defines

    def solve(adj, nodes, edge_list, params): ...

and returns a list of node ids (list answers), an int (count answers) or a
bool (yes/no answers).  The harness turns the return value into answer text
with the same rules as the sandbox's save_answer helper, then scores it with
graphharness.evaluate_answer.score_response (the scorer every gh3 run uses).
"""
from __future__ import annotations

import json
import random
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from graphharness.evaluate_answer import score_response
from graphharness.sandbox import PythonSandbox, SandboxLimits
from graphharness.tasks import TASKS

REPO = Path(__file__).resolve().parents[3]
SEEN = ["shortest_path", "connected_components", "cycle_detection", "diameter", "max_clique"]
UNSEEN = ["reachability", "common_neighbors", "triangle_counting", "node_degree",
          "edge_existence", "edge_count", "disconnected_nodes", "max_independent_set",
          "min_vertex_cover", "hamiltonian_path"]
DEV_SPLITS = ["val", "val_medium", "gh3_dev_large"]
TRAIN_SPLITS = ["gh3_train_big", "gh3_train_medium", "train"]
ALLOWED_DEV_TRAIN = set(DEV_SPLITS) | set(TRAIN_SPLITS)

import os
import threading

# At most this many sandboxes run at once (one CPU each, so timings stay honest).
SANDBOX_SLOTS = threading.BoundedSemaphore(int(os.environ.get("HDA_SANDBOX_SLOTS",
                                                              max(1, len(os.sched_getaffinity(0)) - 1))))

# Same per-call limits as the code-tier harnesses (t2_solvers: 30 s, 2 GiB).
TIME_LIMIT_S = 30.0
MEMORY_MB = 2048


def data_dir(split: str) -> Path:
    """Same mapping as scripts/gh3/splits.sh gh3_data_dir."""
    if split.startswith("gh3_"):
        return REPO / "data" / "gh3"
    if split in ("test_small_fresh", "disconnected120"):
        return REPO / "data_final"
    if split in ("grapharena_easy", "grapharena_hard", "graphqa_test"):
        return REPO / "data" / "bench"
    return REPO / "data"


def load_records(split: str, tasks=None) -> list[dict]:
    path = data_dir(split) / f"{split}.jsonl"
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                if tasks is None or r["task"] in tasks:
                    out.append(r)
    return out


# --------------------------------------------------------------------------
# statements (built from the task definitions in graphharness.tasks only)
# --------------------------------------------------------------------------

def _example_params(task: str) -> dict:
    """Parameter keys of a task, taken from its own make_params on a small
    random graph built here (no data file is read)."""
    import networkx as nx
    rng = random.Random(0)
    for seed in range(50):
        G = nx.connected_watts_strogatz_graph(12, 4, 0.3, seed=seed)
        try:
            return TASKS[task].make_params(G, rng)
        except Exception:
            continue
    return {}


def statement(task: str) -> str:
    """The task question with symbolic parameters, plus the params schema."""
    p = _example_params(task)
    sym = {k: f"params['{k}']" for k in p}
    q = TASKS[task].question(sym)
    kind = TASKS[task].answer_kind
    ret = {"nodes": "a Python list of node ids (use [] for an empty answer)",
           "number": "a Python int",
           "boolean": "a Python bool (True for yes, False for no)"}.get(kind, "a value")
    if p:
        keys = ", ".join(f"params['{k}'] (a node id)" for k in p)
        ps = f"Inputs: {keys}."
    else:
        ps = "Inputs: none (params is an empty dict)."
    return f"{q}\n{ps}\nsolve(...) must return {ret}."


CONTRACT = """\
Write ONE Python 3 program (standard library only) that defines

    def solve(adj, nodes, edge_list, params):
        ...
        return answer

  adj       : dict node -> list of neighbour nodes. The graph is undirected and simple
              (no self-loops, no duplicate edges); every edge appears in both lists.
  nodes     : list of all node ids (hashable labels, usually ints; NOT 0..n-1, not sorted).
  edge_list : list of (u, v) tuples, each undirected edge once.
  params    : dict with the task inputs described in the statement.

Hidden test graphs have 4 to 2000 nodes (sparse and dense random graphs, trees,
small-world and scale-free graphs; some graphs are disconnected unless the
statement says otherwise). Limits per graph: 30 s wall time, 2 GiB memory, pure
Python (CPython, no numpy, NO networkx or other graph library, no files, no network).
An answer counts only if it is valid AND optimal/exact where the statement asks
for a largest/smallest/shortest object. Any valid answer is fine when several exist.

Rules:
- Put everything (imports, helpers, solve) in one ```python block. Only definitions and
  imports at top level: no input(), no printing, no test code at top level.
- Do not modify adj, nodes, edge_list or params in place.
- Avoid deep recursion (a path of 2000 nodes breaks Python's recursion limit): use
  explicit stacks / BFS.
- For hard (NP-hard) search problems, use exact search with good pruning and a time
  check (stop at about 20 s) that still returns the best valid answer found.
"""


# --------------------------------------------------------------------------
# running programs
# --------------------------------------------------------------------------

_ANSWER_TEXT = r'''
def _hda_answer_text(value):
    if isinstance(value, bool):
        return "yes" if value else "no"
    if value is None:
        return "[]"
    if isinstance(value, (int, float, str)):
        return str(value)
    if isinstance(value, dict):
        return str(value)
    try:
        items = list(value)
    except TypeError:
        return str(value)
    return "[" + ", ".join(str(_x) for _x in items) + "]"
'''

_MARK = "__HDA_RESULT__"

# Per-job driver. All jobs of a batch run in ONE sandbox process (one network
# namespace), because creating many namespaces quickly stalls for ~10 s at a
# time on the cluster nodes, which would show up as fake timeouts.  Each job
# gets its own wall-clock limit via SIGALRM; a crash ends the batch and the
# host restarts it after the crashed job.
_DRIVER_HEAD = r'''
import json as _hj, time as _ht, sys as _hs, signal as _hsg, os as _hos, traceback as _htb
_hs.setrecursionlimit(10000)
class _HTimeout(BaseException):
    pass
def _halarm(_s, _f):
    raise _HTimeout()
_hsg.signal(_hsg.SIGALRM, _halarm)
_HOUT = _hs.stdout
_HNULL = open(_hos.devnull, "w")
def _hemit(_d):
    _HOUT.write("\n__HDA_RESULT__" + _hj.dumps(_d) + "\n")
    _HOUT.flush()
'''

_DRIVER_LOOP = r'''
_hns = {"__name__": "hda_program"}
_hload_err = None
_hs.stdout = _HNULL
try:
    exec(compile(_HSRC, "program.py", "exec"), _hns)
except BaseException as _he:
    _hload_err = (type(_he).__name__ + ": " + str(_he))[:300]
    _hload_tr = _htb.format_exc()[-1200:]
_hs.stdout = _HOUT
with open("batch.json", "r", encoding="utf-8") as _hf:
    _hjobs = _hj.load(_hf)
def _hcopy():
    return ({_k: list(_v) for _k, _v in adj.items()}, list(nodes),
            [tuple(_e) for _e in edge_list], dict(params))
for _hi, _hjob in enumerate(_hjobs):
    _hg = _hjob["graph"]
    adj = {_v: [] for _v in _hg["nodes"]}
    for _e in _hg["edges"]:
        adj.setdefault(_e[0], []).append(_e[1])
        adj.setdefault(_e[1], []).append(_e[0])
    edge_list = [tuple(_e[:2]) for _e in _hg["edges"]]
    nodes = list(adj)
    params = _hjob.get("params") or {}
    _HSEED = _hjob.get("seed", 0)
    if _hload_err:
        _hemit({"i": _hi, "status": "error", "error": _hload_err, "trace": _hload_tr})
        continue
    _hphase = "solve"
    _hout = None
    _hs.stdout = _HNULL
    _hsg.setitimer(_hsg.ITIMER_REAL, _HLIM)
    try:
__BODY__
        _hout["status"] = "ok"
    except _HTimeout:
        _hout = {"status": "timeout", "error": "timeout", "phase": _hphase}
    except MemoryError:
        _hout = {"status": "memory", "error": "MemoryError", "phase": _hphase}
    except BaseException as _he:
        _hout = {"status": "error", "error": (type(_he).__name__ + ": " + str(_he))[:300],
                 "trace": _htb.format_exc()[-1200:], "phase": _hphase}
    finally:
        _hsg.setitimer(_hsg.ITIMER_REAL, 0)
        _hs.stdout = _HOUT
    _hout["i"] = _hi
    _hemit(_hout)
'''

# Body: run solve once, return the answer text and the in-process solve time.
SOLVE_BODY = """
_ht0 = _ht.perf_counter()
_hres = _hns["solve"](*_hcopy())
_hout = {"text": _hda_answer_text(_hres), "t": _ht.perf_counter() - _ht0}
"""


def _driver(program: str, body: str, per_job_s: float) -> str:
    ind = "\n".join("        " + ln for ln in body.strip("\n").splitlines())
    return (_DRIVER_HEAD + _ANSWER_TEXT + f"_HLIM = {float(per_job_s)!r}\n"
            + f"_HSRC = {program!r}\n" + _DRIVER_LOOP.replace("__BODY__", ind))


def _parse_lines(stdout: str) -> dict[int, dict]:
    out = {}
    for ln in (stdout or "").splitlines():
        if ln.startswith(_MARK):
            try:
                d = json.loads(ln[len(_MARK):])
                out[int(d["i"])] = d
            except Exception:
                pass
    return out


def run_batch(program: str, jobs: list[dict], body: str = SOLVE_BODY,
              per_job_s: float = TIME_LIMIT_S) -> list[dict]:
    """Run `body` for every job ({graph, params, seed}) in as few sandbox
    processes as possible. Returns one dict per job with status ok/timeout/
    memory/error (+ the body's fields)."""
    results: list[dict | None] = [None] * len(jobs)
    start = 0
    empty = {"graph": {"directed": False, "nodes": [], "edges": []}, "params": {}}
    while start < len(jobs):
        chunk = jobs[start:]
        budget = per_job_s * len(chunk) + 20
        limits = SandboxLimits(timeout_s=budget, cpu_seconds=int(budget) + 5,
                               memory_mb=MEMORY_MB, max_output_bytes=8_000_000)
        with SANDBOX_SLOTS:
            with PythonSandbox(empty, limits=limits, block_networkx=True) as sb:
                (sb.workdir / "batch.json").write_text(
                    json.dumps([{"graph": j["graph"], "params": j.get("params") or {},
                                 "seed": j.get("seed", 0)} for j in chunk]), encoding="utf-8")
                res = sb.run(_driver(program, body, per_job_s))
        got = _parse_lines(res.stdout)
        k = None
        for j in range(len(chunk)):
            if j in got:
                results[start + j] = got[j]
            elif k is None:
                k = j
        if k is None:
            break
        for j in range(k + 1, len(chunk)):   # anything after the crash point is redone
            results[start + j] = None
        err = (res.stderr or "").strip()
        last = err.splitlines()[-1][:300] if err else f"process died (exit code {res.returncode})"
        if res.timed_out:
            st = "timeout"
        elif "MemoryError" in err or res.returncode in (-9, 137):
            st = "memory"
        else:
            st = "error"
        results[start + k] = {"status": st, "error": "timeout" if st == "timeout" else last,
                              "trace": err[-1200:], "crashed_process": True}
        start = start + k + 1
    return results  # type: ignore[return-value]


def _chunks(seq, n):
    return [seq[i:i + n] for i in range(0, len(seq), n)]


def run_jobs_parallel(program, jobs, body=SOLVE_BODY, per_job_s=TIME_LIMIT_S,
                      workers: int = 8, chunk: int = 20) -> list[dict]:
    parts = _chunks(list(jobs), chunk)
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        outs = list(ex.map(lambda c: run_batch(program, c, body, per_job_s), parts))
    return [d for o in outs for d in o]


def score_program(program: str, records: list[dict], workers: int = 8,
                  timeout_s: float = TIME_LIMIT_S) -> list[dict]:
    """Run the program on every record and score it. Returns one row per record."""
    # spread work evenly over the workers, but keep batches small enough that
    # a crash or a slow program does not serialise everything
    chunk = max(1, min(20, -(-len(records) // max(1, workers))))
    outs = run_jobs_parallel(program, records, SOLVE_BODY, timeout_s, workers, chunk)
    rows = []
    for r, d in zip(records, outs):
        text = d.get("text") if d["status"] == "ok" else None
        s = score_response(r, text)
        rows.append({"id": r["id"], "task": r["task"], "n_nodes": len(r["graph"]["nodes"]),
                     "n_edges": len(r["graph"]["edges"]), "status": d["status"],
                     "correct": bool(s["correct"]), "feasible": bool(s["feasible"]),
                     "note": s.get("note", "") if d["status"] == "ok" else d.get("error", d["status"]),
                     "trace": d.get("trace", ""), "t": d.get("t"),
                     "text": (text or "")[:400]})
    return rows


def summarize_rows(rows: list[dict]) -> dict:
    n = len(rows)
    c = sum(r["correct"] for r in rows)
    ts = [r["t"] for r in rows if r.get("t") is not None]
    st: dict[str, int] = {}
    for r in rows:
        st[r["status"]] = st.get(r["status"], 0) + 1
    return {"n": n, "correct": c, "acc": (c / n if n else 0.0), "status": st,
            "mean_t": (sum(ts) / len(ts) if ts else None), "max_t": (max(ts) if ts else None)}


# --------------------------------------------------------------------------
# generic graphs built by the harness (no labels): timing probes and the
# graphs used for statement-only self-tests
# --------------------------------------------------------------------------

def _relabel(n: int, edges, rng) -> dict:
    ids = rng.sample(range(10 * n + 10), n)
    return {"directed": False, "nodes": ids, "edges": [[ids[u], ids[v]] for u, v in edges]}


def _connected_edges(n, extra, rng):
    edges = set()
    for v in range(1, n):
        u = rng.randrange(v)
        edges.add((u, v))
    tries = 0
    while len(edges) < n - 1 + extra and tries < 50 * (extra + 1):
        a, b = rng.randrange(n), rng.randrange(n)
        tries += 1
        if a != b and (a, b) not in edges and (b, a) not in edges:
            edges.add((a, b))
    return sorted(edges)


def _er_edges(n, p, rng):
    return [(u, v) for u in range(n) for v in range(u + 1, n) if rng.random() < p]


def small_graph(rng: random.Random) -> dict:
    """A random small graph (2-9 nodes) from a mix of generic families."""
    n = rng.randint(2, 9)
    fam = rng.choice(["er_sparse", "er_mid", "er_dense", "tree", "path", "cycle",
                      "star", "complete", "empty", "two_parts", "tree_plus"])
    if fam == "er_sparse":
        e = _er_edges(n, 0.2, rng)
    elif fam == "er_mid":
        e = _er_edges(n, 0.45, rng)
    elif fam == "er_dense":
        e = _er_edges(n, 0.8, rng)
    elif fam == "tree":
        e = _connected_edges(n, 0, rng)
    elif fam == "tree_plus":
        e = _connected_edges(n, rng.randint(1, 3), rng)
    elif fam == "path":
        e = [(i, i + 1) for i in range(n - 1)]
    elif fam == "cycle":
        e = [(i, (i + 1) % n) for i in range(n)] if n >= 3 else [(0, 1)]
    elif fam == "star":
        e = [(0, i) for i in range(1, n)]
    elif fam == "complete":
        e = [(u, v) for u in range(n) for v in range(u + 1, n)]
    elif fam == "empty":
        e = []
    else:  # two disjoint parts
        k = max(1, n // 2)
        e = _er_edges(k, 0.6, rng) + [(u + k, v + k) for u, v in _er_edges(n - k, 0.6, rng)]
    g = _relabel(n, e, rng)
    g["family"] = fam
    return g


def probe_graphs(seed: int = 7) -> list[dict]:
    """Large unlabelled graphs for timing feedback (connected, so every task's
    inputs can be built). Sizes match the dev/test range (up to 2000 nodes)."""
    rng = random.Random(seed)
    out = []
    for n, extra, fam in [(1000, 1500, "sparse_1000"), (2000, 0, "tree_2000"),
                          (2000, 2000, "sparse_2000"), (300, 4000, "dense_300")]:
        g = _relabel(n, _connected_edges(n, extra, rng), rng)
        g["family"] = fam
        out.append(g)
    return out


def task_params_for(task: str, graph: dict, seed: int = 0) -> dict | None:
    """Inputs for a harness-built graph from the task's own make_params
    (used only for timing probes)."""
    from graphharness.generators import graph_from_json
    try:
        return TASKS[task].make_params(graph_from_json(graph), random.Random(seed))
    except Exception:
        return None


def check_split_allowed(split: str) -> None:
    if split not in ALLOWED_DEV_TRAIN:
        raise SystemExit(f"split {split!r} is not a train/dev split; T5 development may not use it")
