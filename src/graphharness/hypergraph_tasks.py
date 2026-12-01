"""Hypergraph task definitions, exact solvers, and answer checkers.

Mirrors the 14 core tasks from LLM4Hypergraph (Feng et al., ICLR 2025) across
three task families:
- Low-Order (8): hg_hyperedge_count, hg_vertex_count, hg_vertex_degree,
  hg_vertex_connection, hg_connected_vertices, hg_disconnected_vertices,
  hg_shortest_path, hg_reachability
- High-Order (5): hg_hyperedge_degree, hg_vertexset_connection,
  hg_vertexset_in_hyperedge, hg_hyperedge_in_hyperedge, hg_shared_vertices
- Isomorphism (1): hg_isomorphism
"""

from __future__ import annotations

import heapq
import random
from collections import defaultdict
from typing import Any

import networkx as nx

from .tasks import Check, Task


def _node_sort_key(v: Any):
    s = str(v)
    if s.startswith("v") and s[1:].isdigit():
        return (0, int(s[1:]), s)
    if s.isdigit():
        return (0, int(s), s)
    return (1, 0, s)


def _edge_sort_key(e: Any):
    s = str(e)
    if s.startswith("e") and s[1:].isdigit():
        return (0, int(s[1:]), s)
    return (1, 0, s)


def hypergraph_incidence(hg: dict) -> tuple[list[str], list[list[str]], dict[str, list[str]]]:
    """Return (nodes, hyperedges_list, edge_name_to_vertices)."""
    nodes = list(hg["nodes"])
    hyperedges = [list(e) for e in hg.get("hyperedges", [])]
    names = list(hg.get("hyperedge_names") or [f"e{i}" for i in range(len(hyperedges))])
    edge_map = dict(zip(names, hyperedges))
    return nodes, hyperedges, edge_map


def hypergraph_neighbors(hg: dict, vertex: Any) -> list[Any]:
    nbrs = set()
    for e in hg.get("hyperedges", []):
        if vertex in e:
            nbrs.update(e)
    nbrs.discard(vertex)
    return sorted(nbrs, key=_node_sort_key)


def hypergraph_shortest_path_length(hg: dict, source: Any, target: Any) -> int:
    """Hyperedge-hop shortest path length matching LLM4Hypergraph HyperGraph.short_path."""
    if source == target:
        return 0
    nodes = hg["nodes"]
    v_to_edges: dict[Any, list[int]] = defaultdict(list)
    hyperedges = hg.get("hyperedges", [])
    for idx, edge in enumerate(hyperedges):
        for v in edge:
            v_to_edges[v].append(idx)

    dist = {v: float("inf") for v in nodes}
    dist[source] = 0
    pq = [(0, source)]
    visited_edges: set[int] = set()
    while pq:
        d, u = heapq.heappop(pq)
        if u == target:
            return int(d)
        if d > dist[u]:
            continue
        for ei in v_to_edges.get(u, []):
            if ei in visited_edges:
                continue
            visited_edges.add(ei)
            nd = d + 1
            for w in hyperedges[ei]:
                if nd < dist.get(w, float("inf")):
                    dist[w] = nd
                    heapq.heappush(pq, (nd, w))
    return -1


def hypergraph_components(hg: dict) -> list[list[Any]]:
    nodes = list(hg["nodes"])
    adj: dict[Any, set[Any]] = {v: set() for v in nodes}
    for edge in hg.get("hyperedges", []):
        for i, u in enumerate(edge):
            for v in edge[i + 1:]:
                adj[u].add(v)
                adj[v].add(u)
    seen = set()
    comps = []
    for start in nodes:
        if start in seen:
            continue
        comp = []
        stack = [start]
        seen.add(start)
        while stack:
            u = stack.pop()
            comp.append(u)
            for w in adj[u]:
                if w not in seen:
                    seen.add(w)
                    stack.append(w)
        comps.append(sorted(comp, key=_node_sort_key))
    return comps


def hypergraph_to_bipartite(hg: dict) -> nx.Graph:
    """Build the vertex-hyperedge bipartite incidence graph for exact isomorphism."""
    B = nx.Graph()
    for v in hg["nodes"]:
        B.add_node(("v", v), kind="v")
    for idx, edge in enumerate(hg.get("hyperedges", [])):
        en = ("e", idx)
        B.add_node(en, kind="e")
        for v in edge:
            B.add_edge(("v", v), en)
    return B


def are_hypergraphs_isomorphic(hg1: dict, hg2: dict) -> bool:
    """Exact hypergraph isomorphism check via bipartite incidence graphs."""
    if len(hg1["nodes"]) != len(hg2["nodes"]):
        return False
    e1 = hg1.get("hyperedges", [])
    e2 = hg2.get("hyperedges", [])
    if len(e1) != len(e2):
        return False
    if sorted(len(e) for e in e1) != sorted(len(e) for e in e2):
        return False
    deg1 = sorted(sum(v in e for e in e1) for v in hg1["nodes"])
    deg2 = sorted(sum(v in e for e in e2) for v in hg2["nodes"])
    if deg1 != deg2:
        return False
    B1 = hypergraph_to_bipartite(hg1)
    B2 = hypergraph_to_bipartite(hg2)
    return nx.is_isomorphic(
        B1,
        B2,
        node_match=lambda a, b: a.get("kind") == b.get("kind"),
    )


