import json
import random

from graphharness import build_data
from graphharness.agent import BASELINE_A, BASELINE_B
from graphharness.data_loader import load_jsonl
from graphharness.models import CallableModel
from graphharness.optimizer import (
    OptimizerConfig,
    extract_proposal,
    optimize,
    sample_records,
    validate_proposal,
)


def truth_text(record):
    a = record["answer"]
    nodes = {
        "shortest_path": a.get("path"),
        "connected_components": a.get("representatives"),
    }[record["task"]]
    return "<answer>[" + ", ".join(str(v) for v in nodes) + "]</answer>"


def build_train_val(tmp_path, per_task=2):
    cfg = {
        "seed": 11,
        "tasks": ["shortest_path", "connected_components"],
        "splits": {
            "train": {"n_range": [4, 8], "per_task": per_task},
            "val": {"n_range": [4, 8], "per_task": per_task},
        },
    }
    cfg_path = tmp_path / "cfg.json"
    cfg_path.write_text(json.dumps(cfg))
    out = tmp_path / "data"
    build_data.main(["--config", str(cfg_path), "--out", str(out)])
    return load_jsonl(out / "train.jsonl"), load_jsonl(out / "val.jsonl")


def test_extract_proposal_from_fence_and_prose():
    text = 'thinking...\n```json\n{"rules": ["a"], "system_prompt": "x"}\n```'
    assert extract_proposal(text)["rules"] == ["a"]
    text = 'prefix {"rules": ["b"], "system_prompt": "y", "reason": "r"} suffix'
    assert extract_proposal(text)["rules"] == ["b"]
    assert extract_proposal("no json here") is None


def test_validate_proposal_rejects_bad_edits():
    ok, reason = validate_proposal(
        {"system_prompt": "be careful", "rules": ["use nx"]}, BASELINE_B,
        OptimizerConfig(),
    )
    assert ok is not None and ok.rules == ["use nx"]

    bad, reason = validate_proposal(
        {"system_prompt": "x", "rules": ["r"] * 17}, BASELINE_B, OptimizerConfig()
    )
    assert bad is None and "too many" in reason

    bad, reason = validate_proposal(
        {"system_prompt": "x", "rules": ["r"], "graph_view": "magic"},
        BASELINE_B, OptimizerConfig(),
    )
    assert bad is None and "graph_view" in reason


def test_sample_records_is_per_task_and_deterministic():
    records = [
        {"id": f"{task}/{i}", "task": task}
        for task in ("a", "b") for i in range(10)
    ]
    a = sample_records(records, 3, random.Random(1))
    b = sample_records(records, 3, random.Random(1))
    assert a == b
    assert len(a) == 6
    assert [r["task"] for r in a].count("a") == 3


def test_optimizer_accepts_a_validated_improvement(tmp_path):
    train, val = build_train_val(tmp_path)
    by_message = {BASELINE_A.user_message(r): truth_text(r) for r in train + val}
    wrong = "<answer>[99999]</answer>"

    def actor(messages):
        system = messages[0]["content"]
        if "EXPERT MODE" not in system:
            return wrong
        return by_message.get(messages[-1]["content"], wrong)

    def critic(messages):
        return json.dumps({
            "system_prompt": "EXPERT MODE: solve graph problems carefully.",
            "rules": ["Use NetworkX to compute the answer, then verify it."],
            "reason": "The baseline never used the graph tool.",
        })

    out = tmp_path / "opt"
    result = optimize(
        BASELINE_A,
        CallableModel(actor, name="actor"),
        CallableModel(critic, name="critic"),
        train, val, out,
        OptimizerConfig(rounds=2, train_per_task=2, val_per_task=2, seed=5),
    )
    assert result.initial_val_accuracy == 0.0
    assert result.best_val_accuracy == 1.0
    assert "EXPERT MODE" in result.best_harness.system_prompt
    assert (out / "best_harness.json").exists()
    assert (out / "history.jsonl").exists()
    assert (out / "optimization_summary.json").exists()
    assert (out / "checkpoints" / "round_01.json").exists()
    rows = [json.loads(line) for line in (out / "history.jsonl").read_text().splitlines()]
    assert rows[0]["role"] == "initial"
    assert rows[1]["accepted"] is True


