"""Build matched-scale hypergraph reasoning splits from LLM4Hypergraph.

Uses ``dhg`` and ``external/LLM4Hypergraph`` (``HyperGraph``) to generate
hypergraphs across small (6-25 nodes), medium (30-80 nodes), and large
(100-300 nodes) splits in the exact JSONL/manifest schema expected by
``graphharness``.

Usage:
    ./.venv_hypergraph/bin/python scripts/build_hypergraph_data.py
    ./.venv_hypergraph/bin/python scripts/build_hypergraph_data.py --splits train_small val_small
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import random
import sys
import time
import zlib
from pathlib import Path

import dhg
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
LLM4HG_DIR = REPO_ROOT / "external" / "LLM4Hypergraph"
if str(LLM4HG_DIR) not in sys.path:
    sys.path.insert(0, str(LLM4HG_DIR))

from hyper_graph import HyperGraph  # noqa: E402

from graphharness.data_loader import save_jsonl  # noqa: E402
from graphharness.hypergraph_tasks import (  # noqa: E402
    HYPERGRAPH_TASKS,
    are_hypergraphs_isomorphic,
    hypergraph_components,
    hypergraph_neighbors,
    hypergraph_shortest_path_length,
)
from graphharness.tasks import as_json_value, get_task  # noqa: E402

DEFAULT_CONFIG = REPO_ROOT / "configs" / "hypergraph_splits.json"
DEFAULT_OUT = REPO_ROOT / "data" / "hypergraph"
DEDUP_MAX_NODES = 15


def split_rng(seed: int, split: str, task: str) -> random.Random:
    return random.Random(seed * 1_000_003 + zlib.crc32(f"{split}/{task}".encode()))


def _node_name(idx: int) -> str:
    return f"v{idx}"


def _edge_name(idx: int) -> str:
    return f"e{idx}"


def _node_idx(name: str) -> int:
    return int(name[1:])


def _clique_edges(hyperedges: list[list[str]]) -> list[list[str]]:
    pairs: set[tuple[str, str]] = set()
    for edge in hyperedges:
        for u, v in itertools.combinations(edge, 2):
            a, b = (u, v) if _node_idx(u) <= _node_idx(v) else (v, u)
            pairs.add((a, b))
    return [[a, b] for a, b in sorted(pairs, key=lambda p: (_node_idx(p[0]), _node_idx(p[1])))]


def _hg_to_json(n_nodes: int, raw_edges: list[tuple[int, ...] | list[int]],
                rng: random.Random | None = None) -> dict:
    nodes = [_node_name(i) for i in range(n_nodes)]
    edges_norm: list[list[str]] = []
    for e in raw_edges:
        uniq = sorted({int(v) for v in e})
        if len(uniq) >= 2:
            edges_norm.append([_node_name(v) for v in uniq])
    if rng is not None:
        rng.shuffle(edges_norm)
    names = [_edge_name(i) for i in range(len(edges_norm))]
    return {
        "directed": False,
        "nodes": nodes,
        "edges": _clique_edges(edges_norm),
        "hyperedges": edges_norm,
        "hyperedge_names": names,
    }


def _generate_dhg_hypergraph(
    n: int,
    m: int,
    rng: random.Random,
    require_high_order: bool = False,
) -> tuple[HyperGraph, list[list[int]]]:
    """Generate a hypergraph using LLM4Hypergraph's ``hypergraph_high`` distribution."""
    prob_k_list = [2 ** (-k) for k in range(max(1, n - 1))]
    for _ in range(25):
        seed_val = rng.randrange(2**31)
        py_state = random.getstate()
        np_state = np.random.get_state()
        try:
            random.seed(seed_val)
            np.random.seed(seed_val)
            g = dhg.random.hypergraph_Gnm(
                num_v=int(n),
                num_e=int(m),
                method="custom",
                prob_k_list=prob_k_list,
            )
        finally:
            random.setstate(py_state)
            np.random.set_state(np_state)
        raw_edges = [sorted(int(v) for v in e) for e in g.e[0] if len(e) >= 2]
        if not raw_edges:
            continue
        if require_high_order and not any(len(e) >= 3 for e in raw_edges):
            # Upgrade one random edge to size 3 when needed by high-order tasks.
            if n >= 3:
                extra = rng.choice([v for v in range(n) if v not in raw_edges[0]])
                cand = sorted(set(raw_edges[0]) | {extra})
                if cand not in raw_edges:
                    raw_edges[0] = cand
        return HyperGraph(list(range(n)), raw_edges), raw_edges
    raise RuntimeError(f"failed to generate hypergraph with n={n}, m={m}")


