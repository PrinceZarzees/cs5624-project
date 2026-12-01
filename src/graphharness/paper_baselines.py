"""Published LLM4Hypergraph paper benchmarks and prompt frameworks (Feng et al., ICLR 2025).

Provides:
1. Exact published Qwen-Long results from Tables 2 & 3 of
   "Beyond Graphs: Can Large Language Models Comprehend Hypergraphs?" (arXiv:2410.10083)
   across all 5 prompting frameworks x 7 hypergraph languages (35 configurations)
   on 5-20 vertex synthetic hypergraphs.
2. Faithful prompt-mode transformations (``zero_hyper_cot``, ``few_shot``, ``cot``,
   ``cot_hyper_bag``) with deterministic 2-shot examples drawn from fixed tiny
   6-vertex/7-vertex toy hypergraphs (zero overlap with train/val/test splits).
"""

from __future__ import annotations

from typing import Any

from .hypergraph_encoding import encode_hypergraph_record
from .hypergraph_tasks import (
    are_hypergraphs_isomorphic,
    hypergraph_neighbors,
    hypergraph_shortest_path_length,
)

HYPER_COT_V3_INSTRUCTION = (
    "Let's think hyperedges connected by vertices then vertices connected by hyperedges."
)
HYPER_BAG_INSTRUCTION = (
    "Let's construct the hypergraph with the vertices and hyperedges first."
)

# Order matches Tables 2 & 3 in Feng et al. (ICLR 2025, 3_exp.tex).
PAPER_SHARED_TASKS: list[str] = [
    # Low-Order (8)
    "hg_hyperedge_count",
    "hg_vertex_count",
    "hg_vertex_degree",
    "hg_vertex_connection",
    "hg_reachability",
    "hg_shortest_path",
    "hg_connected_vertices",
    "hg_disconnected_vertices",
    # High-Order (5)
    "hg_hyperedge_degree",
    "hg_vertexset_connection",
    "hg_vertexset_in_hyperedge",
    "hg_hyperedge_in_hyperedge",
    "hg_shared_vertices",
    # Isomorphism (1 shared task)
    "hg_isomorphism",
]

PAPER_ALL_TASKS: list[str] = PAPER_SHARED_TASKS + ["hg_structure_classification"]

PAPER_FRAMEWORKS: list[str] = [
    "ZERO-SHOT",
    "ZERO-HYPER-COT",
    "FEW-SHOT",
    "COT",
    "COT-HYPER-BAG",
]

PAPER_LANGUAGES: list[str] = [
    "N-Pair",
    "LO-Inc",
    "Adj-Mat",
    "N-Set",
    "HO-Inc",
    "Inc-Mat",
    "HO-Neigh",
]