def test_optimizer_rrs_accepts_single_rule_edit(tmp_path):
    from graphharness.optimizer import optimize_rrs, OptimizerConfig
    train, val = build_train_val(tmp_path)
    by_message = {BASELINE_A.user_message(r): truth_text(r) for r in train + val}
    wrong = "<answer>[99999]</answer>"

    def actor(messages):
        if "EXPERT RULE" not in messages[0]["content"]:
            return wrong
        return by_message.get(messages[-1]["content"], wrong)

    def critic(messages):
        return json.dumps({
            "system_prompt": BASELINE_A.system_prompt,
            "rules": ["EXPERT RULE: use NetworkX and verify the result."],
            "reason": "add a reusable verification rule",
        })

    out = tmp_path / "rrs"
    result = optimize_rrs(
        BASELINE_A, CallableModel(actor, name="actor"), CallableModel(critic, name="critic"),
        train, val, out,
        OptimizerConfig(rounds=1, train_per_task=2, val_per_task=1, seed=3, rrs=True),
    )
    assert result.best_val_accuracy == 1.0
    assert "EXPERT RULE" in result.best_harness.rules[0]
    assert (out / "best_harness.json").exists()


def test_gepa_accepts_a_prompt_improvement(tmp_path):
    from graphharness.gepa import optimize_gepa, GEPAConfig
    train, val = build_train_val(tmp_path)
    by_message = {BASELINE_A.user_message(r): truth_text(r) for r in train + val}
    wrong = "<answer>[99999]</answer>"

    def actor(messages):
        if "EXPERT MODE" not in messages[0]["content"]:
            return wrong
        return by_message.get(messages[-1]["content"], wrong)

    def critic(messages):
        return json.dumps({
            "system_prompt": "EXPERT MODE: verify every graph answer.",
            "rules": [],
            "reason": "ask for verification",
        })

    summary = optimize_gepa(
        BASELINE_A, CallableModel(actor), CallableModel(critic), train, val,
        tmp_path / "gepa", GEPAConfig(rounds=1, candidates_per_round=1,
                                     train_per_task=2, val_per_task=2, seed=7),
    )
    assert summary["best_val_accuracy"] == 1.0
    assert "EXPERT MODE" in summary["best_harness"]["system_prompt"]
    assert (tmp_path / "gepa" / "best_harness.json").exists()


def test_meta_harness_accepts_helper_preamble(tmp_path):
    from graphharness.meta_harness import MetaConfig, optimize_meta
    train, val = build_train_val(tmp_path)
    by_message = {BASELINE_A.user_message(r): truth_text(r) for r in train + val}
    wrong = "<answer>[99999]</answer>"

    def actor(messages):
        if "HELPER" not in messages[0]["content"]:
            return wrong
        return by_message.get(messages[-1]["content"], wrong)

    def critic(messages):
        return json.dumps({
            "system_prompt": BASELINE_A.system_prompt,
            "rules": [],
            "graph_view": "summary",
            "tool_backend": "python",
            "tool_preamble": "# HELPER\nhelper = 1",
            "reason": "inject a reusable helper",
        })

    summary = optimize_meta(
        BASELINE_A, CallableModel(actor), CallableModel(critic), train, val,
        tmp_path / "meta", MetaConfig(rounds=1, train_per_task=2, val_per_task=2, seed=9),
    )
    assert summary["best_val_accuracy"] == 1.0
    assert "HELPER" in summary["best_harness"]["tool_preamble"]
    assert (tmp_path / "meta" / "best_harness.json").exists()


def test_evoskill_accepts_a_skill(tmp_path):
    from graphharness.evoskill import EvoSkillConfig, optimize_evoskill
    train, val = build_train_val(tmp_path)
    by_message = {BASELINE_A.user_message(r): truth_text(r) for r in train + val}
    wrong = "<answer>[99999]</answer>"

    def actor(messages):
        if "EXPERT SKILL" not in messages[0]["content"]:
            return wrong
        return by_message.get(messages[-1]["content"], wrong)

    def critic(messages):
        return json.dumps({"skill": {"name": "verify", "trigger": "EXPERT SKILL",
                                     "instruction": "verify the result"}, "reason": "test"})

    summary = optimize_evoskill(
        BASELINE_A, CallableModel(actor), CallableModel(critic), train, val,
        tmp_path / "evo", EvoSkillConfig(rounds=1, train_per_task=2, val_per_task=2, seed=4),
    )
    assert summary["best_val_accuracy"] == 1.0
    assert (tmp_path / "evo" / "best_harness.json").exists()


