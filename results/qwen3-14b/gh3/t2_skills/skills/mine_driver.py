"""Run one mined candidate on many graphs (child process of mine.py).

    python -I mine_driver.py spec.json out.json

spec = {"code": library code, "func": name, "args": [role, ...],
        "timeout_s": float, "problems": [{"id", "nodes", "edges", "params"}]}
Roles: adj, source, target, nodes, edges, n.  For every problem the output is
written as a JSON-safe value (sets -> {"__set__": [...]}, dicts ->
{"__dict__": [[k, v], ...]}), with the run time and whether `adj` was mutated.
"""
import copy
import json
import signal
import sys
import time


class _Timeout(Exception):
    pass


def _alarm(signum, frame):
    raise _Timeout()


def safe(x, depth=0):
    if depth > 4:
        return repr(x)[:200]
    if isinstance(x, bool) or x is None or isinstance(x, (int, float, str)):
        return x
    if isinstance(x, (set, frozenset)):
        return {"__set__": [safe(v, depth + 1) for v in x]}
    if isinstance(x, dict):
        return {"__dict__": [[safe(k, depth + 1), safe(v, depth + 1)] for k, v in x.items()]}
    if isinstance(x, (list, tuple)):
        return [safe(v, depth + 1) for v in x]
    try:
        return [safe(v, depth + 1) for v in list(x)]
    except Exception:
        return repr(x)[:200]


def main():
    spec = json.load(open(sys.argv[1]))
    signal.signal(signal.SIGALRM, _alarm)
    results = []
    for p in spec["problems"]:
        adj = {v: [] for v in p["nodes"]}
        for u, v in p["edges"]:
            adj[u].append(v)
            adj[v].append(u)
        before = copy.deepcopy(adj)
        edge_list = [tuple(e) for e in p["edges"]]
        nodes = list(adj)
        roles = {"adj": adj, "nodes": nodes, "edges": edge_list, "n": len(nodes),
                 "source": p["params"].get("source"), "target": p["params"].get("target")}
        ns = {"__name__": "mined_test"}
        res = {"id": p["id"]}
        t0 = time.perf_counter()
        try:
            exec(compile(spec["code"], "mined_lib.py", "exec"), ns)
            args = [roles[r] for r in spec["args"]]
            signal.setitimer(signal.ITIMER_REAL, spec["timeout_s"])
            try:
                out = ns[spec["func"]](*args)
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
            res["out"] = safe(out)
            res["status"] = "ok"
        except _Timeout:
            res["status"] = "timeout"
        except RecursionError:
            res["status"] = "error"
            res["error"] = "RecursionError"
        except Exception as e:  # model code may raise anything
            res["status"] = "error"
            res["error"] = f"{type(e).__name__}: {e}"[:300]
        res["time_s"] = time.perf_counter() - t0
        res["mutated"] = adj != before
        results.append(res)
    json.dump(results, open(sys.argv[2], "w"))


if __name__ == "__main__":
    main()