def _generate_disconnected_hypergraph(n: int, rng: random.Random) -> tuple[HyperGraph, list[list[int]]]:
    """Build a hypergraph with 2-3 balanced disconnected components."""
    n_comps = 2 if n < 18 else rng.choice([2, 3])
    min_sz = max(3, n // (n_comps * 2))
    rest = n - min_sz * n_comps
    cuts = sorted(rng.randint(0, rest) for _ in range(n_comps - 1))
    sizes = [min_sz + b - a for a, b in zip([0] + cuts, cuts + [rest])]
    all_edges: list[list[int]] = []
    offset = 0
    for sz in sizes:
        m_part = max(2, rng.randint(max(2, int(sz * 0.5)), max(2, int(sz * 1.1))))
        _, part_edges = _generate_dhg_hypergraph(sz, m_part, rng)
        for e in part_edges:
            all_edges.append([v + offset for v in e])
        offset += sz
    return HyperGraph(list(range(n)), all_edges), all_edges


def _shuffle_hypergraph_nodes(n: int, raw_edges: list[list[int]], rng: random.Random) -> list[list[int]]:
    perm = list(range(n))
    rng.shuffle(perm)
    out = [sorted(perm[v] for v in e) for e in raw_edges]
    rng.shuffle(out)
    return out


def _sample_non_isomorphic_edges(n: int, raw_edges: list[list[int]], rng: random.Random) -> list[list[int]]:
    """Sample a hypergraph with the same edge-degree multiset that is non-isomorphic."""
    edge_degrees = [len(e) for e in raw_edges]
    hg1 = _hg_to_json(n, raw_edges)
    for _ in range(60):
        seen_e: set[tuple[int, ...]] = set()
        cand: list[list[int]] = []
        ok = True
        for k in edge_degrees:
            placed = False
            for _ in range(50):
                e = tuple(sorted(rng.sample(range(n), k)))
                if e not in seen_e:
                    seen_e.add(e)
                    cand.append(list(e))
                    placed = True
                    break
            if not placed:
                ok = False
                break
        if not ok:
            continue
        hg2 = _hg_to_json(n, cand)
        if not are_hypergraphs_isomorphic(hg1, hg2):
            return cand
    # Fallback: perturb one edge size so isomorphism is guaranteed False.
    cand = [list(e) for e in raw_edges]
    for idx, e in enumerate(cand):
        if len(e) + 1 <= n:
            cand[idx] = sorted(set(e) | {next(v for v in range(n) if v not in e)})
            break
        elif len(e) >= 3:
            cand[idx] = e[:-1]
            break
    return cand


def _has_edge_inclusion(raw_edges: list[list[int]]) -> bool:
    sets = [set(e) for e in raw_edges]
    for i in range(len(sets)):
        for j in range(len(sets)):
            if i != j and sets[i] <= sets[j]:
                return True
    return False


def _ensure_no_edge_inclusion(n: int, raw_edges: list[list[int]], rng: random.Random) -> list[list[int]]:
    sets = [set(e) for e in raw_edges]
    kept = []
    for i, s in enumerate(sets):
        if any(i != j and s <= sets[j] for j in range(len(sets))):
            continue
        kept.append(sorted(s))
    # Top up to at least 2 non-inclusive edges if needed
    tries = 0
    while len(kept) < 2 and tries < 100:
        tries += 1
        k = rng.randint(2, min(4, n))
        s = set(rng.sample(range(n), k))
        if any(s <= set(e) or set(e) <= s for e in kept):
            continue
        kept.append(sorted(s))
    return kept


def _ensure_edge_inclusion(n: int, raw_edges: list[list[int]], rng: random.Random) -> list[list[int]]:
    if _has_edge_inclusion(raw_edges):
        return raw_edges
    edges = [list(e) for e in raw_edges]
    big = [e for e in edges if len(e) >= 3]
    if not big and n >= 3:
        extra = rng.choice([v for v in range(n) if v not in edges[0]])
        edges[0] = sorted(set(edges[0]) | {extra})
        big = [edges[0]]
    target = rng.choice(big)
    sub = sorted(rng.sample(target, rng.randint(2, len(target) - 1)))
    if sub not in edges:
        edges.append(sub)
    return edges


def make_record(task_name: str, split: str, index: int, n: int, rng: random.Random) -> dict:
    task = get_task(task_name)
    m = rng.randint(max(3, int(n * 0.45)), max(4, int(n * 1.15)))
    need_high = task_name in {
        "hg_vertexset_connection",
        "hg_vertexset_in_hyperedge",
        "hg_hyperedge_in_hyperedge",
    }

    if task_name == "hg_reachability":
        want_pos = rng.random() < 0.5
        if want_pos:
            hg_obj, raw_edges = _generate_dhg_hypergraph(n, m, rng)
            hg_json = _hg_to_json(n, raw_edges, rng)
            comps = [c for c in hypergraph_components(hg_json) if len(c) >= 2]
            comp = rng.choices(comps, weights=[len(c) for c in comps])[0]
            s, t = rng.sample(comp, 2)
        else:
            hg_obj, raw_edges = _generate_disconnected_hypergraph(n, rng)
            hg_json = _hg_to_json(n, raw_edges, rng)
            comps = hypergraph_components(hg_json)
            ca, cb = rng.sample(comps, 2)
            s, t = rng.choice(ca), rng.choice(cb)
        params = {"source": s, "target": t}
        dist = hypergraph_shortest_path_length(hg_json, s, t)
        assert (dist != -1) == hg_obj.has_path(_node_idx(s), _node_idx(t))
        answer = {"exists": dist != -1}

    elif task_name == "hg_hyperedge_in_hyperedge":
        want_pos = rng.random() < 0.5
        _, raw_edges = _generate_dhg_hypergraph(n, m, rng, require_high_order=True)
        if want_pos:
            raw_edges = _ensure_edge_inclusion(n, raw_edges, rng)
        else:
            raw_edges = _ensure_no_edge_inclusion(n, raw_edges, rng)
        hg_json = _hg_to_json(n, raw_edges, rng)
        params = {}
        answer = {"exists": _has_edge_inclusion(raw_edges)}

    elif task_name == "hg_isomorphism":
        _, raw_edges = _generate_dhg_hypergraph(n, m, rng)
        hg1 = _hg_to_json(n, raw_edges, rng)
        if rng.random() < 0.5:
            raw2 = _shuffle_hypergraph_nodes(n, raw_edges, rng)
            iso = True
        else:
            raw2 = _sample_non_isomorphic_edges(n, raw_edges, rng)
            iso = False
        hg2 = _hg_to_json(n, raw2, rng)
        assert are_hypergraphs_isomorphic(hg1, hg2) == iso
        sizes = [len(e) for e in hg1["hyperedges"]]
        return {
            "id": f"{task_name}/{split}/{index:05d}",
            "source": "llm4hypergraph",
            "task": task_name,
            "split": split,
            "graph": hg1,
            "graphs": [hg1, hg2],
            "graph_labels": ["H", "G"],
            "params": {},
            "question": task.question({}),
            "answer": {"exists": iso},
            "meta": {
                "n_nodes": n,
                "n_edges": len(hg1["edges"]),
                "n_hyperedges": len(hg1["hyperedges"]),
                "min_hyperedge_size": min(sizes),
                "max_hyperedge_size": max(sizes),
                "mean_hyperedge_size": round(sum(sizes) / len(sizes), 3),
                "task_kind": task.kind,
                "algorithm": "hypergraph_high",
            },
        }

    else:
        hg_obj, raw_edges = _generate_dhg_hypergraph(n, m, rng, require_high_order=need_high)
        hg_json = _hg_to_json(n, raw_edges, rng)
        nodes = hg_json["nodes"]
        hyperedges = hg_json["hyperedges"]
        enames = hg_json["hyperedge_names"]

        if task_name == "hg_hyperedge_count":
            params = {}
            answer = {"count": len(hyperedges)}

        elif task_name == "hg_vertex_count":
            params = {}
            answer = {"count": len(nodes)}

        elif task_name == "hg_vertex_degree":
            active = [v for v in nodes if any(v in e for e in hyperedges)]
            v = rng.choice(active) if (active and rng.random() < 0.85) else rng.choice(nodes)
            params = {"vertex": v}
            deg = sum(1 for e in hyperedges if v in e)
            assert deg == len(hg_obj.edges(_node_idx(v)))
            answer = {"degree": deg}

        elif task_name == "hg_vertex_connection":
            want_pos = rng.random() < 0.5
            found = None
            if want_pos:
                e = rng.choice(hyperedges)
                u, v = rng.sample(e, 2)
                found = (u, v)
            else:
                for _ in range(100):
                    u, v = rng.sample(nodes, 2)
                    if not any(u in e and v in e for e in hyperedges):
                        found = (u, v)
                        break
                if found is None:
                    u, v = rng.sample(nodes, 2)
                    found = (u, v)
            u, v = found
            params = {"vertex1": u, "vertex2": v}
            answer = {"exists": any(u in e and v in e for e in hyperedges)}

        elif task_name == "hg_connected_vertices":
            active = [v for v in nodes if any(v in e for e in hyperedges)]
            v = rng.choice(active) if (active and rng.random() < 0.85) else rng.choice(nodes)
            params = {"vertex": v}
            nbrs = hypergraph_neighbors(hg_json, v)
            assert sorted(hg_obj.neighbor(_node_idx(v))) == sorted(_node_idx(x) for x in nbrs)
            answer = {"nodes": nbrs}

        elif task_name == "hg_disconnected_vertices":
            active = [v for v in nodes if any(v in e for e in hyperedges)]
            v = rng.choice(active) if (active and rng.random() < 0.85) else rng.choice(nodes)
            params = {"vertex": v}
            nbrs = set(hypergraph_neighbors(hg_json, v))
            disconn = [x for x in nodes if x != v and x not in nbrs]
            answer = {"nodes": disconn}

        elif task_name == "hg_shortest_path":
            comps = [c for c in hypergraph_components(hg_json) if len(c) >= 2]
            comp = rng.choices(comps, weights=[len(c) for c in comps])[0]
            # Prefer non-adjacent pairs (~70%) so shortest path tests multi-hop traversal
            s, t = rng.sample(comp, 2)
            if rng.random() < 0.7:
                for _ in range(20):
                    a, b = rng.sample(comp, 2)
                    if not any(a in e and b in e for e in hyperedges):
                        s, t = a, b
                        break
            params = {"source": s, "target": t}
            dist = hypergraph_shortest_path_length(hg_json, s, t)
            dhg_path = hg_obj.short_path(_node_idx(s), _node_idx(t))
            assert dist == (len(dhg_path) - 1 if dhg_path is not None else -1)
            answer = {"length": dist}

        elif task_name == "hg_hyperedge_degree":
            idx = rng.randrange(len(hyperedges))
            params = {"hyperedge": enames[idx]}
            answer = {"degree": len(hyperedges[idx])}

        elif task_name == "hg_vertexset_connection":
            # Follow LLM4Hypergraph VertexSetConnectionCheck positive/negative construction
            want_pos = rng.random() < 0.5
            s1, s2 = None, None
            if want_pos or len(hyperedges) < 2:
                big = [e for e in hyperedges if len(e) >= 3]
                sel = rng.choice(big or hyperedges)
                k1 = rng.randint(1, len(sel) - 1)
                s1 = rng.sample(sel, k1)
                rem = [v for v in sel if v not in s1]
                k2_min = 2 if (k1 == 1 and len(sel) > 2) else 1
                s2 = rng.sample(rem, rng.randint(min(k2_min, len(rem)), len(rem)))
            else:
                for _ in range(100):
                    e1, e2 = rng.sample(hyperedges, 2)
                    k1 = rng.randint(min(2, len(e1)), len(e1))
                    cand1 = rng.sample(e1, k1)
                    rem2 = [v for v in e2 if v not in cand1]
                    if not rem2:
                        continue
                    cand2 = rng.sample(rem2, rng.randint(1, len(rem2)))
                    if not any(set(cand1 + cand2) <= set(e) for e in hyperedges):
                        s1, s2 = cand1, cand2
                        break
                if s1 is None:
                    e1 = hyperedges[0]
                    s1 = [e1[0]]
                    s2 = [e1[1]]
            s1 = sorted(s1, key=_node_idx)
            s2 = sorted(s2, key=_node_idx)
            params = {"set1": s1, "set2": s2}
            answer = {"exists": any(set(s1) <= set(e) and set(s2) <= set(e) for e in hyperedges)}

        elif task_name == "hg_vertexset_in_hyperedge":
            want_pos = rng.random() < 0.5
            vs = None
            if want_pos:
                big = [e for e in hyperedges if len(e) >= 3]
                sel = rng.choice(big or hyperedges)
                k = rng.randint(min(3, len(sel)), len(sel))
                vs = rng.sample(sel, k)
            else:
                for _ in range(100):
                    k = rng.randint(2, min(5, n))
                    cand = rng.sample(nodes, k)
                    if not any(set(cand) <= set(e) for e in hyperedges):
                        vs = cand
                        break
                if vs is None:
                    vs = rng.sample(nodes, min(3, n))
            vs = sorted(vs, key=_node_idx)
            params = {"vertex_set": vs}
            answer = {"exists": any(set(vs) <= set(e) for e in hyperedges)}

        elif task_name == "hg_shared_vertices":
            overlap_pairs = [
                (i, j)
                for i in range(len(hyperedges))
                for j in range(i + 1, len(hyperedges))
                if set(hyperedges[i]) & set(hyperedges[j])
            ]
            if overlap_pairs and rng.random() < 0.6:
                i, j = rng.choice(overlap_pairs)
            else:
                i, j = rng.sample(range(len(hyperedges)), 2)
            if rng.random() < 0.5:
                i, j = j, i
            shared = sorted(set(hyperedges[i]) & set(hyperedges[j]), key=_node_idx)
            params = {"hyperedge1": enames[i], "hyperedge2": enames[j]}
            answer = {"nodes": shared}

        else:
            raise KeyError(f"unknown hypergraph task {task_name!r}")

    sizes = [len(e) for e in hg_json["hyperedges"]]
    return {
        "id": f"{task_name}/{split}/{index:05d}",
        "source": "llm4hypergraph",
        "task": task_name,
        "split": split,
        "graph": hg_json,
        "params": as_json_value(params),
        "question": task.question(params),
        "answer": as_json_value(answer),
        "meta": {
            "n_nodes": n,
            "n_edges": len(hg_json["edges"]),
            "n_hyperedges": len(hg_json["hyperedges"]),
            "min_hyperedge_size": min(sizes),
            "max_hyperedge_size": max(sizes),
            "mean_hyperedge_size": round(sum(sizes) / len(sizes), 3),
            "task_kind": task.kind,
            "algorithm": "hypergraph_high",
        },
    }


def _record_key(rec: dict) -> str:
    edges = sorted(tuple(e) for e in rec["graph"]["hyperedges"])
    return json.dumps([rec["task"], rec["graph"]["nodes"], edges, rec["params"]], default=str)


def build_split(split: str, spec: dict, seed: int, tasks: list[str], seen: set) -> list[dict]:
    lo, hi = spec["n_range"]
    out = []
    for task_name in tasks:
        rng = split_rng(seed, split, task_name)
        made, tries = 0, 0
        while made < spec["per_task"]:
            tries += 1
            if tries > spec["per_task"] * 50:
                raise RuntimeError(f"could not make enough unique problems for {split}/{task_name}")
            n = rng.randint(lo, hi)
            rec = make_record(task_name, split, made, n, rng)
            if n <= DEDUP_MAX_NODES:
                k = _record_key(rec)
                if k in seen:
                    continue
                seen.add(k)
            out.append(rec)
            made += 1
    return out


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--splits", nargs="*", help="only build these splits")
    ap.add_argument("--tasks", nargs="*", help="only build these tasks")
    args = ap.parse_args(argv)

    config = json.loads(Path(args.config).read_text(encoding="utf-8"))
    seed = config["seed"]
    tasks = args.tasks or config.get("tasks") or list(HYPERGRAPH_TASKS)
    split_names = args.splits or list(config["splits"])
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    seen: set = set()
    manifest = {"seed": seed, "tasks": tasks, "files": {}}
    for split in config["splits"]:
        spec = config["splits"][split]
        if split not in split_names and spec["n_range"][0] > DEDUP_MAX_NODES:
            continue
        t0 = time.perf_counter()
        records = build_split(split, spec, seed, tasks, seen)
        if split not in split_names:
            continue
        path = out_dir / f"{split}.jsonl"
        save_jsonl(records, path)
        counts = {t: sum(r["task"] == t for r in records) for t in tasks}
        sizes = [r["meta"]["n_nodes"] for r in records]
        manifest["files"][path.name] = {
            "n_range": spec["n_range"],
            "count": len(records),
            "per_task": counts,
            "min_nodes": min(sizes),
            "max_nodes": max(sizes),
            "sha256": sha256(path),
        }
        print(
            f"{split:<18} {len(records):>5} problems, nodes {min(sizes)}-{max(sizes)}, "
            f"{time.perf_counter() - t0:.1f}s -> {path}"
        )

    if not args.splits and not args.tasks:
        (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {out_dir / 'manifest.json'}")


if __name__ == "__main__":
    main()
