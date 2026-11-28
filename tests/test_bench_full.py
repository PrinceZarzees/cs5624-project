"""Oracle scoring sanity check for the full benchmark files and the v2 splits.

For EVERY row: the ground-truth answer must score correct, and a wrong answer
must score incorrect. Runs on the built files when present (skipped otherwise):

    data/bench/{grapharena_easy,grapharena_hard,graphqa_test}.jsonl
    data/{test_large30,test_stress30}.jsonl
"""

from pathlib import Path

import pytest

from graphharness import bench_full
from graphharness.data_loader import load_jsonl
from graphharness.evaluate_answer import score_response

REPO = Path(__file__).resolve().parents[1]
FILES = [REPO / "data" / "bench" / f"{b}.jsonl" for b in bench_full.BENCHES] + [
    REPO / "data" / "test_large30.jsonl", REPO / "data" / "test_stress30.jsonl"]


def truth_list(rec):
    a = rec["answer"]
    return {
        "shortest_path": lambda: a["path"],
        "reachability": lambda: a["path"],
        "connected_components": lambda: a["representatives"],
        "cycle_detection": lambda: a["cycle"],
        "diameter": lambda: a["path"],
        "max_clique": lambda: a["clique"],
    }[rec["task"]]()


def wrong_list(rec):
    """An answer that is guaranteed wrong for this row."""
    a, p, nodes = rec["answer"], rec["params"], rec["graph"]["nodes"]
    task = rec["task"]
    if task == "shortest_path":
        return [p["source"], p["target"]] if a["length"] == -1 else []
    if task == "reachability":
        return [p["source"], p["target"]] if not a["reachable"] else []
    if task == "cycle_detection":
        return [] if a["has_cycle"] else nodes[:3]
    if task == "connected_components":
        return a["representatives"] + a["representatives"][:1]  # repeats a node
    if task == "diameter":
        return a["path"][:-1] if len(a["path"]) > 1 else []
    if task == "max_clique":
        return a["clique"][:-1] if len(a["clique"]) > 1 else []
    raise AssertionError(task)


def as_response(nodes):
    return "<answer>[" + ", ".join(str(v) for v in nodes) + "]</answer>"


@pytest.mark.parametrize("path", FILES, ids=[f.name for f in FILES])
def test_oracle_scores_100_and_wrong_scores_0(path):
    if not path.exists():
        pytest.skip(f"{path} not built (bash scripts/qwen14b/build_data.sh)")
    rows = load_jsonl(path)
    assert rows
    bad_truth, bad_wrong = [], []
    for rec in rows:
        s = score_response(rec, as_response(truth_list(rec)))
        if not s["correct"]:
            bad_truth.append((rec["id"], s["note"]))
        for resp in (as_response(wrong_list(rec)), None, "I do not know."):
            if score_response(rec, resp)["correct"]:
                bad_wrong.append(rec["id"])
    assert not bad_truth, bad_truth[:5]
    assert not bad_wrong, bad_wrong[:5]


def test_bench_rows_have_runner_schema():
    for b in bench_full.BENCHES:
        path = REPO / "data" / "bench" / f"{b}.jsonl"
        if not path.exists():
            pytest.skip("data/bench not built")
        for rec in load_jsonl(path):
            assert rec["split"] == b and rec["id"].split("/")[1] == b
            for k in ("id", "source", "task", "graph", "params", "question", "answer", "meta"):
                assert k in rec


# ---------- converter unit tests (no data files needed) ----------

def _ga_row(task_type, question, answer, names, path):
    return {"task_id": "ga_x_0000_" + task_type, "graph_id": "g0", "task_type": task_type,
            "question": question, "answer": answer,
            "metadata": str({"difficulty": "easy", "path": path,
                             "node_names": {str(k): v for k, v in names.items()}})}


def test_grapharena_row_names_with_and_and_commas():
    names = {0: "Trinidad and Tobago", 1: "Port of Spain, Trinidad", 2: "Tobago", 3: "X"}
    graphs = {"g0": {"nodes": [0, 1, 2, 3], "edges": [[0, 1], [1, 2], [2, 3]]}}
    q = ("Your task is to identify the shortest path between two specified entities in a graph.\n"
         "Please determine the shortest path between Trinidad and Tobago and Tobago in this network.\n")
    rec, why = bench_full.convert_grapharena_row(_ga_row("shortest_path", q, 2, names, [0, 1, 2]), graphs, 0)
    assert rec is not None, why
    assert rec["params"] == {"source": "Trinidad and Tobago", "target": "Tobago"}
    assert score_response(rec, "[Trinidad and Tobago, Port of Spain, Trinidad, Tobago]")["correct"]
    # disagreeing source answer -> excluded
    rec, why = bench_full.convert_grapharena_row(_ga_row("shortest_path", q, 5, names, [0, 1, 2]), graphs, 0)
    assert rec is None and "exact_answer" in why


def test_grapharena_duplicate_names_excluded():
    names = {0: "A", 1: "A", 2: "B"}
    graphs = {"g0": {"nodes": [0, 1, 2], "edges": [[0, 2]]}}
    rec, why = bench_full.convert_grapharena_row(
        _ga_row("connected_components", "Identify all connected components.", 2, names, [0, 1]), graphs, 0)
    assert rec is None and "share a name" in why


def test_graphqa_rows():
    q = ("In an undirected graph, (i,j) means that node i and node j are connected with an undirected edge. "
         "G describes a graph among nodes 0, 1, 2, and 3.\nThe edges in G are: (0, 1) (2, 3).\n"
         "Q: Is there a path from node 0 to node 3?\nA: ")
    row = {"task_id": "q0", "task_type": "reachability", "question": q, "answer": False,
           "metadata": {"algorithm": "er", "raw_answer": "No."}}
    rec, why = bench_full.convert_graphqa_row(row, 0)
    assert rec is not None, why
    assert rec["answer"] == {"reachable": False, "path": []}
    assert score_response(rec, "<answer>[]</answer>")["correct"]
    row = dict(row, task_type="shortest_path",
               question=q.replace("Is there a path from", "What is the length of the shortest path from"),
               metadata={"algorithm": "er", "raw_answer": "There is no path from node 0 to node 3."})
    rec, why = bench_full.convert_graphqa_row(row, 0)
    assert rec is not None, why
    assert rec["answer"]["length"] == -1 and rec["question"].endswith("answer with an empty list: [].")
    row["metadata"] = {"algorithm": "er", "raw_answer": "2."}
    rec, why = bench_full.convert_graphqa_row(row, 0)
    assert rec is None
