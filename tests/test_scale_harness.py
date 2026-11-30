"""Scale components: context guard, reduced view, answer file, never_empty,
verify helpers, size-aware rules (E16/E17)."""

import json
import random
import re

import networkx as nx
import pytest

from graphharness.agent import (
    BASELINE_A,
    BASELINE_B,
    BASELINE_B_V2,
    BASELINE_C_SCALE,
    HARNESSES,
    SIZE_AWARE_RULES,
    Harness,
    _BASELINE_B_V2_RULES,
    _fit_context,
    answer_parse_problem,
    prepare_messages,
    run_agent,
)
from graphharness.context_guard import TokenCounter, context_budget, heuristic_tokens
from graphharness.evaluate_answer import score_response
from graphharness.models import CallableModel, ChatResult, ScriptedModel
from graphharness.reduction import greedy_clique_lower_bound, reduce_graph, render_reduced
from graphharness.runner import _harness_hash, run_experiment
from graphharness.sandbox import PythonSandbox, harness_helper_code
from graphharness.tasks import get_task


def rec(task, nodes, edges, params=None, answer=None, rid=None):
    return {
        "id": rid or f"{task}/test/00000",
        "task": task,
        "split": "test",
        "graph": {"directed": False, "nodes": list(nodes), "edges": [list(e) for e in edges]},
        "params": params or {},
        "question": f"Solve {task}.",
        "answer": answer,
        "meta": {},
    }


def solved(task, nodes, edges, params=None, rid=None):
    G = nx.Graph()
    G.add_nodes_from(nodes)
    G.add_edges_from(edges)
    t = get_task(task)
    return rec(task, nodes, edges, params, t.solve(G, params or {}), rid)


def path_record(n=6):
    return solved("shortest_path", range(1, n + 1), [(i, i + 1) for i in range(1, n)],
                  {"source": 1, "target": n})


# --------------------------------------------------------------------------
# hash stability and serialization
# --------------------------------------------------------------------------

def test_existing_harness_hashes_unchanged():
    assert _harness_hash(BASELINE_A) == "4bced3e9f57fcc53"
    assert _harness_hash(BASELINE_B) == "50efa2281573a74e"
    assert _harness_hash(BASELINE_B_V2) == "c04118f6014ec649"
    text = Harness.load("results/qwen3-14b/harness_study/harnesses/tool_access/baseline_a_text.json")
    assert _harness_hash(text) == "a99faa84278fa965"


def test_new_fields_omitted_when_default():
    for h in (BASELINE_A, BASELINE_B, BASELINE_B_V2):
        d = h.to_dict()
        for key in ("context_guard", "answer_file", "size_aware", "never_empty",
                    "verify_helpers", "reduced_style", "context_budget_tokens"):
            assert key not in d


def test_scale_harness_roundtrip(tmp_path):
    p = tmp_path / "h.json"
    BASELINE_C_SCALE.save(p)
    h = Harness.load(p)
    assert h.to_dict() == BASELINE_C_SCALE.to_dict()
    assert h.answer_file and h.size_aware and h.never_empty and h.verify_helpers
    assert h.context_guard
    assert "baseline_c_scale" in HARNESSES


def test_scale_jsons_differ_by_one_flag():
    base = Harness.load("results/qwen3-14b/harness_study/harnesses/scale/baseline_c_scale.json").to_dict()
    flags = {"no_answer_file": "answer_file", "no_size_aware": "size_aware",
             "no_never_empty": "never_empty", "no_verify": "verify_helpers"}
    for suffix, flag in flags.items():
        h = Harness.load(f"results/qwen3-14b/harness_study/harnesses/scale/baseline_c_scale_{suffix}.json")
        assert getattr(h, flag) is False
        d = h.to_dict()
        diff = {k for k in set(base) | set(d) if base.get(k) != d.get(k)}
        assert diff == {"name", "notes", flag}
    for name in ("text_guard", "text_reduced"):
        h = Harness.load(f"results/qwen3-14b/harness_study/harnesses/decomp/{name}.json")
        assert not h.allow_tools and h.context_guard
    assert Harness.load("results/qwen3-14b/harness_study/harnesses/decomp/text_reduced.json").graph_view == "reduced"