# Exact per-task percentages (%) from Tables 2 & 3 (Qwen-Long, 5-20 vertex synthetic hypergraphs).
# Order of values in each list matches PAPER_ALL_TASKS (15 values; first 14 match PAPER_SHARED_TASKS).
PAPER_QWEN_LONG_RESULTS: dict[str, dict[str, list[float]]] = {
    "ZERO-SHOT": {
        "N-Pair": [18.4, 99.4, 41.2, 93.0, 91.6, 60.2, 51.8, 34.0, 51.6, 65.4, 73.0, 33.4, 30.3, 52.0, 25.2],
        "LO-Inc": [59.2, 100.0, 40.4, 97.4, 93.8, 67.4, 79.4, 40.8, 22.6, 77.4, 82.2, 54.6, 25.1, 47.0, 31.9],
        "Adj-Mat": [57.6, 100.0, 23.0, 92.2, 73.2, 47.6, 19.8, 14.0, 19.6, 14.6, 10.6, 51.4, 35.7, 50.6, 29.2],
        "N-Set": [85.8, 99.6, 90.4, 89.6, 88.8, 58.6, 46.2, 37.8, 99.6, 92.6, 85.8, 67.0, 51.7, 46.2, 41.2],
        "HO-Inc": [88.2, 100.0, 53.8, 84.0, 91.8, 70.4, 67.4, 39.8, 82.0, 83.8, 91.2, 61.6, 31.3, 50.6, 18.2],
        "Inc-Mat": [95.8, 99.8, 50.6, 79.8, 67.8, 33.8, 9.4, 8.6, 39.2, 4.8, 1.4, 41.6, 45.4, 64.6, 36.3],
        "HO-Neigh": [90.2, 100.0, 85.8, 87.6, 93.4, 56.4, 33.0, 25.0, 98.2, 82.2, 74.8, 57.2, 32.0, 51.2, 31.2],
    },
    "ZERO-HYPER-COT": {
        "N-Pair": [20.6, 75.0, 49.0, 94.6, 95.6, 62.9, 70.6, 39.4, 54.2, 64.2, 79.6, 33.6, 29.7, 53.2, 27.0],
        "LO-Inc": [53.0, 99.8, 53.8, 99.8, 98.4, 69.8, 75.6, 57.2, 21.2, 83.6, 83.8, 51.4, 28.8, 51.6, 31.4],
        "Adj-Mat": [56.4, 99.2, 21.4, 94.0, 73.2, 51.8, 16.6, 7.2, 19.2, 13.0, 4.6, 53.2, 31.7, 48.6, 25.7],
        "N-Set": [96.2, 54.6, 99.2, 91.4, 91.6, 63.2, 73.4, 46.4, 52.8, 93.8, 92.0, 60.8, 91.5, 47.8, 32.3],
        "HO-Inc": [97.2, 100.0, 97.4, 100.0, 99.2, 72.0, 73.8, 58.6, 97.0, 96.6, 98.0, 52.0, 96.9, 52.8, 31.0],
        "Inc-Mat": [76.0, 99.4, 67.8, 79.4, 69.4, 33.0, 16.4, 1.8, 52.0, 6.4, 2.6, 41.0, 44.4, 64.8, 26.1],
        "HO-Neigh": [91.4, 89.4, 97.6, 96.0, 95.6, 58.6, 58.6, 47.4, 100.0, 97.8, 98.6, 47.2, 94.4, 56.4, 38.5],
    },
    "FEW-SHOT": {
        "N-Pair": [65.0, 99.2, 49.0, 93.8, 91.0, 74.2, 65.6, 30.4, 56.4, 78.6, 81.2, 37.2, 22.6, 45.0, 30.5],
        "LO-Inc": [95.6, 99.0, 45.4, 96.0, 93.6, 79.4, 92.8, 47.2, 33.2, 84.4, 90.8, 62.2, 20.7, 44.9, 42.0],
        "Adj-Mat": [79.2, 100.0, 33.8, 87.2, 85.6, 64.8, 34.2, 23.8, 26.2, 68.8, 76.8, 53.2, 23.0, 41.4, 38.5],
        "N-Set": [84.0, 99.6, 78.0, 94.0, 88.8, 75.2, 55.8, 31.0, 99.6, 83.4, 87.2, 82.6, 89.2, 43.3, 82.7],
        "HO-Inc": [98.6, 100.0, 80.0, 98.2, 87.4, 74.8, 75.6, 45.4, 84.8, 87.8, 93.6, 65.2, 51.7, 44.2, 43.8],
        "Inc-Mat": [98.8, 99.8, 58.0, 73.0, 62.2, 46.9, 12.0, 14.8, 40.6, 44.0, 53.2, 48.2, 23.0, 47.8, 53.5],
        "HO-Neigh": [97.8, 98.0, 96.4, 90.4, 88.6, 63.2, 40.4, 23.4, 99.8, 81.4, 87.2, 65.2, 62.7, 47.7, 65.5],
    },
    "COT": {
        "N-Pair": [90.6, 99.6, 48.0, 93.8, 91.6, 66.4, 63.2, 32.2, 49.8, 80.8, 76.4, 40.0, 25.7, 47.2, 28.3],
        "LO-Inc": [97.4, 99.6, 45.6, 95.6, 94.0, 73.4, 92.8, 48.2, 34.0, 84.4, 82.4, 59.0, 18.5, 46.6, 41.8],
        "Adj-Mat": [92.6, 99.8, 38.8, 87.2, 87.6, 64.6, 35.4, 24.2, 25.4, 74.6, 77.4, 62.4, 29.3, 44.2, 40.3],
        "N-Set": [82.6, 99.8, 81.6, 94.0, 89.4, 71.6, 59.4, 31.4, 100.0, 84.0, 87.2, 77.4, 91.1, 47.2, 82.3],
        "HO-Inc": [97.2, 100.0, 87.2, 97.6, 87.6, 74.0, 78.2, 44.8, 86.6, 88.4, 88.4, 69.8, 55.2, 46.0, 41.6],
        "Inc-Mat": [97.8, 99.4, 60.4, 74.2, 66.6, 44.4, 13.0, 15.0, 42.6, 47.8, 53.6, 57.4, 24.1, 60.0, 52.2],
        "HO-Neigh": [96.6, 97.6, 96.4, 92.2, 88.6, 60.4, 42.8, 24.0, 100.0, 84.2, 82.6, 66.6, 62.0, 49.2, 66.4],
    },
    "COT-HYPER-BAG": {
        "N-Pair": [87.8, 100.0, 44.4, 95.0, 92.0, 70.8, 62.0, 32.4, 53.2, 77.4, 75.0, 38.8, 24.9, 47.0, 27.4],
        "LO-Inc": [95.8, 99.8, 47.0, 96.4, 94.0, 78.4, 90.8, 46.2, 32.8, 86.4, 82.2, 65.4, 23.9, 46.5, 39.4],
        "Adj-Mat": [89.2, 100.0, 36.4, 88.4, 87.8, 67.2, 35.2, 25.0, 24.0, 49.8, 66.4, 64.6, 33.6, 47.4, 38.9],
        "N-Set": [93.6, 100.0, 79.4, 93.6, 86.8, 74.6, 55.8, 29.8, 100.0, 84.6, 87.6, 81.4, 89.4, 46.6, 87.2],
        "HO-Inc": [98.4, 100.0, 84.8, 97.8, 87.0, 76.8, 77.2, 43.2, 86.6, 90.4, 88.2, 77.2, 53.5, 48.2, 38.9],
        "Inc-Mat": [97.6, 99.6, 60.2, 77.2, 72.0, 47.2, 11.8, 16.0, 44.6, 27.2, 43.0, 58.2, 28.4, 58.8, 49.6],
        "HO-Neigh": [97.2, 98.8, 96.2, 90.0, 87.0, 67.2, 37.4, 22.6, 100.0, 83.0, 81.6, 70.4, 61.8, 56.6, 65.0],
    },
}