# --------------------------------------------------------------------------
# Task helpers (questions, checkers)
# --------------------------------------------------------------------------

def _check_int(truth_val: int, parsed: Any, label: str) -> Check:
    if isinstance(parsed, bool):
        return Check(False, False, None, "answer is boolean, expected integer")
    try:
        value = int(parsed)
    except (TypeError, ValueError):
        return Check(False, False, None, "answer is not a number")
    return Check(True, value == truth_val, value, f"answered {value}, expected {truth_val} ({label})")


def _check_bool(truth_val: bool, parsed: Any) -> Check:
    if not isinstance(parsed, bool):
        return Check(False, False, None, "answer is not yes/no")
    return Check(True, parsed == truth_val, int(parsed), f"answered {parsed}, expected {truth_val}")


def _check_node_set(G: nx.Graph, expected_nodes: list[Any], nodes: Any) -> Check:
    if not isinstance(nodes, list):
        return Check(False, False, None, "answer is not a node list")
    if len(set(nodes)) != len(nodes):
        return Check(False, False, None, "answer repeats a node")
    if any(n not in G for n in nodes):
        return Check(False, False, None, "answer contains an unknown node")
    expected = set(expected_nodes)
    if set(nodes) != expected:
        return Check(True, False, len(nodes), f"gave {len(nodes)} nodes, expected {len(expected)}")
    return Check(True, True, len(nodes))


def _unimplemented_params(G, rng):
    raise NotImplementedError("Use scripts/build_hypergraph_data.py for hypergraph generation")


def _unimplemented_solve(G, params):
    raise NotImplementedError("Hypergraph tasks carry hyperedge ground truth from build_hypergraph_data")


# --------------------------------------------------------------------------
# Low-Order Tasks (8)
# --------------------------------------------------------------------------

def _hg_ec_question(p):
    return "How many hyperedges are in this hypergraph? Answer with a number."


def _hg_ec_check(G, p, truth, parsed):
    return _check_int(truth["count"], parsed, "hyperedge_count")


def _hg_vc_question(p):
    return "How many vertices are in this hypergraph? Answer with a number."


def _hg_vc_check(G, p, truth, parsed):
    return _check_int(truth["count"], parsed, "vertex_count")


def _hg_vdeg_question(p):
    return (
        f"What is the hyperedge degree of vertex {p['vertex']} "
        f"(the number of hyperedges containing {p['vertex']})? Answer with a number."
    )


def _hg_vdeg_check(G, p, truth, parsed):
    return _check_int(truth["degree"], parsed, "vertex_degree")


def _hg_vconn_question(p):
    return (
        f"Is vertex {p['vertex1']} directly connected to vertex {p['vertex2']} "
        f"by at least one hyperedge? Answer yes or no."
    )


def _hg_vconn_check(G, p, truth, parsed):
    return _check_bool(truth["exists"], parsed)


def _hg_conn_verts_question(p):
    v = p["vertex"]
    return (
        f"List all vertices directly connected to vertex {v} via at least one "
        f"hyperedge (excluding {v} itself), sorted in order, e.g. [v0, v2]. "
        "Use [] if there are none."
    )


def _hg_conn_verts_check(G, p, truth, parsed):
    return _check_node_set(G, truth["nodes"], parsed)


def _hg_disconn_verts_question(p):
    v = p["vertex"]
    return (
        f"List all vertices NOT directly connected to vertex {v} by any "
        f"hyperedge (excluding {v} itself), sorted in order, e.g. [v1, v3]. "
        "Use [] if there are none."
    )


def _hg_disconn_verts_check(G, p, truth, parsed):
    return _check_node_set(G, truth["nodes"], parsed)


def _hg_sp_question(p):
    return (
        f"What is the length (minimum number of hyperedge hops) of the shortest "
        f"path from vertex {p['source']} to vertex {p['target']}? "
        "Answer with a number (-1 if no path exists)."
    )


def _hg_sp_check(G, p, truth, parsed):
    return _check_int(truth["length"], parsed, "shortest_path")


def _hg_reach_question(p):
    return (
        f"Is there a path of hyperedges connecting vertex {p['source']} to "
        f"vertex {p['target']}? Answer yes or no."
    )


def _hg_reach_check(G, p, truth, parsed):
    return _check_bool(truth["exists"], parsed)


# --------------------------------------------------------------------------
# High-Order Tasks (5)
# --------------------------------------------------------------------------

def _hg_edeg_question(p):
    return (
        f"What is the degree (number of vertices) of hyperedge {p['hyperedge']}? "
        "Answer with a number."
    )


def _hg_edeg_check(G, p, truth, parsed):
    return _check_int(truth["degree"], parsed, "hyperedge_degree")