def test_invalid_combinations():
    with pytest.raises(ValueError):
        Harness(name="x", system_prompt="s", allow_tools=False, graph_view="edge_list",
                answer_file=True)
    with pytest.raises(ValueError):
        Harness(name="x", system_prompt="s", reduced_style="summary")
    Harness(name="x", system_prompt="s", allow_tools=False, graph_view="reduced")


# --------------------------------------------------------------------------
# size_aware / verify / never_empty prompt components
# --------------------------------------------------------------------------

def test_size_aware_rules_replace_heuristic_rules():
    rules = BASELINE_C_SCALE.effective_rules()
    from graphharness.agent import _SIZE_AWARE_DROPS
    assert len(_SIZE_AWARE_DROPS) == 4 and not any(r in _SIZE_AWARE_DROPS for r in rules)
    assert not any("use a heuristic" in r or "all_pairs" in r for r in rules)
    assert all(r in rules for r in SIZE_AWARE_RULES)
    off = BASELINE_C_SCALE.copy(size_aware=False, verify_helpers=False, never_empty=False)
    assert off.effective_rules() == list(_BASELINE_B_V2_RULES)
    # the plain v2 harness renders exactly as before
    assert BASELINE_B_V2.effective_rules() == list(_BASELINE_B_V2_RULES)


def test_scale_prompt_mentions_components():
    r = path_record()
    sm = BASELINE_C_SCALE.system_message()
    assert "save_answer" in sm and "check_clique" in sm and "Always finish" in sm
    um = BASELINE_C_SCALE.user_message(r)
    assert "Scale: 6 nodes, 5 edges" in um and "30 s" in um and "16 KB" in um
    plain = BASELINE_B_V2.user_message(r)
    assert "Scale:" not in plain
    no_af = BASELINE_C_SCALE.copy(answer_file=False, verify_helpers=False)
    assert "save_answer" not in no_af.system_message()
    assert "check_clique" not in no_af.system_message()


# --------------------------------------------------------------------------
# context guard
# --------------------------------------------------------------------------

class Budget:
    name = "fake"
    max_tokens = 768


def test_context_budget_default_and_override(monkeypatch):
    monkeypatch.delenv("GRAPH_HARNESS_MAX_MODEL_LEN", raising=False)
    monkeypatch.delenv("MAX_MODEL_LEN", raising=False)
    monkeypatch.delenv("GRAPH_HARNESS_CONTEXT_MARGIN", raising=False)
    assert context_budget(0, Budget()) == 32768 - 768 - 512
    assert context_budget(1234, Budget()) == 1234
    monkeypatch.setenv("MAX_MODEL_LEN", "16384")
    assert context_budget(0, Budget()) == 16384 - 768 - 512


def test_heuristic_counts_digits_individually():
    text = "\n".join(f"{i} - {i * 7 % 1999}" for i in range(1000))
    digits = sum(c.isdigit() for c in text)
    assert heuristic_tokens(text) >= digits
    assert TokenCounter().count_messages([{"role": "user", "content": "hi"}]) > 0


def tail_record(n=300):
    """A long path with one triangle at the end: big text, tiny 2-core."""
    edges = [(i, i + 1) for i in range(n - 1)] + [(n - 1, n - 3)]
    return solved("cycle_detection", range(n), edges)


def big_record(n=300):
    edges = [(i, i + 1) for i in range(n - 1)] + [(i, i + 2) for i in range(0, n - 2, 3)]
    return solved("cycle_detection", range(n), edges)


