"""Tests for all 7 LLM4Hypergraph encodings, paper prompt modes, and published table data."""

from __future__ import annotations

from graphharness.agent import (
    HARNESSES,
    HG_BASELINE_A,
    get_harness,
    render_graph,
    run_agent,
)
from graphharness.data_loader import load_split
from graphharness.evaluate_answer import score_response
from graphharness.hypergraph_encoding import HYPERGRAPH_ENCODERS
from graphharness.models import ScriptedModel
from graphharness.paper_baselines import (
    HYPER_BAG_INSTRUCTION,
    HYPER_COT_V3_INSTRUCTION,
    PAPER_ALL_TASKS,
    PAPER_FRAMEWORKS,
    PAPER_LANGUAGES,
    PAPER_QWEN_LONG_RESULTS,
    build_paper_examples_prefix,
    summarize_paper_configs,
)


def test_all_seven_llm4hypergraph_encodings_render_single_pair_and_large():
    assert set(HYPERGRAPH_ENCODERS) == {
        "N-Set",
        "HO-Neigh",
        "HO-Inc",
        "Inc-Mat",
        "N-Pair",
        "LO-Inc",
        "Adj-Mat",
    }
    small = load_split("val_small", "data/hypergraph")
    sp_rec = next(r for r in small if r["task"] == "hg_shortest_path")
    iso_rec = next(r for r in small if r["task"] == "hg_isomorphism")
    large = load_split("test_large", "data/hypergraph")
    large_rec = next(r for r in large if not r.get("graphs") and len(r["graph"]["nodes"]) > 200)

    for enc in HYPERGRAPH_ENCODERS:
        s_txt = render_graph(sp_rec, enc)
        assert len(s_txt) > 30
        iso_txt = render_graph(iso_rec, enc)
        assert "H" in iso_txt and "G" in iso_txt
        if enc not in {"Inc-Mat", "Adj-Mat"}:
            l_txt = render_graph(large_rec, enc)
            assert "v200" in l_txt


def test_paper_harnesses_and_prompt_modes_across_all_tasks():
    paper_names = [
        "hg_paper_zero_hyper_cot_ho_inc",
        "hg_paper_zero_hyper_cot_ho_neigh",
        "hg_paper_zero_hyper_cot_n_set",
        "hg_paper_cot_hyper_bag_ho_inc",
        "hg_paper_cot_hyper_bag_n_set",
        "hg_paper_zero_hyper_cot_lo_inc",
    ]
    for name in paper_names:
        assert name in HARNESSES
        h = get_harness(name)
        assert h.allow_tools is False
        assert h.context_guard is True
        assert h.copy().to_dict() == h.to_dict()

    # Existing harness serialization remains unchanged
    assert "paper_prompt_mode" not in HG_BASELINE_A.to_dict()

    val = load_split("val_small", "data/hypergraph")
    seen_tasks = set()
    for rec in val:
        t = rec["task"]
        if t in seen_tasks:
            continue
        seen_tasks.add(t)

        msg_cot = get_harness("hg_paper_zero_hyper_cot_ho_inc").user_message(rec)
        assert HYPER_COT_V3_INSTRUCTION in msg_cot

        msg_bag = get_harness("hg_paper_cot_hyper_bag_n_set").user_message(rec)
        assert HYPER_BAG_INSTRUCTION in msg_bag
        assert "### Example 1" in msg_bag and "### Example 2" in msg_bag
        assert "<answer>" in msg_bag

        prefix = build_paper_examples_prefix(t, "HO-Inc", cot=True, bag=True)
        assert "### Example 2" in prefix

    assert len(seen_tasks) == 14


def test_paper_harness_scripted_loop():
    val = load_split("val_small", "data/hypergraph")
    rec = next(r for r in val if r["task"] == "hg_hyperedge_degree")
    h = get_harness("hg_paper_zero_hyper_cot_ho_inc")
    model = ScriptedModel([f"<answer>{rec['answer']['degree']}</answer>"])
    res = run_agent(h, model, rec)
    assert res.tool_calls == 0
    assert score_response(rec, res.response)["correct"]


def test_published_paper_results_integrity():
    assert len(PAPER_ALL_TASKS) == 15
    for fw in PAPER_FRAMEWORKS:
        for lang in PAPER_LANGUAGES:
            vals = PAPER_QWEN_LONG_RESULTS[fw][lang]
            assert len(vals) == 15

    # Verify Table 2 "Overall Avg." across all 35 configs for the 8 low-order tasks
    expected_lo_overall = [83.4, 97.3, 63.4, 91.0, 86.6, 63.5, 52.1, 31.7]
    for col_idx, exp in enumerate(expected_lo_overall):
        vals = [
            PAPER_QWEN_LONG_RESULTS[fw][lang][col_idx]
            for fw in PAPER_FRAMEWORKS
            for lang in PAPER_LANGUAGES
        ]
        assert abs(sum(vals) / len(vals) - exp) < 0.15

    ranked = summarize_paper_configs()
    assert len(ranked) == 35
    assert ranked[0]["framework"] == "ZERO-HYPER-COT"
    assert ranked[0]["language"] == "HO-Inc"
    assert round(ranked[0]["avg_14"], 2) == 85.11
