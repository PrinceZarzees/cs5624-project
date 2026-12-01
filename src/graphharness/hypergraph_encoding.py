"""LLM4Hypergraph text encodings (all 7 languages) for hypergraph records.

Follows Feng et al. (ICLR 2025), ``external/LLM4Hypergraph/hypergraph_text_encoder.py``,
without the 200-node limit in ``name_dictionaries.py`` so medium/large splits
(up to 300+ vertices) encode cleanly:
- High-Order: ``N-Set``, ``HO-Neigh``, ``HO-Inc``, ``Inc-Mat``
- Low-Order:  ``N-Pair``, ``LO-Inc``, ``Adj-Mat``
"""

from __future__ import annotations

import itertools
from collections import defaultdict
from typing import Callable


def _join_and(items: list[str]) -> str:
    if not items:
        return "none"
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + ", and " + items[-1]


def _node_sort_key(v):
    s = str(v)
    if s.startswith("v") and s[1:].isdigit():
        return (0, int(s[1:]), s)
    if s.isdigit():
        return (0, int(s), s)
    return (1, 0, s)


def _hyperedge_info(hg: dict) -> tuple[list[str], list[list[str]], list[str]]:
    nodes = [str(v) for v in hg.get("nodes", [])]
    hyperedges = [[str(v) for v in e] for e in hg.get("hyperedges", [])]
    names = [str(x) for x in (hg.get("hyperedge_names") or [f"e{i}" for i in range(len(hyperedges))])]
    return nodes, hyperedges, names


def encode_n_set(hg: dict, graph_label: str = "G") -> str:
    """Neighbor-Set (N-Set) high-order encoding: lists each hyperedge as (vi, vj, ...)."""
    nodes, hyperedges, names = _hyperedge_info(hg)
    v_str = _join_and(nodes)
    e_str = _join_and(names)
    header = (
        "In an undirected hypergraph, (i, j, k) means that vertex i, vertex j and vertex k are "
        f"connected with an undirected hyperedge. {graph_label} describes a hypergraph among "
        f"vertices {v_str} and among hyperedges {e_str}."
    )
    if not hyperedges:
        return header + f"\nThere are no hyperedges in {graph_label}."
    edge_strs = ["(" + ", ".join(e) + ")" for e in hyperedges]
    return header + f"\nThe hyperedges in {graph_label} are: " + ", ".join(edge_strs) + "."


def encode_ho_neigh(hg: dict, graph_label: str = "G") -> str:
    """High-Order Neighbor (HO-Neigh) bipartite incidence encoding."""
    nodes, hyperedges, names = _hyperedge_info(hg)
    v_str = _join_and(nodes)
    e_str = _join_and(names)
    lines = [
        f"{graph_label} describes a hypergraph among vertices {v_str} and hyperedges {e_str}."
    ]
    if hyperedges:
        lines.append("In this hypergraph:")
    v_to_e: dict[str, list[str]] = defaultdict(list)
    for ename, edge in zip(names, hyperedges):
        for v in edge:
            v_to_e[v].append(ename)
    for v in nodes:
        inc = v_to_e.get(v, [])
        if inc:
            lines.append(f"Vertex {v} is connected to hyperedges {', '.join(inc)}.")
    for ename, edge in zip(names, hyperedges):
        lines.append(f"Hyperedge {ename} is connected to vertices {', '.join(edge)}.")
    return "\n".join(lines)


def encode_n_pair(hg: dict, graph_label: str = "G") -> str:
    """Neighbor-Pair (N-Pair) low-order clique-expansion encoding."""
    nodes, hyperedges, names = _hyperedge_info(hg)
    v_str = _join_and(nodes)
    e_str = _join_and(names)
    pairs: set[tuple[str, str]] = set()
    for edge in hyperedges:
        for u, v in itertools.combinations(edge, 2):
            a, b = sorted((u, v), key=_node_sort_key)
            pairs.add((a, b))
    if not pairs and hg.get("edges"):
        for u, v in hg["edges"]:
            a, b = sorted((str(u), str(v)), key=_node_sort_key)
            pairs.add((a, b))
    sorted_pairs = sorted(pairs, key=lambda p: (_node_sort_key(p[0]), _node_sort_key(p[1])))
    header = (
        "In an undirected hypergraph, (i, j) means that vertex i and vertex j are "
        f"connected with an undirected hyperedge. {graph_label} describes a hypergraph among "
        f"vertices {v_str} and hyperedges {e_str}."
    )
    if not sorted_pairs:
        return header + f"\nThere are no pairwise connections in {graph_label}."
    pair_str = " ".join(f"({u}, {v})" for u, v in sorted_pairs)
    return header + f"\nThe connection relation between vertices in {graph_label} are: {pair_str}."


def encode_ho_inc(hg: dict, graph_label: str = "G") -> str:
    """High-Order Incidence (HO-Inc) description: vertex-to-neighbors per hyperedge."""
    nodes, hyperedges, names = _hyperedge_info(hg)
    v_str = _join_and(nodes)
    e_str = _join_and(names)
    lines = [
        f"{graph_label} describes a hypergraph among vertices {v_str} and among hyperedges {e_str}."
    ]
    if hyperedges:
        lines.append("In this hypergraph:")
    v_to_edges: dict[str, list[tuple[str, list[str]]]] = defaultdict(list)
    for ename, edge in zip(names, hyperedges):
        for v in edge:
            v_to_edges[v].append((ename, edge))
    for v in nodes:
        inc = v_to_edges.get(v, [])
        if not inc:
            continue
        clauses = []
        for ename, edge in inc:
            others = [u for u in edge if u != v]
            if len(others) > 1:
                clauses.append(f" to vertices {', '.join(others)} with hyperedge {ename}")
            elif len(others) == 1:
                clauses.append(f" to vertex {others[0]} with hyperedge {ename}")
            else:
                clauses.append(f" to itself with hyperedge {ename}")
        lines.append(f"Vertex {v} is connected" + ",".join(clauses) + ".")
    return "\n".join(lines)