def test_guard_tools_text_view_falls_back_to_summary():
    h = BASELINE_B_V2.copy(graph_view="edge_list", context_guard=True, context_budget_tokens=3000)
    msgs, meta = prepare_messages(h, big_record())
    assert msgs is not None
    assert meta["view_used"] == "summary" and meta["context_fallback"] is True
    assert "The full edge list is not shown" in msgs[1]["content"]
    assert meta["prompt_tokens_est"] <= 3000
    # without the guard the same harness renders the full edge list
    msgs2, meta2 = prepare_messages(h.copy(context_guard=False), big_record())
    assert meta2 == {} and "Edges (one per line" in msgs2[1]["content"]


def test_guard_notools_falls_back_to_reduced_then_overflow():
    base = Harness.load("results/qwen3-14b/harness_study/harnesses/tool_access/baseline_a_text.json")
    r = tail_record()
    h = base.copy(context_guard=True, context_budget_tokens=1500)
    msgs, meta = prepare_messages(h, r)
    assert meta["view_used"] == "reduced" and meta["context_fallback"]
    assert meta["reduction"]["reduction"] == "2core"
    assert "Reduction applied by the harness" in msgs[1]["content"]
    # fits: no fallback, prompt identical to the unguarded harness
    roomy = base.copy(context_guard=True, context_budget_tokens=10**6)
    msgs_r, meta_r = prepare_messages(roomy, r)
    assert meta_r["view_used"] == "adjacency_list" and not meta_r["context_fallback"]
    assert msgs_r == prepare_messages(base, r)[0]
    # nothing fits: clean overflow, the model is never called
    tiny = base.copy(context_guard=True, context_budget_tokens=50)
    model = ScriptedModel([])
    result = run_agent(tiny, model, r)
    assert result.stopped_reason == "context_overflow" and result.response == ""
    assert result.meta["context_overflow"] and model.calls == []


def test_guard_notools_overflow_scored_as_context_overflow(tmp_path):
    base = Harness.load("results/qwen3-14b/harness_study/harnesses/tool_access/baseline_a_text.json")
    r = big_record()
    r["split"] = "tiny"
    data = tmp_path / "data"
    data.mkdir()
    (data / "tiny.jsonl").write_text(json.dumps(r) + "\n")
    tiny = base.copy(context_guard=True, context_budget_tokens=50)
    out = tmp_path / "out"
    payload = run_experiment(tiny, ScriptedModel([]), split="tiny", out_dir=out,
                             data_dir=data, quiet=True)
    assert payload["errors"] == 0
    score = json.loads((out / "scores.jsonl").read_text().splitlines()[0])
    assert score["note"] == "context_overflow"
    assert score["harness_meta"]["context_overflow"] is True
    assert payload["harness_meta"]["context_overflow"] == 1


