"""gh3 T4 component fields: max_tokens, enable_thinking, plan_first,
example_trajectory, text_view_max_nodes, self-consistency (n_samples/vote)."""

import json

import networkx as nx
import pytest

from graphharness.agent import (
    BASELINE_A,
    BASELINE_B_V2,
    BASELINE_C_SCALE,
    PLAN_FIRST_HINT,
    Harness,
    answer_key,
    prepare_messages,
    run_agent,
    select_answer,
    split_thinking,
    verify_candidate,
)
from graphharness.evaluate_answer import score_response
from graphharness.models import ChatResult, ScriptedModel, _parse_chat_response
from graphharness.runner import _harness_hash, run_experiment
from graphharness.tasks import get_task

BASE_JSON = "results/qwen3-14b/gh3/harnesses/baselines/baseline_c_scale_nolib.json"
NEW_FIELDS = ("max_tokens", "enable_thinking", "plan_first", "example_trajectory",
              "text_view_max_nodes", "n_samples", "vote", "sample_temperature",
              "nolib_hint")


def solved(task, nodes, edges, params=None, rid=None):
    G = nx.Graph()
    G.add_nodes_from(nodes)
    G.add_edges_from(edges)
    return {
        "id": rid or f"{task}/test/00000", "task": task, "split": "test",
        "graph": {"directed": False, "nodes": list(nodes), "edges": [list(e) for e in edges]},
        "params": params or {}, "question": f"Solve {task}.",
        "answer": get_task(task).solve(G, params or {}), "meta": {},
    }


def path_record(n=6):
    return solved("shortest_path", range(1, n + 1), [(i, i + 1) for i in range(1, n)],
                  {"source": 1, "target": n})


class KwargsModel:
    """Scripted replies; records every request's kwargs."""

    def __init__(self, replies, raw=None):
        self.replies = list(replies)
        self.raw = raw
        self.name = "kw"
        self.calls = []
        self.max_tokens = 768

    def chat(self, messages, **kwargs):
        self.calls.append((list(messages), dict(kwargs)))
        text = self.replies.pop(0)
        raw = self.raw(text) if self.raw else None
        return ChatResult(text=text if raw is None else
                          (raw["choices"][0]["message"].get("content") or
                           raw["choices"][0]["message"].get("reasoning_content") or ""),
                          raw=raw, model=self.name)


# --------------------------------------------------------------------------
# serialization: defaults leave existing harnesses untouched
# --------------------------------------------------------------------------

def test_hashes_and_dicts_unchanged_at_defaults():
    assert _harness_hash(BASELINE_A) == "4bced3e9f57fcc53"
    assert _harness_hash(BASELINE_B_V2) == "c04118f6014ec649"
    # hashes computed before the T4 fields existed
    hashes = {"baseline_a_py_nolib": "f3dd82ed907dedd2",
              "baseline_b_v2_py_nolib": "3c9e604adf3a8192",
              "baseline_c_scale_nolib": "303cbfcb0738bd9d",
              "ref_fullnx_c_scale": "8f3f1dda1520f12a"}
    for name, digest in hashes.items():
        assert _harness_hash(Harness.load(
            f"results/qwen3-14b/gh3/harnesses/baselines/{name}.json")) == digest
    h = Harness.load(BASE_JSON)
    for k in NEW_FIELDS:
        assert k not in h.to_dict()
    assert h.chat_kwargs() == {}


def test_new_fields_roundtrip(tmp_path):
    h = Harness.load(BASE_JSON).copy(
        max_tokens=2048, enable_thinking=True, plan_first=True,
        example_trajectory="ex", text_view_max_nodes=50, n_samples=3, vote="retry",
        sample_temperature=0.6, nolib_hint=True)
    p = tmp_path / "h.json"
    h.save(p)
    back = Harness.load(p)
    assert back.to_dict() == h.to_dict()
    for k in NEW_FIELDS:
        assert k in back.to_dict()
    assert back.chat_kwargs() == {"max_tokens": 2048,
                                  "chat_template_kwargs": {"enable_thinking": True}}