def test_gepa_asks_for_prompt_only_and_logs_rejections(tmp_path):
    """Regression: the critic kept the system prompt verbatim and edited rules
    (the shared SkillOpt format), so GEPA never tested a candidate."""
    from graphharness.gepa import GEPAConfig, optimize_gepa
    train, val = build_train_val(tmp_path)
    by_message = {BASELINE_A.user_message(r): truth_text(r) for r in train + val}
    wrong = "<answer>[99999]</answer>"
    seen = []

    def actor(messages):
        if "EXPERT MODE" not in messages[0]["content"]:
            return wrong
        return by_message.get(messages[-1]["content"], wrong)

    def critic(messages):
        seen.append(messages[-1]["content"])
        if len(seen) == 1:  # old behaviour: same prompt, new rules -> rejected, logged
            return json.dumps({"system_prompt": BASELINE_A.system_prompt,
                               "rules": ["verify"], "reason": "rules only"})
        if "rules are frozen" in messages[-1]["content"]:
            return json.dumps({"system_prompt": "EXPERT MODE: verify every graph answer.",
                               "reason": "prompt edit"})
        return "{}"

    out = tmp_path / "gepa"
    summary = optimize_gepa(
        BASELINE_A, CallableModel(actor), CallableModel(critic), train, val, out,
        GEPAConfig(rounds=1, candidates_per_round=2, train_per_task=2, val_per_task=2, seed=7),
    )
    assert all("rules are frozen" in s for s in seen)
    assert summary["best_val_accuracy"] == 1.0
    assert summary["best_harness"]["rules"] == BASELINE_A.rules
    rows = [json.loads(line) for line in (out / "history.jsonl").read_text().splitlines()]
    assert rows[1]["rejected"] == [{"candidate": 0, "why": "system_prompt unchanged"}]
    assert (out / "candidates" / "round_01_00_critic.txt").exists()


# --- gh3/T3 options (default off) -------------------------------------------

def _nolib_harness():
    from graphharness.agent import Harness
    return Harness(name="nolib", system_prompt="solve it", rules=["r1"],
                   block_networkx=True, answer_file=True, verify_helpers=True,
                   never_empty=True, size_aware=True, max_steps=8,
                   tool_timeout_s=30.0, memory_mb=2048)


def test_load_pool_single_split_and_union(tmp_path):
    from graphharness.data_loader import save_jsonl
    from graphharness.optimizer import load_pool
    import pytest
    small = [{"id": f"t/train/{i}", "task": "t", "split": "train"} for i in range(3)]
    medium = [{"id": f"t/med/{i}", "task": "t", "split": "med"} for i in range(2)]
    save_jsonl(small, tmp_path / "train.jsonl")
    (tmp_path / "gh3").mkdir()
    save_jsonl(medium, tmp_path / "gh3" / "med.jsonl")
    assert load_pool("train", tmp_path) == small
    union = load_pool(f"train,{tmp_path}/gh3/med", tmp_path)
    assert [r["id"] for r in union] == [r["id"] for r in small + medium]
    with pytest.raises(ValueError):
        load_pool("train,train", tmp_path)


def test_sample_records_balance_sources():
    records = [{"id": f"a/s/{i}", "task": "a", "split": "s"} for i in range(10)]
    records += [{"id": f"a/m/{i}", "task": "a", "split": "m"} for i in range(2)]
    got = sample_records(records, 4, random.Random(0), balance_sources=True)
    assert len(got) == 4
    assert sum(r["split"] == "m" for r in got) == 2
    # Asking for more than a source has: the other source fills the quota.
    got = sample_records(records, 8, random.Random(0), balance_sources=True)
    assert sum(r["split"] == "m" for r in got) == 2 and len(got) == 8
    # Whole pool when per_task exceeds it.
    assert len(sample_records(records, 50, random.Random(0), balance_sources=True)) == 12
    # Default behaviour is unchanged.
    assert sample_records(records, 4, random.Random(3)) == sample_records(
        records, 4, random.Random(3), balance_sources=False)