def summarize_paper_configs() -> list[dict[str, Any]]:
    """Return all 35 published Qwen-Long configurations ranked by 14-task average."""
    rows: list[dict[str, Any]] = []
    for fw in PAPER_FRAMEWORKS:
        for lang in PAPER_LANGUAGES:
            vals = PAPER_QWEN_LONG_RESULTS[fw][lang]
            lo_vals = vals[:8]
            ho_vals = vals[8:13]
            iso_val = vals[13]
            struct_val = vals[14]
            avg_14 = sum(vals[:14]) / 14.0
            avg_15 = sum(vals) / 15.0
            rows.append(
                {
                    "framework": fw,
                    "language": lang,
                    "lang_type": "Low-Order" if lang in ("N-Pair", "LO-Inc", "Adj-Mat") else "High-Order",
                    "avg_14": avg_14,
                    "avg_15": avg_15,
                    "low_order_avg": sum(lo_vals) / 8.0,
                    "high_order_avg": sum(ho_vals) / 5.0,
                    "isomorphism": iso_val,
                    "structure_cls": struct_val,
                    "by_task": dict(zip(PAPER_ALL_TASKS, vals)),
                }
            )
    rows.sort(key=lambda r: r["avg_14"], reverse=True)
    return rows


# ---------------------------------------------------------------------------
# Deterministic 2-shot toy hypergraphs for FEW-SHOT / COT / COT-HYPER-BAG
# (disjoint from data/hypergraph/* splits)
# ---------------------------------------------------------------------------

_TOY_HG_1: dict[str, Any] = {
    "nodes": ["v0", "v1", "v2", "v3", "v4", "v5"],
    "hyperedges": [
        ["v0", "v1", "v2"],
        ["v1", "v2", "v3", "v4"],
        ["v4", "v5"],
    ],
    "hyperedge_names": ["e0", "e1", "e2"],
}

_TOY_HG_2: dict[str, Any] = {
    "nodes": ["v0", "v1", "v2", "v3", "v4", "v5", "v6"],
    "hyperedges": [
        ["v0", "v1"],
        ["v1", "v2", "v3"],
        ["v0", "v1", "v2", "v3"],
        ["v4", "v5", "v6"],
    ],
    "hyperedge_names": ["e0", "e1", "e2", "e3"],
}