def test_invalid_values():
    for bad in ({"max_tokens": -1}, {"n_samples": 0}, {"vote": "best"},
                {"text_view_max_nodes": -5}):
        with pytest.raises(ValueError):
            Harness(name="x", system_prompt="s", **bad)


# --------------------------------------------------------------------------
# request kwargs, thinking mode
# --------------------------------------------------------------------------

def test_default_requests_send_no_extra_kwargs():
    m = KwargsModel(["<answer>[1, 2, 3, 4, 5, 6]</answer>"])
    run_agent(Harness.load(BASE_JSON), m, path_record())
    assert m.calls[0][1] == {"temperature": 0.0}


def test_max_tokens_and_thinking_are_sent():
    m = KwargsModel(["<think>x</think><answer>[1, 2, 3, 4, 5, 6]</answer>"])
    h = Harness.load(BASE_JSON).copy(max_tokens=4096, enable_thinking=True)
    run_agent(h, m, path_record())
    assert m.calls[0][1] == {"temperature": 0.0, "max_tokens": 4096,
                             "chat_template_kwargs": {"enable_thinking": True}}


def test_harness_max_tokens_sets_context_budget(monkeypatch):
    monkeypatch.setenv("GRAPH_HARNESS_TOKENIZER", "heuristic")
    monkeypatch.setenv("MAX_MODEL_LEN", "32768")
    m = KwargsModel([])
    _, meta = prepare_messages(Harness.load(BASE_JSON), path_record(), m)
    assert meta["context_budget"] == 32768 - 768 - 512
    _, meta = prepare_messages(Harness.load(BASE_JSON).copy(max_tokens=8192), path_record(), m)
    assert meta["context_budget"] == 32768 - 8192 - 512


def test_split_thinking_variants():
    assert split_thinking("<think>a ```python\nx\n```</think>\n\nhello") == \
        ("hello", "a ```python\nx\n```")
    # template pre-filled <think>: only the closing tag is generated
    assert split_thinking("reasoning\n</think>\n<answer>[1]</answer>") == \
        ("<answer>[1]</answer>", "reasoning")
    # cut off while thinking: nothing visible
    assert split_thinking("<think>long ```python\nprint(1)\n```") == \
        ("", "long ```python\nprint(1)\n```")
    assert split_thinking("plain reply") == ("plain reply", "")
    # vLLM reasoning parser: reasoning separate, content null while thinking
    raw = {"choices": [{"message": {"content": None, "reasoning_content": "deep"}}]}
    res = _parse_chat_response(raw, "m")
    assert res.text == "deep"
    assert split_thinking(res.text, res) == ("", "deep")
    raw = {"choices": [{"message": {"content": "<answer>[1]</answer>",
                                    "reasoning_content": "deep"}}]}
    res = _parse_chat_response(raw, "m")
    assert split_thinking(res.text, res) == ("<answer>[1]</answer>", "deep")


def test_thinking_is_not_parsed_or_kept_in_context():
    r = path_record()
    h = Harness.load(BASE_JSON).copy(enable_thinking=True)
    m = KwargsModel([
        "<think>maybe ```python\nprint('THINK')\n``` or <answer>[9]</answer></think>\n"
        "```python\nprint([1, 2, 3, 4, 5, 6])\n```",
        "<think>done</think><answer>[1, 2, 3, 4, 5, 6]</answer>",
    ])
    res = run_agent(h, m, r)
    assert res.steps[0]["code"].strip() == "print([1, 2, 3, 4, 5, 6])"
    assert "THINK" not in res.steps[0]["stdout"]
    assert res.steps[0]["thinking"].startswith("maybe")
    second_request = m.calls[1][0]
    assert all("<think>" not in str(msg["content"]) and "THINK" not in str(msg["content"])
               for msg in second_request if msg["role"] == "assistant")
    assert score_response(r, res.response)["correct"]
    assert res.meta["thinking_chars"] > 0