def test_critic_cannot_change_flags_or_limits():
    start = _nolib_harness()
    proposal = {"system_prompt": "new", "rules": ["a"], "graph_view": "edge_list",
                "block_networkx": False, "max_steps": 16, "tool_timeout_s": 600,
                "memory_mb": 99999, "answer_file": False, "tool_preamble": "x = 1"}
    cand, _ = validate_proposal(proposal, start, OptimizerConfig())
    assert cand.block_networkx and cand.answer_file and cand.verify_helpers
    assert cand.max_steps == 8 and cand.tool_timeout_s == 30.0 and cand.memory_mb == 2048
    assert cand.tool_preamble == ""
    assert cand.graph_view == "edge_list"  # default: graph_view is editable
    cand, _ = validate_proposal(proposal, start, OptimizerConfig(freeze_graph_view=True))
    assert cand.graph_view == "summary"


def test_nolib_critic_rejects_networkx_edits():
    start = _nolib_harness()
    cfg = OptimizerConfig(critic_style="nolib")
    bad, reason = validate_proposal(
        {"system_prompt": "x", "rules": ["Use nx.shortest_path(G, s, t)."]}, start, cfg)
    assert bad is None and "NetworkX" in reason
    bad, _ = validate_proposal({"system_prompt": "import networkx as nx", "rules": []},
                               start, cfg)
    assert bad is None
    ok, _ = validate_proposal(
        {"system_prompt": "x", "rules": ["NetworkX is not installed; write BFS."]}, start, cfg)
    assert ok is not None
    # Default style keeps the old behaviour.
    ok, _ = validate_proposal({"system_prompt": "x", "rules": ["use nx.bfs_tree(G, 0)"]},
                              start, OptimizerConfig())
    assert ok is not None


def test_nolib_critic_prompt_and_balanced_examples():
    from graphharness.optimizer import (CRITIC_SYSTEM, CRITIC_SYSTEM_NOLIB, critic_prompt,
                                        critic_system, select_examples)
    from graphharness.runner import ProblemResult

    def res(i, task, split, ok):
        rec = {"id": f"{task}/{split}/{i}", "task": task, "split": split,
               "question": "q", "answer": {"path": [1]}}
        return ProblemResult(id=rec["id"], task=task, split=split, n_nodes=5, response="",
                             score={"correct": ok}, record=rec)

    results = [res(i, "a", "s", False) for i in range(10)]
    results += [res(i, "b", "m", False) for i in range(3)]
    results += [res(i, "b", "s", True) for i in range(3)]
    first = select_examples(results, OptimizerConfig(max_examples=4))
    assert {r.task for r in first} == {"a"}
    bal = select_examples(results, OptimizerConfig(max_examples=4, example_select="balanced"))
    assert {r.task for r in bal} == {"a", "b"}
    cfg = OptimizerConfig(critic_style="nolib", max_examples=4, example_select="balanced")
    text = critic_prompt(_nolib_harness(), results, cfg)
    assert "Full prompt the agent sees" in text and "NetworkX is not installed" in text
    assert "a [s] 0/10" in text and "b [m] 0/3" in text
    assert critic_system(cfg) == CRITIC_SYSTEM_NOLIB
    assert critic_system(OptimizerConfig()) == CRITIC_SYSTEM


def test_optimizer_logs_training_problems_seen(tmp_path):
    train, val = build_train_val(tmp_path)

    def actor(messages):
        return "<answer>[99999]</answer>"

    def critic(messages):
        return json.dumps({"system_prompt": "x", "rules": ["verify"], "reason": "r"})

    out = tmp_path / "opt"
    optimize(BASELINE_A, CallableModel(actor), CallableModel(critic), train, val, out,
             OptimizerConfig(rounds=2, train_per_task=1, val_per_task=1, seed=5,
                             critic_style="nolib", example_select="balanced",
                             freeze_graph_view=True))
    rows = [json.loads(line) for line in (out / "history.jsonl").read_text().splitlines()]
    assert [r.get("train_problems_seen") for r in rows] == [None, 2, 4]