_TOY_ISO_POS_PAIR: dict[str, Any] = {
    "graphs": [
        {
            "nodes": ["v0", "v1", "v2", "v3"],
            "hyperedges": [["v0", "v1", "v2"], ["v2", "v3"]],
            "hyperedge_names": ["e0", "e1"],
        },
        {
            "nodes": ["v0", "v1", "v2", "v3"],
            "hyperedges": [["v0", "v2", "v3"], ["v0", "v1"]],
            "hyperedge_names": ["e0", "e1"],
        },
    ],
    "graph_labels": ["H", "G"],
}

_TOY_ISO_NEG_PAIR: dict[str, Any] = {
    "graphs": [
        {
            "nodes": ["v0", "v1", "v2", "v3"],
            "hyperedges": [["v0", "v1", "v2"], ["v2", "v3"]],
            "hyperedge_names": ["e0", "e1"],
        },
        {
            "nodes": ["v0", "v1", "v2", "v3"],
            "hyperedges": [["v0", "v1"], ["v1", "v2"], ["v2", "v3"]],
            "hyperedge_names": ["e0", "e1", "e2"],
        },
    ],
    "graph_labels": ["H", "G"],
}


def _demo_specs(task_name: str) -> list[tuple[dict, str, str, str]]:
    """Return 2 deterministic (record_like, question, cot_reason, answer_tag) demos per task."""
    h1, h2 = _TOY_HG_1, _TOY_HG_2

    if task_name == "hg_vertex_count":
        return [
            ({"graph": h1}, "How many vertices are in this hypergraph?",
             "Count the vertices listed in the hypergraph: v0, v1, v2, v3, v4, v5 (6 vertices).", "<answer>6</answer>"),
            ({"graph": h2}, "How many vertices are in this hypergraph?",
             "Count the vertices listed in the hypergraph: v0 through v6 (7 vertices).", "<answer>7</answer>"),
        ]
    if task_name == "hg_hyperedge_count":
        return [
            ({"graph": h1}, "How many hyperedges are in this hypergraph?",
             "The hyperedges are e0, e1, e2, which gives 3 hyperedges.", "<answer>3</answer>"),
            ({"graph": h2}, "How many hyperedges are in this hypergraph?",
             "The hyperedges are e0, e1, e2, e3, which gives 4 hyperedges.", "<answer>4</answer>"),
        ]
    if task_name == "hg_vertex_degree":
        d1 = sum("v1" in e for e in h1["hyperedges"])
        d2 = sum("v4" in e for e in h2["hyperedges"])
        return [
            ({"graph": h1}, "What is the hyperedge degree of vertex v1 (number of hyperedges containing v1)?",
             "Vertex v1 appears in hyperedges e0 and e1, so its degree is 2.", f"<answer>{d1}</answer>"),
            ({"graph": h2}, "What is the hyperedge degree of vertex v4 (number of hyperedges containing v4)?",
             "Vertex v4 appears only in hyperedge e3, so its degree is 1.", f"<answer>{d2}</answer>"),
        ]
    if task_name == "hg_vertex_connection":
        return [
            ({"graph": h1}, "Is vertex v0 directly connected to vertex v3 by at least one hyperedge?",
             "Check hyperedges containing v0 (only e0={v0,v1,v2}) and v3 (only e1={v1,v2,v3,v4}); they share no hyperedge.", "<answer>no</answer>"),
            ({"graph": h2}, "Is vertex v0 directly connected to vertex v3 by at least one hyperedge?",
             "Both v0 and v3 belong to hyperedge e2={v0,v1,v2,v3}, so they are directly connected.", "<answer>yes</answer>"),
        ]
    if task_name == "hg_connected_vertices":
        n1 = hypergraph_neighbors(h1, "v0")
        n2 = hypergraph_neighbors(h2, "v4")
        return [
            ({"graph": h1}, "List all vertices directly connected to vertex v0 by at least one hyperedge.",
             "Vertex v0 is only in e0={v0,v1,v2}, so its neighbors are v1 and v2.", f"<answer>[{', '.join(n1)}]</answer>"),
            ({"graph": h2}, "List all vertices directly connected to vertex v4 by at least one hyperedge.",
             "Vertex v4 is only in e3={v4,v5,v6}, so its neighbors are v5 and v6.", f"<answer>[{', '.join(n2)}]</answer>"),
        ]
    if task_name == "hg_disconnected_vertices":
        nbr1 = set(hypergraph_neighbors(h1, "v0")) | {"v0"}
        disc1 = [v for v in h1["nodes"] if v not in nbr1]
        nbr2 = set(hypergraph_neighbors(h2, "v4")) | {"v4"}
        disc2 = [v for v in h2["nodes"] if v not in nbr2]
        return [
            ({"graph": h1}, "List all vertices NOT directly connected to vertex v0 by any hyperedge.",
             "Neighbors of v0 are v1, v2; all remaining vertices other than v0 are v3, v4, v5.", f"<answer>[{', '.join(disc1)}]</answer>"),
            ({"graph": h2}, "List all vertices NOT directly connected to vertex v4 by any hyperedge.",
             "Neighbors of v4 are v5, v6; all remaining vertices other than v4 are v0, v1, v2, v3.", f"<answer>[{', '.join(disc2)}]</answer>"),
        ]
    if task_name == "hg_shortest_path":
        sp1 = hypergraph_shortest_path_length(h1, "v0", "v5")
        sp2 = hypergraph_shortest_path_length(h2, "v0", "v4")
        return [
            ({"graph": h1}, "What is the hyperedge-hop shortest path length from vertex v0 to vertex v5?",
             "v0 -> (e0) -> v1 -> (e1) -> v4 -> (e2) -> v5 takes 3 hyperedge hops.", f"<answer>{sp1}</answer>"),
            ({"graph": h2}, "What is the hyperedge-hop shortest path length from vertex v0 to vertex v4?",
             "Component {v0,v1,v2,v3} is disconnected from {v4,v5,v6}, so v4 is unreachable (-1).", f"<answer>{sp2}</answer>"),
        ]
    if task_name == "hg_reachability":
        return [
            ({"graph": h1}, "Is vertex v5 reachable from vertex v0 through a sequence of hyperedges?",
             "v0 reaches v1 via e0, v4 via e1, and v5 via e2, so v5 is reachable.", "<answer>yes</answer>"),
            ({"graph": h2}, "Is vertex v4 reachable from vertex v0 through a sequence of hyperedges?",
             "Hyperedges on {v0,v1,v2,v3} never overlap with {v4,v5,v6}, so v4 is unreachable.", "<answer>no</answer>"),
        ]
    if task_name == "hg_hyperedge_degree":
        return [
            ({"graph": h1}, "What is the degree (number of vertices) of hyperedge e1?",
             "Hyperedge e1 contains vertices v1, v2, v3, v4, so its degree is 4.", "<answer>4</answer>"),
            ({"graph": h2}, "What is the degree (number of vertices) of hyperedge e3?",
             "Hyperedge e3 contains vertices v4, v5, v6, so its degree is 3.", "<answer>3</answer>"),
        ]
    if task_name == "hg_vertexset_connection":
        return [
            ({"graph": h1}, "Is there a hyperedge that contains both vertex set {v1, v2} and vertex set {v3, v4}?",
             "Check e1={v1,v2,v3,v4}: it contains both {v1,v2} and {v3,v4}.", "<answer>yes</answer>"),
            ({"graph": h2}, "Is there a hyperedge that contains both vertex set {v0, v1} and vertex set {v4, v5}?",
             "No hyperedge contains vertices from both {v0,v1} and {v4,v5}.", "<answer>no</answer>"),
        ]
    if task_name == "hg_vertexset_in_hyperedge":
        return [
            ({"graph": h1}, "Is there a hyperedge that contains all vertices in {v1, v2, v4}?",
             "Hyperedge e1={v1,v2,v3,v4} contains v1, v2, and v4.", "<answer>yes</answer>"),
            ({"graph": h2}, "Is there a hyperedge that contains all vertices in {v0, v3, v4}?",
             "e2 covers {v0,v1,v2,v3} without v4, and e3 covers {v4,v5,v6} without v0 or v3.", "<answer>no</answer>"),
        ]
    if task_name == "hg_hyperedge_in_hyperedge":
        return [
            ({"graph": h1}, "Is any hyperedge in this hypergraph completely contained in another hyperedge?",
             "e0={v0,v1,v2} has v0 (not in e1 or e2); e1 has v3 (not in e0 or e2); e2 has v5 (not in e0 or e1).", "<answer>no</answer>"),
            ({"graph": h2}, "Is any hyperedge in this hypergraph completely contained in another hyperedge?",
             "e0={v0,v1} and e1={v1,v2,v3} are both subsets of e2={v0,v1,v2,v3}.", "<answer>yes</answer>"),
        ]
    if task_name == "hg_shared_vertices":
        shared1 = sorted(set(h1["hyperedges"][0]) & set(h1["hyperedges"][1]))
        shared2 = sorted(set(h2["hyperedges"][1]) & set(h2["hyperedges"][3]))
        return [
            ({"graph": h1}, "List the vertices shared by hyperedges e0 and e1.",
             "e0={v0,v1,v2} and e1={v1,v2,v3,v4} intersect at v1 and v2.", f"<answer>[{', '.join(shared1)}]</answer>"),
            ({"graph": h2}, "List the vertices shared by hyperedges e1 and e3.",
             "e1={v1,v2,v3} and e3={v4,v5,v6} have empty intersection.", f"<answer>[{', '.join(shared2)}]</answer>"),
        ]
    if task_name == "hg_isomorphism":
        assert are_hypergraphs_isomorphic(_TOY_ISO_POS_PAIR["graphs"][0], _TOY_ISO_POS_PAIR["graphs"][1])
        assert not are_hypergraphs_isomorphic(_TOY_ISO_NEG_PAIR["graphs"][0], _TOY_ISO_NEG_PAIR["graphs"][1])
        return [
            (_TOY_ISO_POS_PAIR, "Are hypergraphs H and G isomorphic?",
             "Both have 4 vertices and 2 hyperedges of sizes [3, 2] overlapping at one degree-2 vertex (v2 in H maps to v0 in G).", "<answer>yes</answer>"),
            (_TOY_ISO_NEG_PAIR, "Are hypergraphs H and G isomorphic?",
             "H has 2 hyperedges while G has 3 hyperedges, so no bijection can preserve hyperedges.", "<answer>no</answer>"),
        ]
    return [
        ({"graph": h1}, "How many hyperedges are in this hypergraph?",
         "There are 3 hyperedges: e0, e1, e2.", "<answer>3</answer>"),
        ({"graph": h2}, "How many vertices are in this hypergraph?",
         "There are 7 vertices: v0 through v6.", "<answer>7</answer>"),
    ]