def test_thinking_cut_off_gets_a_nudge():
    r = path_record()
    h = Harness.load(BASE_JSON).copy(enable_thinking=True)

    def raw(text):
        fr = "length" if "</think>" not in text else "stop"
        return {"choices": [{"message": {"content": text}, "finish_reason": fr}]}
    m = KwargsModel(["<think>endless ```python\nprint(1)\n```",
                     "<think>ok</think><answer>[1, 2, 3, 4, 5, 6]</answer>"], raw=raw)
    res = run_agent(h, m, r)
    assert res.steps[0]["action"] == "none" and "code" not in res.steps[0]
    assert "cut off" in m.calls[1][0][-1]["content"]
    assert score_response(r, res.response)["correct"]


# --------------------------------------------------------------------------
# prompt components
# --------------------------------------------------------------------------

def test_plan_first_and_example_in_prompt():
    h = Harness.load(BASE_JSON)
    assert PLAN_FIRST_HINT not in h.user_message(path_record())
    hp = h.copy(plan_first=True, example_trajectory="EXAMPLE-TRAJ")
    assert PLAN_FIRST_HINT in hp.user_message(path_record())
    assert hp.system_message().rstrip().endswith("EXAMPLE-TRAJ")
    assert "Worked example" in hp.system_message()
    assert "Worked example" not in h.system_message()


def test_text_view_only_on_small_graphs():
    h = Harness.load(BASE_JSON).copy(graph_view="edge_list", text_view_max_nodes=10)
    small, big = path_record(6), path_record(30)
    msgs, meta = prepare_messages(h, small)
    assert "1 2" in msgs[1]["content"] or "(1, 2)" in msgs[1]["content"] or meta["view_used"] == "edge_list"
    assert meta["view_used"] == "edge_list"
    msgs, meta = prepare_messages(h, big)
    assert meta["view_used"] == "summary" and "full edge list is not shown" in msgs[1]["content"]
    # without the guard the same rule applies
    msgs, _ = prepare_messages(h.copy(context_guard=False), big)
    assert "full edge list is not shown" in msgs[1]["content"]


# --------------------------------------------------------------------------
# verification and voting (no ground truth)
# --------------------------------------------------------------------------

def test_verify_candidate_uses_no_ground_truth():
    r = path_record()
    r_no_truth = dict(r, answer=None)
    for resp in ("<answer>[1, 2, 3, 4, 5, 6]</answer>", "<answer>[1, 3]</answer>",
                 "<answer>[]</answer>", "garbage"):
        assert verify_candidate(r, resp) == verify_candidate(r_no_truth, resp)
    assert verify_candidate(r, "<answer>[1, 2, 3, 4, 5, 6]</answer>") == (2, -5.0)
    assert verify_candidate(r, "<answer>[1, 3, 4, 5, 6]</answer>")[0] == 0
    assert verify_candidate(r, "<answer>[]</answer>")[0] == 1
    assert verify_candidate(r, "no list")[0] == 0


def test_verify_candidate_tasks():
    tri = [(0, 1), (1, 2), (2, 0), (2, 3), (4, 5)]
    cyc = solved("cycle_detection", range(6), tri)
    assert verify_candidate(cyc, "<answer>[0, 1, 2]</answer>")[0] == 2
    assert verify_candidate(cyc, "<answer>[0, 1, 2, 3]</answer>")[0] == 0
    mc = solved("max_clique", range(6), tri)
    assert verify_candidate(mc, "<answer>[0, 1, 2]</answer>") == (2, 3.0)
    assert verify_candidate(mc, "<answer>[2, 3]</answer>") == (2, 2.0)
    assert verify_candidate(mc, "<answer>[1, 3]</answer>")[0] == 0
    cc = solved("connected_components", range(6), tri)
    assert verify_candidate(cc, "<answer>[0, 4]</answer>") == (2, 2.0)
    assert verify_candidate(cc, "<answer>[0, 3]</answer>")[0] == 0
    dia = solved("diameter", range(4), [(0, 1), (1, 2), (2, 0), (2, 3)])
    assert verify_candidate(dia, "<answer>[0, 2, 3]</answer>") == (2, 2.0)
    assert verify_candidate(dia, "<answer>[0, 1, 2, 3]</answer>")[0] == 0  # not shortest
    # tasks without a checker: readable answers are tier 1
    ec = solved("edge_count", range(4), [(0, 1)])
    assert verify_candidate(ec, "<answer>1</answer>") == (1, 0.0)