def test_fit_context_elides_old_observations():
    counter = TokenCounter()
    msgs = [{"role": "system", "content": "s"}, {"role": "user", "content": "problem"}]
    for i in range(6):
        msgs.append({"role": "assistant", "content": "```python\nprint(1)\n```"})
        msgs.append({"role": "user", "content": "x " * 2000})
    total = counter.count_messages(msgs)
    fits, elided = _fit_context(msgs, counter, total // 2)
    assert fits and elided >= 1
    assert msgs[1]["content"] == "problem" and msgs[-1]["content"].startswith("x ")


# --------------------------------------------------------------------------
# reductions
# --------------------------------------------------------------------------

def test_shortest_path_reduction_prunes_pendants_and_other_components():
    # path 1-2-3-4 with a cycle 2-5-3, pendant tree at 3 (6-7), other component 8-9
    edges = [(1, 2), (2, 3), (3, 4), (2, 5), (5, 3), (3, 6), (6, 7), (8, 9)]
    r = solved("shortest_path", range(1, 10), edges, {"source": 1, "target": 4})
    red = reduce_graph(r)
    H = red["graph"]
    assert set(H) == {1, 2, 3, 4, 5}
    assert red["stats"]["reveals"] == "none"
    assert nx.shortest_path_length(H, 1, 4) == r["answer"]["length"]
    # disconnected source/target would reveal the answer: flagged
    r2 = rec("shortest_path", range(1, 10), edges, {"source": 1, "target": 8})
    assert reduce_graph(r2)["stats"]["reveals"] == "answer"


def test_reachability_reduction_keeps_both_components_without_pruning():
    # two tree components (s in one, t in the other) and a third component
    edges = [(1, 2), (2, 3), (3, 10), (4, 5), (5, 6), (7, 8)]
    r = rec("reachability", range(1, 11), edges, {"source": 1, "target": 4})
    red = reduce_graph(r)
    assert set(red["graph"]) == {1, 2, 3, 10, 4, 5, 6}   # trees intact, 7-8 dropped
    assert red["stats"]["reveals"] == "none"
    assert red["components"] is None   # one piece: splitting would reveal
    text, _ = render_reduced(r)
    assert "Component" not in text and "one component or two is for you to decide" in text
    # connected case renders the same way
    r3 = rec("reachability", range(1, 11), edges + [(3, 4)], {"source": 1, "target": 4})
    assert reduce_graph(r3)["stats"]["reveals"] == "none"


def test_cycle_reduction_two_core_and_reveal_flags():
    tree = rec("cycle_detection", range(6), [(0, 1), (1, 2), (1, 3), (3, 4), (4, 5)])
    red = reduce_graph(tree)
    assert red["graph"].number_of_nodes() == 0 and red["stats"]["reveals"] == "answer"
    assert "The reduced graph is empty." in render_reduced(tree)[0]
    tail = rec("cycle_detection", range(6), [(0, 1), (1, 2), (2, 0), (2, 3), (3, 4), (4, 5)])
    red = reduce_graph(tail)
    assert set(red["graph"]) == {0, 1, 2} and red["stats"]["reveals"] == "decision"


def test_max_clique_reduction_kcore():
    k4 = [(a, b) for a in range(4) for b in range(a + 1, 4)]
    tree = [(3, 10), (10, 11), (11, 12), (12, 13), (10, 14)]
    r = solved("max_clique", list(range(4)) + list(range(10, 15)), k4 + tree)
    red = reduce_graph(r)
    assert set(red["graph"]) == {0, 1, 2, 3}
    assert red["stats"]["reveals"] == "answer"   # only the clique is left
    # two separated K4s plus a triangle-rich part: no single complete component left
    k4b = [(a + 20, b + 20) for a, b in k4]
    r2 = solved("max_clique", list(range(4)) + list(range(20, 24)) + list(range(10, 15)),
                k4 + k4b + tree)
    red2 = reduce_graph(r2)
    assert red2["stats"]["reveals"] == "none" and red2["stats"]["components_after"] == 2
    assert greedy_clique_lower_bound(nx.complete_graph(5)) == 5


def test_diameter_reduction_drops_surplus_twins():
    star = rec("diameter", range(8), [(0, i) for i in range(1, 8)])
    red = reduce_graph(star)
    assert red["graph"].number_of_nodes() == 3
    assert nx.diameter(red["graph"]) == 2


def test_connected_components_not_reduced():
    r = rec("connected_components", range(6), [(0, 1), (2, 3)])
    red = reduce_graph(r)
    assert red["stats"]["reduction"] == "none" and red["graph"].number_of_nodes() == 6
    assert "shown in full" in render_reduced(r)[0]


@pytest.mark.parametrize("task", ["shortest_path", "reachability", "cycle_detection",
                                  "max_clique", "diameter"])
def test_reductions_preserve_answers_on_random_graphs(task):
    rng = random.Random(5)
    t = get_task(task)
    for seed in range(40):
        n = rng.randint(8, 40)
        G = nx.gnm_random_graph(n, rng.randint(n - 3, 2 * n), seed=seed)
        if rng.random() < 0.5:   # add pendant trees / leaves
            for v in range(n, n + rng.randint(1, 10)):
                G.add_edge(v, rng.randrange(v))
        if task == "diameter":
            G = G.subgraph(max(nx.connected_components(G), key=len)).copy()
        nodes = list(G.nodes)
        params = {}
        if task in {"shortest_path", "reachability"}:
            s, tt = rng.sample(nodes, 2)
            if task == "shortest_path" and not nx.has_path(G, s, tt):
                comp = list(nx.node_connected_component(G, s))
                if len(comp) < 2:
                    continue
                tt = next(v for v in comp if v != s)
            params = {"source": s, "target": tt}
        r = rec(task, nodes, list(G.edges), params, t.solve(G, params))
        H = reduce_graph(r)["graph"]
        sub = t.solve(H, params)
        key = {"shortest_path": "length", "reachability": "reachable",
               "cycle_detection": "has_cycle", "max_clique": "size",
               "diameter": "diameter"}[task]
        assert sub[key] == r["answer"][key], (task, seed)
        witness = {"shortest_path": "path", "reachability": "path",
                   "cycle_detection": "cycle", "max_clique": "clique",
                   "diameter": "path"}[task]
        assert t.check(G, params, r["answer"], sub[witness]).correct, (task, seed)


# --------------------------------------------------------------------------
# answer file, never_empty, verify helpers (real sandbox, real scorer)
# --------------------------------------------------------------------------

def test_answer_file_goes_through_the_real_scorer():
    r = path_record()
    h = BASELINE_C_SCALE.copy()
    model = ScriptedModel([
        "```python\nimport networkx as nx\nsave_answer(nx.shortest_path(G, params['source'], params['target']))\n```",
        "<answer>file</answer>",
    ])
    result = run_agent(h, model, r)
    assert result.response == "<answer>[1, 2, 3, 4, 5, 6]</answer>"
    assert result.meta["answer_source"] == "file"
    typed = score_response(r, "<answer>[1, 2, 3, 4, 5, 6]</answer>")
    assert score_response(r, result.response) == typed and typed["correct"]


def test_saved_edge_list_scores_like_typed_edge_list():
    r = solved("cycle_detection", range(4), [(0, 1), (1, 2), (2, 0), (2, 3)])
    model = ScriptedModel([
        "```python\nimport networkx as nx\nsave_answer(nx.find_cycle(G))\n```",
        "<answer>file</answer>",
    ])
    result = run_agent(BASELINE_C_SCALE.copy(never_empty=False), model, r)
    assert "items are pairs" in result.steps[0]["stdout"]
    typed = "<answer>[" + ", ".join(str(e) for e in nx.find_cycle(nx.Graph([(0, 1), (1, 2), (2, 0), (2, 3)]))) + "]</answer>"
    assert result.response == typed
    assert score_response(r, result.response)["correct"] is False


def test_answer_file_fallback_when_typed_answer_unreadable():
    r = path_record()
    model = ScriptedModel([
        "```python\nimport networkx as nx\nsave_answer(nx.shortest_path(G, 1, 6))\n```",
        "<answer>[(1, 2), (2, 3)]</answer>",
    ])
    result = run_agent(BASELINE_C_SCALE.copy(never_empty=False), model, r)
    assert result.meta["answer_source"] == "file_fallback"
    assert score_response(r, result.response)["correct"]


def test_file_answer_without_saved_value_is_nudged():
    r = path_record()
    model = ScriptedModel(["<answer>file</answer>", "<answer>[1, 2, 3, 4, 5, 6]</answer>"])
    result = run_agent(BASELINE_C_SCALE.copy(), model, r)
    assert "No saved answer was found" in model.calls[1][-1]["content"]
    assert score_response(r, result.response)["correct"]


TRUNC = "<answer>[1, 2, 3, 4, 5"   # output cut at max_tokens


def test_never_empty_falls_back_to_last_printed_list():
    r = path_record()
    replies = ["```python\nimport networkx as nx\nprint(nx.shortest_path(G, 1, 6))\n```"] + [TRUNC] * 20
    h = BASELINE_C_SCALE.copy(answer_file=False, max_steps=3)
    result = run_agent(h, ScriptedModel(list(replies)), r)
    assert result.meta["answer_source"] == "stdout_fallback"
    assert score_response(r, result.response)["correct"]
    # the same trajectory without never_empty ends with no usable prediction
    plain = run_agent(h.copy(never_empty=False), ScriptedModel(list(replies)), r)
    assert score_response(r, plain.response or None)["parsed"] is False


def test_never_empty_prefers_saved_answer_and_warns_on_last_step():
    r = path_record()
    replies = ["```python\nsave_answer([1, 2, 3, 4, 5, 6])\nprint([9, 9])\n```",
               "```python\nprint('more work')\n```"] + [TRUNC] * 20
    model = ScriptedModel(list(replies))
    result = run_agent(BASELINE_C_SCALE.copy(max_steps=2), model, r)
    assert result.meta["answer_source"] == "file_fallback"
    assert score_response(r, result.response)["correct"]
    assert "You have one step left" in model.calls[1][-1]["content"]
    # second final-answer turn was used (never_empty) before falling back
    assert sum(1 for s in result.steps if s["note"] == "final answer turn") == 2
    # truncated replies get the save_answer nudge
    assert result.steps[-1].get("truncated") is True


def test_never_empty_after_timeout_on_last_step():
    r = path_record()
    h = BASELINE_C_SCALE.copy(answer_file=False, max_steps=2, tool_timeout_s=1.0)
    model = ScriptedModel([
        "```python\nimport networkx as nx\nprint(nx.shortest_path(G, 1, 6))\n```",
        "```python\nwhile True:\n    pass\n```",
        "I am not sure.", "Still thinking.",
    ])
    result = run_agent(h, model, r)
    assert result.steps[1]["timed_out"]
    assert "If code timed out" in model.calls[2][-1]["content"]
    assert result.meta["answer_source"] == "stdout_fallback"
    assert score_response(r, result.response)["correct"]


def test_never_empty_format_retry():
    r = path_record()
    model = ScriptedModel(["<answer>[a, b, c]</answer>", "<answer>[1, 2, 3, 4, 5, 6]</answer>"])
    result = run_agent(BASELINE_C_SCALE.copy(), model, r)
    assert result.meta["format_retry"] is True
    assert "could not be read" in model.calls[1][-1]["content"]
    assert score_response(r, result.response)["correct"]


def test_answer_parse_problem_uses_no_ground_truth():
    r = path_record()
    r_no_truth = dict(r, answer=None)
    assert answer_parse_problem(r_no_truth, "<answer>[1, 2]</answer>") == ""
    assert "not node ids" in answer_parse_problem(r_no_truth, "<answer>[123, 456]</answer>")
    assert answer_parse_problem(r_no_truth, "<answer>yes") != ""


def _helpers(record, code):
    with PythonSandbox(record, extra_code=harness_helper_code(True, True)) as sb:
        out = sb.run(code)
    assert out.ok, out.stderr
    return out.stdout


def test_verify_helpers_do_not_reveal_optimality_or_completeness():
    k4 = [(a, b) for a in range(4) for b in range(a + 1, 4)]
    r = rec("max_clique", range(8), k4 + [(4, 5), (6, 7), (0, 4)])
    out = _helpers(r, "print(check_clique([0, 1]))\nprint(check_clique([0, 5]))\n"
                      "print(check_components([0]))\nprint(check_components([0, 6]))\n"
                      "print(check_components([0, 4]))\n"
                      "print(check_path([0, 4, 5], 0, 5))\nprint(check_path([1, 0, 4, 5], 1, 5))\n"
                      "print(check_cycle([0, 1, 2]))\nprint(check_cycle([0, 4, 5]))\n"
                      "print(check_diameter_path([1, 0, 4, 5]))\nprint(check_diameter_path([1, 2, 0, 4]))")
    lines = out.strip().splitlines()
    assert lines[0].startswith("VALID: 2 pairwise adjacent")     # [0,1] is not maximum: still ok
    assert lines[1].startswith("INVALID clique")
    assert lines[2].startswith("VALID: the 1 nodes")             # incomplete: still ok
    assert lines[3].startswith("VALID: the 2 nodes")
    assert lines[4].startswith("INVALID") and "same component" in lines[4]
    assert lines[5].startswith("VALID") and lines[6].startswith("VALID")
    assert lines[7].startswith("VALID: a cycle with 3") and lines[8].startswith("INVALID")
    assert lines[9].startswith("VALID: a shortest path")
    assert lines[10].startswith("INVALID")
    text = out.lower()
    for leak in ("maximum is", "is optimal", "not optimal", "components in total",
                 "graph has"):
        assert leak not in text
    assert not re.search(r"diameter is \d", text)


def test_save_answer_formats():
    r = path_record()
    with PythonSandbox(r, extra_code=harness_helper_code(True, False)) as sb:
        sb.run("save_answer(True)")
        assert sb.read_saved_answer()["text"] == "yes"
        sb.run("save_answer(x for x in [1, 2])")
        assert sb.read_saved_answer()["text"] == "[1, 2]"
        out = sb.run("save_answer([1, 99])")
        assert "not node ids" in out.stdout
        out = sb.run("check_path([1, 2])")
        assert not out.ok   # verify helpers not installed when the flag is off


@pytest.mark.skipif(not __import__("os").environ.get("GRAPH_HARNESS_TEST_TOKENIZER"),
                    reason="set GRAPH_HARNESS_TEST_TOKENIZER=<model dir> (loads transformers, ~30 s)")
def test_heuristic_is_an_upper_bound_of_the_real_tokenizer(monkeypatch):
    import os
    from graphharness.context_guard import get_token_counter
    from graphharness.data_loader import load_split
    monkeypatch.setenv("GRAPH_HARNESS_TOKENIZER", os.environ["GRAPH_HARNESS_TEST_TOKENIZER"])
    counter = get_token_counter()
    base = Harness.load("results/qwen3-14b/harness_study/harnesses/tool_access/baseline_a_text.json")
    for r in load_split("test_medium")[::10]:
        for h in (base, base.copy(graph_view="edge_list"), base.copy(graph_view="reduced"),
                  BASELINE_C_SCALE):
            msgs = [{"role": "system", "content": h.system_message()},
                    {"role": "user", "content": h.user_message(r)}]
            heuristic, how = counter.measure(msgs, budget=10**9)
            assert how == "heuristic"
            assert heuristic >= counter.count_messages(msgs)


def test_runner_cli_context_guard_flag(tmp_path, monkeypatch):
    import graphharness.runner as runner_mod
    seen = {}

    def fake_run(harness, model, **kw):
        seen["guard"] = harness.context_guard
        return {}
    monkeypatch.setattr(runner_mod, "run_experiment", fake_run)
    monkeypatch.setattr(runner_mod, "build_model", lambda args: ScriptedModel([]))
    runner_mod.main(["--harness", "baseline_a", "--context-guard", "--out", str(tmp_path)])
    assert seen["guard"] is True


def test_verify_helpers_reject_bad_input_without_crashing():
    k4 = [(a, b) for a in range(4) for b in range(a + 1, 4)]
    r = rec("max_clique", range(6), k4 + [(4, 5)])
    out = _helpers(r, "import networkx as nx\n"
                      "res = list(nx.max_weight_clique(G, weight=None))\n"
                      "print(check_clique(res))\nprint(check_clique(res[0]))\n"
                      "print(check_path([[0, 1], [2]]))\nprint(check_components([[0], [4]]))")
    lines = out.strip().splitlines()
    assert lines[0].startswith("INVALID clique") and "(nodes, weight)" in lines[0]
    assert lines[1].startswith("VALID: 4 pairwise adjacent")
    assert lines[2].startswith("INVALID path") and "node id" in lines[2]
    assert lines[3].startswith("INVALID") and "node id" in lines[3]
