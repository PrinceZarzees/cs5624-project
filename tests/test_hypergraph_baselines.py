"""Tests for hypergraph baseline harnesses and sandbox hyperedge support."""

from graphharness.agent import (
    HG_BASELINE_A,
    HG_BASELINE_B_V2,
    get_harness,
    graph_summary,
    render_graph,
    run_agent,
)
from graphharness.data_loader import load_split
from graphharness.evaluate_answer import score_response
from graphharness.models import ScriptedModel
from graphharness.sandbox import PythonSandbox


def test_hypergraph_baselines_registered():
    a = get_harness("hg_baseline_a")
    b = get_harness("hg_baseline_b_v2")
    assert a.allow_tools is False
    assert a.graph_view == "N-Set"
    assert a.context_guard is True
    assert b.allow_tools is True
    assert b.graph_view == "summary"
    assert len(b.rules) >= 8


def test_hypergraph_render_views_and_summary():
    recs = load_split("val_small", "data/hypergraph")
    sp_rec = next(r for r in recs if r["task"] == "hg_shortest_path")
    iso_rec = next(r for r in recs if r["task"] == "hg_isomorphism")

    for view in ("summary", "N-Set", "HO-Neigh", "N-Pair"):
        txt = render_graph(sp_rec, view)
        assert len(txt) > 50
        iso_txt = render_graph(iso_rec, view)
        assert len(iso_txt) > 50

    summary = graph_summary(sp_rec)
    assert "hyperedges" in summary
    assert "Hyperedge arity" in summary
    msg_a = HG_BASELINE_A.user_message(sp_rec)
    assert "Tools are disabled" in msg_a
    assert "hyperedges in G" in msg_a
    msg_b = HG_BASELINE_B_V2.user_message(sp_rec)
    assert "hyperedge_map" in msg_b


def test_sandbox_exposes_hyperedges_single_and_pair():
    recs = load_split("val_small", "data/hypergraph")
    deg_rec = next(r for r in recs if r["task"] == "hg_hyperedge_degree")
    iso_rec = next(r for r in recs if r["task"] == "hg_isomorphism")

    with PythonSandbox(deg_rec) as sb:
        res = sb.run("print(len(hyperedges), len(hyperedge_map[params['hyperedge']]))")
        assert res.ok, res.stderr
        parts = res.stdout.strip().split()
        assert int(parts[0]) == len(deg_rec["graph"]["hyperedges"])
        assert int(parts[1]) == deg_rec["answer"]["degree"]

    with PythonSandbox(iso_rec) as sb:
        res = sb.run("print(len(hyperedges1), len(hyperedges2), len(hyperedge_map1), len(hyperedge_map2))")
        assert res.ok, res.stderr
        vals = [int(x) for x in res.stdout.strip().split()]
        assert vals[0] == len(iso_rec["graphs"][0]["hyperedges"])
        assert vals[1] == len(iso_rec["graphs"][1]["hyperedges"])


def test_hg_baseline_agent_loop_scripted():
    recs = load_split("val_small", "data/hypergraph")
    rec = next(r for r in recs if r["task"] == "hg_shared_vertices")
    expected = rec["answer"]["nodes"]

    model_a = ScriptedModel([f"<answer>[{', '.join(expected)}]</answer>"])
    res_a = run_agent(HG_BASELINE_A, model_a, rec)
    assert res_a.tool_calls == 0
    assert score_response(rec, res_a.response)["correct"]

    code = (
        "s = sorted(set(hyperedge_map[params['hyperedge1']]) & "
        "set(hyperedge_map[params['hyperedge2']]), key=lambda v: int(v[1:]))\n"
        "print(s)"
    )
    model_b = ScriptedModel([
        f"```python\n{code}\n```",
        f"<answer>[{', '.join(expected)}]</answer>",
    ])
    res_b = run_agent(HG_BASELINE_B_V2, model_b, rec)
    assert res_b.tool_calls == 1
    assert res_b.steps[0]["ok"] is True
    assert score_response(rec, res_b.response)["correct"]


def test_hypergraph_optimizer_format_and_meta_validation():
    from graphharness.meta_harness import MetaConfig, validate_meta
    from graphharness.optimizer import OptimizerConfig, format_example, validate_proposal
    from graphharness.runner import ProblemResult

    recs = load_split("val_small", "data/hypergraph")
    for task_name, key in (
        ("hg_connected_vertices", "nodes"),
        ("hg_hyperedge_degree", "degree"),
        ("hg_isomorphism", "exists"),
    ):
        rec = next(r for r in recs if r["task"] == task_name)
        pr = ProblemResult(id=rec["id"], task=rec["task"], split=rec["split"],
                           n_nodes=rec["meta"]["n_nodes"], response="",
                           score={"correct": False, "feasible": False}, record=rec)
        formatted = format_example(pr)
        assert f'"{key}"' in formatted

    cfg = OptimizerConfig(critic_style="hypergraph", freeze_graph_view=True)
    cand, _ = validate_proposal(
        {"system_prompt": HG_BASELINE_B_V2.system_prompt, "rules": HG_BASELINE_B_V2.rules, "graph_view": "N-Set"},
        HG_BASELINE_B_V2,
        cfg,
    )
    assert cand is not None and cand.graph_view == "summary"

    bad, reason = validate_meta(
        {"system_prompt": HG_BASELINE_B_V2.system_prompt, "rules": HG_BASELINE_B_V2.rules,
         "tool_preamble": "def broken(:\n  pass"},
        HG_BASELINE_B_V2,
        MetaConfig(critic_style="hypergraph"),
    )
    assert bad is None and "syntax error" in reason