def test_select_answer_verified_vs_majority():
    mc = solved("max_clique", range(6), [(0, 1), (1, 2), (2, 0), (2, 3), (4, 5)])
    responses = ["<answer>[2, 3]</answer>", "<answer>[3, 2]</answer>",
                 "<answer>[0, 1, 2]</answer>"]
    assert answer_key(mc, responses[0]) == answer_key(mc, responses[1])
    best, info = select_answer(mc, responses, "majority")
    assert best == 0 and info[0]["votes"] == 2
    best, _ = select_answer(mc, responses, "verified")
    assert best == 2
    # an infeasible majority loses to a feasible minority under "verified"
    responses = ["<answer>[1, 3]</answer>", "<answer>[1, 3]</answer>", "<answer>[2, 3]</answer>"]
    assert select_answer(mc, responses, "verified")[0] == 2
    assert select_answer(mc, responses, "majority")[0] == 0


def test_self_consistency_runs_and_votes():
    r = solved("max_clique", range(6), [(0, 1), (1, 2), (2, 0), (2, 3), (4, 5)])
    h = Harness.load(BASE_JSON).copy(n_samples=3, vote="verified", sample_temperature=0.7)
    m = KwargsModel(["<answer>[2, 3]</answer>", "<answer>[4, 5]</answer>",
                     "<answer>[0, 1, 2]</answer>"])
    res = run_agent(h, m, r)
    assert [c[1]["temperature"] for c in m.calls] == [0.0, 0.7, 0.7]
    assert score_response(r, res.response)["correct"]
    assert res.meta["samples_used"] == 3 and res.meta["chosen_sample"] == 3
    assert res.meta["vote_changed"] is True
    assert {s["sample"] for s in res.steps} == {1, 2, 3}


def test_retry_stops_at_first_verified_answer():
    r = path_record()
    h = Harness.load(BASE_JSON).copy(n_samples=3, vote="retry")
    m = KwargsModel(["<answer>[1, 2, 3, 4, 5, 6]</answer>"])
    res = run_agent(h, m, r)
    assert len(m.calls) == 1 and res.meta["samples_used"] == 1
    m = KwargsModel(["<answer>[]</answer>", "<answer>[1, 3, 6]</answer>",
                     "<answer>[1, 2, 3, 4, 5, 6]</answer>"])
    res = run_agent(h, m, r)
    assert len(m.calls) == 3 and score_response(r, res.response)["correct"]


def test_runner_reports_vote_counts(tmp_path, monkeypatch):
    import graphharness.runner as runner
    recs = [path_record()]
    monkeypatch.setattr(runner, "load_split", lambda *a, **k: recs)
    h = Harness.load(BASE_JSON).copy(n_samples=2, vote="majority")
    m = KwargsModel(["<answer>[1, 2, 3, 4, 5, 6]</answer>"] * 2)
    out = run_experiment(h, m, split="val", out_dir=tmp_path / "o", quiet=True)
    assert out["overall"]["accuracy"] == 1.0
    assert out["harness_meta"]["samples_used_mean"] == 2
    assert out["harness_meta"]["vote_changed"] == 0


def test_nolib_hint_names_real_objects():
    r = path_record()
    h = Harness.load("results/qwen3-14b/gh3/harnesses/baselines/baseline_a_py_nolib.json")
    assert "inspect `G`" in h.user_message(r)
    assert "nolib_hint" not in h.to_dict()
    fixed = h.copy(nolib_hint=True)
    assert "inspect `G`" not in fixed.user_message(r)
    assert "`adj`, `edge_list`, `nodes` and `params`" in fixed.user_message(r)
    # no effect when NetworkX is available
    assert "inspect `G`" in BASELINE_A.copy(nolib_hint=True).user_message(r)