PAPER_PROMPT_MODES = frozenset({"", "zero_hyper_cot", "few_shot", "cot", "cot_hyper_bag"})


def build_paper_examples_prefix(
    task_name: str,
    encoding: str,
    *,
    cot: bool = False,
    bag: bool = False,
) -> str:
    """Build 2-shot task-matched demonstration examples in ``encoding``."""
    demos = _demo_specs(task_name)
    blocks: list[str] = []
    for i, (rec_like, question, reason, ans_tag) in enumerate(demos, 1):
        desc = encode_hypergraph_record(rec_like, encoding)
        bag_line = f"\n{HYPER_BAG_INSTRUCTION}" if bag else ""
        ans_line = f"{reason} {ans_tag}" if cot else ans_tag
        blocks.append(
            f"### Example {i}\n"
            f"## Graph\n{desc}{bag_line}\n\n"
            f"## Task\n{question}\n"
            f"Answer: {ans_line}"
        )
    return "\n\n".join(blocks)


def apply_paper_prompt_mode(
    graph_text: str,
    question: str,
    hint: str,
    answer_fmt: str,
    record: dict,
    view: str,
    mode: str,
) -> str:
    """Format a user message following an LLM4Hypergraph prompt framework."""
    if mode == "zero_hyper_cot":
        return (
            f"## Graph\n{graph_text}\n\n"
            f"## Task\n{question}\n\n"
            f"{hint}\n\n"
            f"{answer_fmt}\n\n"
            f"Reasoning guidance: {HYPER_COT_V3_INSTRUCTION}"
        )
    if mode in {"few_shot", "cot", "cot_hyper_bag"}:
        cot = mode in {"cot", "cot_hyper_bag"}
        bag = mode == "cot_hyper_bag"
        enc = view if view != "summary" else "N-Set"
        prefix = build_paper_examples_prefix(record["task"], enc, cot=cot, bag=bag)
        bag_line = f"\n{HYPER_BAG_INSTRUCTION}" if bag else ""
        return (
            f"{prefix}\n\n"
            f"### Target Problem\n"
            f"## Graph\n{graph_text}{bag_line}\n\n"
            f"## Task\n{question}\n\n"
            f"{hint}\n\n"
            f"{answer_fmt}"
        )
    return (
        f"## Graph\n{graph_text}\n\n"
        f"## Task\n{question}\n\n"
        f"{hint}\n\n"
        f"{answer_fmt}"
    )