def encode_lo_inc(hg: dict, graph_label: str = "G") -> str:
    """Low-Order Incidence (LO-Inc) description: pairwise clique-expansion neighbors."""
    nodes, hyperedges, names = _hyperedge_info(hg)
    v_str = _join_and(nodes)
    e_str = _join_and(names)
    nbrs: dict[str, set[str]] = defaultdict(set)
    for edge in hyperedges:
        for u in edge:
            for v in edge:
                if u != v:
                    nbrs[u].add(v)
    if not hyperedges and hg.get("edges"):
        for u, v in hg["edges"]:
            su, sv = str(u), str(v)
            if su != sv:
                nbrs[su].add(sv)
                nbrs[sv].add(su)
    lines = [
        f"{graph_label} describes a hypergraph among vertices {v_str} and hyperedges {e_str}."
    ]
    if any(nbrs.values()):
        lines.append("In this hypergraph:")
    for v in nodes:
        targets = sorted(nbrs.get(v, ()), key=_node_sort_key)
        if len(targets) > 1:
            lines.append(f"Vertex {v} is connected to vertices {', '.join(targets)}.")
        elif len(targets) == 1:
            lines.append(f"Vertex {v} is connected to vertex {targets[0]}.")
    return "\n".join(lines)


def _format_binary_matrix(rows: list[list[int]]) -> str:
    if not rows:
        return "[]"
    inner = ",\n".join("[" + ",".join(str(x) for x in row) + "]" for row in rows)
    return "[" + inner + "]"


def encode_inc_mat(hg: dict, graph_label: str = "G") -> str:
    """Raw Incidence Matrix (Inc-Mat) encoding: |V| x |E| binary membership matrix."""
    nodes, hyperedges, names = _hyperedge_info(hg)
    v_str = _join_and(nodes)
    e_str = _join_and(names)
    header = f"{graph_label} describes a hypergraph among vertices {v_str} and hyperedges {e_str}."
    if not hyperedges:
        return header + f"\nThere are no hyperedges in {graph_label}."
    edge_sets = [set(e) for e in hyperedges]
    mat = [[1 if v in es else 0 for es in edge_sets] for v in nodes]
    return header + "\nThe incidence matrix of the hypergraph is\n" + _format_binary_matrix(mat)


def encode_adj_mat(hg: dict, graph_label: str = "G") -> str:
    """Raw Adjacency Matrix (Adj-Mat) encoding: |V| x |V| clique-expansion matrix."""
    nodes, hyperedges, names = _hyperedge_info(hg)
    v_str = _join_and(nodes)
    e_str = _join_and(names)
    header = (
        f"{graph_label} describes a hypergraph among vertices {v_str} and among hyperedges {e_str}."
    )
    if not hyperedges and not hg.get("edges"):
        return header + f"\nThere are no hyperedges in {graph_label}."
    idx = {v: i for i, v in enumerate(nodes)}
    n = len(nodes)
    mat = [[0] * n for _ in range(n)]
    for edge in hyperedges:
        for u in edge:
            iu = idx.get(u)
            if iu is None:
                continue
            for v in edge:
                iv = idx.get(v)
                if iv is not None:
                    mat[iu][iv] = 1
    if not hyperedges and hg.get("edges"):
        for u, v in hg["edges"]:
            iu, iv = idx.get(str(u)), idx.get(str(v))
            if iu is not None and iv is not None:
                mat[iu][iv] = 1
                mat[iv][iu] = 1
    return (
        header
        + "\nThe adjacency matrix between vertices of the hypergraph is\n"
        + _format_binary_matrix(mat)
    )


HYPERGRAPH_ENCODERS: dict[str, Callable[[dict, str], str]] = {
    "N-Set": encode_n_set,
    "HO-Neigh": encode_ho_neigh,
    "HO-Inc": encode_ho_inc,
    "Inc-Mat": encode_inc_mat,
    "N-Pair": encode_n_pair,
    "LO-Inc": encode_lo_inc,
    "Adj-Mat": encode_adj_mat,
}


def encode_hypergraph_record(record: dict, style: str = "N-Set") -> str:
    """Render a hypergraph record (single or pair) using an LLM4Hypergraph text encoding."""
    fn = HYPERGRAPH_ENCODERS.get(style)
    if fn is None:
        raise KeyError(f"unknown hypergraph encoding {style!r}; expected one of {sorted(HYPERGRAPH_ENCODERS)}")
    if record.get("graphs"):
        labels = record.get("graph_labels") or ["H", "G"]
        parts = [f"There are {len(record['graphs'])} hypergraphs: {' and '.join(labels)}."]
        for label, hg in zip(labels, record["graphs"]):
            parts.append(f"The description of {label} is:\n{fn(hg, graph_label=label)}")
        return "\n\n".join(parts)
    return fn(record["graph"], graph_label="G")
