"""Reachability: generator, query mix, exact ground truth and scoring."""

import random

import networkx as nx

from graphharness import build_data
from graphharness.evaluate_answer import score_response
from graphharness.generators import graph_with_balanced_components, make_graph_for_task
from graphharness.tasks import get_task

TASK = get_task("reachability")


def test_generator_gives_sizeable_components():
    rng = random.Random(0)
    for n in (4, 9, 50, 500):
        for _ in range(10):
            G, info = make_graph_for_task("reachability", n, rng)
            assert G.number_of_nodes() == n
            comps = list(nx.connected_components(G))
            assert len(comps) == info["n_components"]
            assert 2 <= len(comps) <= 4
            assert min(len(c) for c in comps) >= 2


def test_balanced_components_exact_count():
    rng = random.Random(1)
    for k in (1, 2, 3, 4):
        G = graph_with_balanced_components(400, k, rng)
        sizes = [len(c) for c in nx.connected_components(G)]
        assert len(sizes) == k and sum(sizes) == 400
        assert min(sizes) >= int(0.25 * 400 / k)


def test_query_mix_is_about_half_unreachable():
    rng = random.Random(2)
    reach = []
    for _ in range(400):
        G, _ = make_graph_for_task("reachability", rng.randint(20, 60), rng)
        p = TASK.make_params(G, rng)
        assert p["source"] != p["target"]
        truth = TASK.solve(G, p)
        assert truth["reachable"] == nx.has_path(G, p["source"], p["target"])
        reach.append(truth["reachable"])
    frac = sum(reach) / len(reach)
    assert 0.4 < frac < 0.6, frac


def test_connected_graph_is_always_reachable():
    rng = random.Random(3)
    G = nx.path_graph(10)
    for _ in range(20):
        p = TASK.make_params(G, rng)
        assert TASK.solve(G, p)["reachable"]


def _record(G, p, truth):
    return {"id": "r/0", "task": "reachability", "split": "t",
            "graph": {"directed": False, "nodes": sorted(G.nodes), "edges": [list(e) for e in G.edges]},
            "params": p, "answer": truth}


def test_scoring_reachable_and_unreachable():
    G = nx.path_graph(4)
    G.add_edges_from([(10, 11), (11, 12)])
    p = {"source": 0, "target": 3}
    rec = _record(G, p, TASK.solve(G, p))
    assert score_response(rec, "<answer>[0, 1, 2, 3]</answer>")["correct"]
    assert not score_response(rec, "<answer>[]</answer>")["correct"]          # said unreachable
    assert not score_response(rec, "<answer>[0, 2, 3]</answer>")["correct"]   # not a path
    assert not score_response(rec, "<answer>[1, 2, 3]</answer>")["correct"]   # wrong start
    assert not score_response(rec, "yes")["correct"]                          # no list
    p = {"source": 0, "target": 12}
    rec = _record(G, p, TASK.solve(G, p))
    assert rec["answer"] == {"reachable": False, "path": []}
    assert score_response(rec, "<answer>[]</answer>")["correct"]
    assert not score_response(rec, "<answer>[0, 1, 12]</answer>")["correct"]


def test_build_split_with_reachability(tmp_path):
    rng = random.Random(4)
    recs = [build_data.make_record("reachability", "t", i, 30, rng) for i in range(40)]
    for r in recs:
        truth = r["answer"]
        resp = "<answer>[" + ", ".join(map(str, truth["path"])) + "]</answer>"
        assert score_response(r, resp)["correct"]
    assert 0 < sum(r["answer"]["reachable"] for r in recs) < 40
