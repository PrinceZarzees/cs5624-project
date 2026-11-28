"""Diagnostic only: score frozen programs on FRESH random graphs built here
(networkx ER / BA / WS generators, own seeds) with ground truth from the gh3
task definitions. No data file is read, so this is safe for unseen tasks; it
is NOT a test split and is never used to choose or edit a program.

    python scripts/gh3/hda/sanity_synthetic.py <programs_dir> [--n-small 30] [--n-medium 10]
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hda_common as hc  # noqa: E402
from graphharness.tasks import TASKS, as_json_value  # noqa: E402


def make_graph(rng, n, task):
    fam = rng.choice(["er", "ba", "ws"])
    seed = rng.randrange(10 ** 9)
    if fam == "er":
        G = nx.gnm_random_graph(n, rng.randint(n - 1, 3 * n), seed=seed)
    elif fam == "ba":
        G = nx.barabasi_albert_graph(n, rng.randint(1, 3), seed=seed)
    else:
        G = nx.connected_watts_strogatz_graph(n, 4, 0.3, seed=seed)
    if task == "diameter" and not nx.is_connected(G):
        G = G.subgraph(max(nx.connected_components(G), key=len)).copy()
    ids = rng.sample(range(10 * n + 10), G.number_of_nodes())
    G = nx.relabel_nodes(G, dict(zip(G.nodes, ids)))
    return G, fam


def records_for(task, n_small, n_medium, seed=123):
    rng = random.Random(f"sanity:{task}:{seed}")
    big = (60, 80) if TASKS[task].kind == "NP" else (100, 300)
    out = []
    for i in range(n_small + n_medium):
        n = rng.randint(5, 50) if i < n_small else rng.randint(*big)
        G, fam = make_graph(rng, n, task)
        try:
            p = TASKS[task].make_params(G, rng)
            truth = TASKS[task].solve(G, p)
        except Exception:
            continue
        out.append({"id": f"{task}/sanity/{i:04d}", "task": task, "split": "sanity",
                    "graph": {"directed": False, "nodes": list(G.nodes), "edges": [list(e) for e in G.edges]},
                    "params": p, "answer": as_json_value(truth), "meta": {"family": fam}})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("programs_dir")
    ap.add_argument("--n-small", type=int, default=30)
    ap.add_argument("--n-medium", type=int, default=10)
    ap.add_argument("--out")
    ap.add_argument("--tasks", nargs="*")
    a = ap.parse_args()
    pdir = Path(a.programs_dir)
    res = {}
    for p in sorted(pdir.glob("*.py")):
        task = p.stem
        if task not in TASKS or (a.tasks and task not in a.tasks):
            continue
        recs = records_for(task, a.n_small, a.n_medium)
        rows = hc.score_program(p.read_text(), recs)
        sm = [r for r in rows if r["n_nodes"] <= 50]
        md = [r for r in rows if r["n_nodes"] > 50]
        res[task] = {"small": hc.summarize_rows(sm), "medium": hc.summarize_rows(md)}
        print(f"{task:<22} small {res[task]['small']['correct']}/{len(sm)}  medium {res[task]['medium']['correct']}/{len(md)}"
              f"  max t {max([r['t'] or 0 for r in rows]):.2f}s  {res[task]['medium']['status']}", flush=True)
    tag = "np" if a.tasks and all(TASKS[t].kind == "NP" for t in a.tasks) else "all" if not a.tasks else "p"
    out = Path(a.out) if a.out else hc.REPO / "results/qwen3-14b/gh3/t5_hda/scores" / pdir.name / f"sanity_synthetic_{tag}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
