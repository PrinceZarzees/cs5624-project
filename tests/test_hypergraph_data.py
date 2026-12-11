"""Tests for LLM4Hypergraph dataset construction, encodings, and ground truth."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from graphharness.data_loader import load_jsonl, load_split, to_graphs
from graphharness.evaluate_answer import score_response
from graphharness.hypergraph_encoding import encode_hypergraph_record
from graphharness.hypergraph_tasks import (
    HYPERGRAPH_TASKS,
    are_hypergraphs_isomorphic,
    hypergraph_neighbors,
    hypergraph_shortest_path_length,
)
from graphharness.verify_data import truth_text, verify_all

REPO_ROOT = Path(__file__).resolve().parents[1]
LLM4HG_DIR = REPO_ROOT / "external" / "LLM4Hypergraph"
DATA_DIR = REPO_ROOT / "data" / "hypergraph"


def _import_build_script():
    scripts_dir = str(REPO_ROOT / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import build_hypergraph_data  # type: ignore
    return build_hypergraph_data


def test_hypergraph_manifest_and_splits_exist():
    manifest_path = DATA_DIR / "manifest.json"
    assert manifest_path.exists(), "data/hypergraph/manifest.json missing"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert set(manifest["tasks"]) == set(HYPERGRAPH_TASKS)
    expected_splits = {
        "train_small": (6, 25),
        "val_small": (6, 25),
        "test_small_fresh": (6, 25),
        "test_medium": (30, 80),
        "test_large": (100, 300),
    }
    for split, (lo, hi) in expected_splits.items():
        fname = f"{split}.jsonl"
        assert fname in manifest["files"]
        meta = manifest["files"][fname]
        assert meta["min_nodes"] >= lo
        assert meta["max_nodes"] <= hi
        assert (DATA_DIR / fname).exists()


def test_verify_all_hypergraph_data():
    report = verify_all(DATA_DIR)
    assert report["ok"] is True, report
    assert report["manifest_errors"] == []
    for s in report["splits"]:
        assert s["errors"] == [], s


def test_small_splits_disjoint():
    build_mod = _import_build_script()
    seen = {}
    for split in ("train_small", "val_small", "test_small_fresh"):
        for rec in load_jsonl(DATA_DIR / f"{split}.jsonl"):
            if rec["meta"]["n_nodes"] <= build_mod.DEDUP_MAX_NODES:
                k = build_mod._record_key(rec)
                assert k not in seen, f"{rec['id']} duplicates {seen[k]}"
                seen[k] = rec["id"]


def test_ground_truth_cross_check_against_llm4hypergraph():
    if str(LLM4HG_DIR) not in sys.path:
        sys.path.insert(0, str(LLM4HG_DIR))
    from hyper_graph import HyperGraph  # type: ignore

    for split in ("val_small", "test_medium", "test_large"):
        records = load_split(split, DATA_DIR)
        for rec in records:
            hg = rec["graph"]
            nodes = hg["nodes"]
            node_idx = {v: i for i, v in enumerate(nodes)}
            raw_edges = [[node_idx[v] for v in e] for e in hg["hyperedges"]]
            l4hg = HyperGraph(list(range(len(nodes))), raw_edges)

            # Verify NetworkX pairwise clique-expansion compatibility
            graphs = to_graphs(rec)
            assert len(graphs) == (2 if rec["task"] == "hg_isomorphism" else 1)

            # Verify truth_text scores as feasible + correct
            scored = score_response(rec, truth_text(rec))
            assert scored["parsed"] and scored["feasible"] and scored["correct"], (rec["id"], scored)

            t = rec["task"]
            p = rec["params"]
            a = rec["answer"]
            if t == "hg_hyperedge_count":
                assert a["count"] == len(l4hg.e[0])
            elif t == "hg_vertex_count":
                assert a["count"] == len(l4hg.v)
            elif t == "hg_vertex_degree":
                assert a["degree"] == len(l4hg.edges(node_idx[p["vertex"]]))
            elif t == "hg_vertex_connection":
                u, v = p["vertex1"], p["vertex2"]
                assert a["exists"] == any(u in e and v in e for e in hg["hyperedges"])
            elif t == "hg_connected_vertices":
                expected = [nodes[i] for i in sorted(l4hg.neighbor(node_idx[p["vertex"]]))]
                assert set(a["nodes"]) == set(expected)
            elif t == "hg_disconnected_vertices":
                nbrs = set(l4hg.neighbor(node_idx[p["vertex"]]))
                expected = {nodes[i] for i in range(len(nodes)) if i != node_idx[p["vertex"]] and i not in nbrs}
                assert set(a["nodes"]) == expected
            elif t == "hg_shortest_path":
                path = l4hg.short_path(node_idx[p["source"]], node_idx[p["target"]])
                expected_len = (len(path) - 1) if path is not None else -1
                assert a["length"] == expected_len
                assert hypergraph_shortest_path_length(hg, p["source"], p["target"]) == expected_len
            elif t == "hg_reachability":
                assert a["exists"] == l4hg.has_path(node_idx[p["source"]], node_idx[p["target"]])
            elif t == "hg_hyperedge_degree":
                emap = dict(zip(hg["hyperedge_names"], hg["hyperedges"]))
                assert a["degree"] == len(emap[p["hyperedge"]])
            elif t == "hg_vertexset_connection":
                s1, s2 = set(p["set1"]), set(p["set2"])
                assert a["exists"] == any(s1 <= set(e) and s2 <= set(e) for e in hg["hyperedges"])
            elif t == "hg_vertexset_in_hyperedge":
                vs = set(p["vertex_set"])
                assert a["exists"] == any(vs <= set(e) for e in hg["hyperedges"])
            elif t == "hg_hyperedge_in_hyperedge":
                sets = [set(e) for e in hg["hyperedges"]]
                expected = any(i != j and sets[i] <= sets[j] for i in range(len(sets)) for j in range(len(sets)))
                assert a["exists"] == expected
            elif t == "hg_shared_vertices":
                emap = dict(zip(hg["hyperedge_names"], hg["hyperedges"]))
                expected = set(emap[p["hyperedge1"]]) & set(emap[p["hyperedge2"]])
                assert set(a["nodes"]) == expected
            elif t == "hg_isomorphism":
                h_dict, g_dict = rec["graphs"]
                assert a["exists"] == are_hypergraphs_isomorphic(h_dict, g_dict)


def test_boolean_tasks_are_balanced():
    bool_tasks = [t for t, spec in HYPERGRAPH_TASKS.items() if spec.answer_kind == "boolean"]
    for split in ("val_small", "test_small_fresh", "test_medium", "test_large"):
        recs = load_split(split, DATA_DIR)
        for t in bool_tasks:
            sub = [r for r in recs if r["task"] == t]
            trues = sum(1 for r in sub if r["answer"]["exists"])
            assert 0 < trues < len(sub), f"{split}/{t} degenerate boolean balance: {trues}/{len(sub)}"


def test_encodings_work_across_all_scales():
    for split in ("val_small", "test_large"):
        recs = load_split(split, DATA_DIR)
        # Check one non-iso and one iso record across all 3 LLM4Hypergraph encodings
        sample_non_iso = next(r for r in recs if r["task"] == "hg_vertexset_in_hyperedge")
        sample_iso = next(r for r in recs if r["task"] == "hg_isomorphism")
        for style in ("N-Set", "HO-Neigh", "N-Pair"):
            t1 = encode_hypergraph_record(sample_non_iso, style=style)
            t2 = encode_hypergraph_record(sample_iso, style=style)
            assert "v0" in t1 and "e0" in t1
            assert "H" in t2 and "G" in t2


def test_reproducibility(tmp_path):
    build_mod = _import_build_script()
    cfg = {
        "seed": 123,
        "tasks": ["hg_hyperedge_count", "hg_vertexset_in_hyperedge", "hg_isomorphism"],
        "splits": {
            "train_small": {"n_range": [6, 12], "per_task": 3},
            "test_medium": {"n_range": [30, 40], "per_task": 2},
        },
    }
    cfg_path = tmp_path / "cfg.json"
    cfg_path.write_text(json.dumps(cfg))
    out_a = tmp_path / "a"
    out_b = tmp_path / "b"
    build_mod.main(["--config", str(cfg_path), "--out", str(out_a)])
    build_mod.main(["--config", str(cfg_path), "--out", str(out_b)])
    assert (out_a / "manifest.json").read_bytes() == (out_b / "manifest.json").read_bytes()
    for split in cfg["splits"]:
        assert (out_a / f"{split}.jsonl").read_bytes() == (out_b / f"{split}.jsonl").read_bytes()