def _hg_vs_conn_question(p):
    s1 = ", ".join(p["set1"])
    s2 = ", ".join(p["set2"])
    return (
        f"Is there a hyperedge that contains both vertex set ({s1}) and "
        f"vertex set ({s2})? Answer yes or no."
    )


def _hg_vs_conn_check(G, p, truth, parsed):
    return _check_bool(truth["exists"], parsed)


def _hg_vs_in_he_question(p):
    s = ", ".join(p["vertex_set"])
    return (
        f"Is there a hyperedge that contains all vertices in vertex set ({s})? "
        "Answer yes or no."
    )


def _hg_vs_in_he_check(G, p, truth, parsed):
    return _check_bool(truth["exists"], parsed)


def _hg_he_in_he_question(p):
    return (
        "Is any hyperedge in this hypergraph completely contained within "
        "another hyperedge? Answer yes or no."
    )


def _hg_he_in_he_check(G, p, truth, parsed):
    return _check_bool(truth["exists"], parsed)


def _hg_shared_verts_question(p):
    return (
        f"List all vertices shared by both hyperedge {p['hyperedge1']} and "
        f"hyperedge {p['hyperedge2']}, sorted in order, e.g. [v0, v2]. "
        "Use [] if they share no vertices."
    )


def _hg_shared_verts_check(G, p, truth, parsed):
    return _check_node_set(G, truth["nodes"], parsed)


# --------------------------------------------------------------------------
# Isomorphism Task (1)
# --------------------------------------------------------------------------

def _hg_iso_question(p):
    return (
        "Are hypergraphs H and G isomorphic (do they have the exact same "
        "structure up to vertex relabeling and hyperedge reordering)? "
        "Answer yes or no."
    )


def _hg_iso_check(G, p, truth, parsed):
    return _check_bool(truth["exists"], parsed)


HYPERGRAPH_TASKS: dict[str, Task] = {
    t.name: t
    for t in [
        Task("hg_hyperedge_count", "low_order", _hg_ec_question, _unimplemented_params, _unimplemented_solve, _hg_ec_check, answer_kind="number"),
        Task("hg_vertex_count", "low_order", _hg_vc_question, _unimplemented_params, _unimplemented_solve, _hg_vc_check, answer_kind="number"),
        Task("hg_vertex_degree", "low_order", _hg_vdeg_question, _unimplemented_params, _unimplemented_solve, _hg_vdeg_check, answer_kind="number"),
        Task("hg_vertex_connection", "low_order", _hg_vconn_question, _unimplemented_params, _unimplemented_solve, _hg_vconn_check, answer_kind="boolean"),
        Task("hg_connected_vertices", "low_order", _hg_conn_verts_question, _unimplemented_params, _unimplemented_solve, _hg_conn_verts_check, answer_kind="nodes"),
        Task("hg_disconnected_vertices", "low_order", _hg_disconn_verts_question, _unimplemented_params, _unimplemented_solve, _hg_disconn_verts_check, answer_kind="nodes"),
        Task("hg_shortest_path", "low_order", _hg_sp_question, _unimplemented_params, _unimplemented_solve, _hg_sp_check, answer_kind="number"),
        Task("hg_reachability", "low_order", _hg_reach_question, _unimplemented_params, _unimplemented_solve, _hg_reach_check, answer_kind="boolean"),
        Task("hg_hyperedge_degree", "high_order", _hg_edeg_question, _unimplemented_params, _unimplemented_solve, _hg_edeg_check, answer_kind="number"),
        Task("hg_vertexset_connection", "high_order", _hg_vs_conn_question, _unimplemented_params, _unimplemented_solve, _hg_vs_conn_check, answer_kind="boolean"),
        Task("hg_vertexset_in_hyperedge", "high_order", _hg_vs_in_he_question, _unimplemented_params, _unimplemented_solve, _hg_vs_in_he_check, answer_kind="boolean"),
        Task("hg_hyperedge_in_hyperedge", "high_order", _hg_he_in_he_question, _unimplemented_params, _unimplemented_solve, _hg_he_in_he_check, answer_kind="boolean"),
        Task("hg_shared_vertices", "high_order", _hg_shared_verts_question, _unimplemented_params, _unimplemented_solve, _hg_shared_verts_check, answer_kind="nodes"),
        Task("hg_isomorphism", "isomorphism", _hg_iso_question, _unimplemented_params, _unimplemented_solve, _hg_iso_check, answer_kind="boolean"),
    ]
}

HYPERGRAPH_TASK_GROUPS: dict[str, tuple[str, ...]] = {
    "low_order": (
        "hg_hyperedge_count",
        "hg_vertex_count",
        "hg_vertex_degree",
        "hg_vertex_connection",
        "hg_connected_vertices",
        "hg_disconnected_vertices",
        "hg_shortest_path",
        "hg_reachability",
    ),
    "high_order": (
        "hg_hyperedge_degree",
        "hg_vertexset_connection",
        "hg_vertexset_in_hyperedge",
        "hg_hyperedge_in_hyperedge",
        "hg_shared_vertices",
    ),
    "isomorphism": ("hg_isomorphism",),
}
