"""Tests for analysis/scripts/compare_4b_14b (4B vs 14B comparison tooling).

A tiny synthetic fixture (two models, 2 tasks x 4 splits, 2 repeats) is written
to tmp_path so every table/figure path is exercised without GPU results.  The
last test re-runs the comparison on the real frozen 4B results and checks the
headline numbers of experiments/final/RESULTS_INDEX.md; it is skipped when those
files are not in the checkout.

Run:  PYTHONPATH=src python -m pytest tests/test_compare_14b.py
  or  PYTHONPATH=src python tests/test_compare_14b.py   (no pytest needed)
"""
from __future__ import annotations

import json
import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CMP = ROOT / "analysis" / "scripts" / "compare_4b_14b"
sys.path.insert(0, str(CMP))
sys.path.insert(0, str(ROOT / "src"))

import layout  # noqa: E402
import run_all  # noqa: E402

SPLITS = ["test_small", "test_medium", "test_large", "test_stress"]
SIZES = {"test_small": 10, "test_medium": 150, "test_large": 600, "test_stress": 2000}
TASKS = ["shortest_path", "max_clique"]
HARNESSES = ["baseline_a", "baseline_b", "baseline_b_v2"]
PER_TASK = 6


def _ids(split):
    return [f"{t}/{split}/{i:05d}" for t in TASKS for i in range(PER_TASK)]


def write_data(d: Path):
    d.mkdir(parents=True)
    fams = ["er", "ba", "ws"]
    for split in SPLITS:
        with open(d / f"{split}.jsonl", "w") as f:
            for k, pid in enumerate(_ids(split)):
                n = SIZES[split] + k
                m = 2 * n if k % 2 else n * (n - 1) // 6
                rec = {"id": pid, "task": pid.split("/")[0], "split": split,
                       "graph": {"directed": False, "nodes": [], "edges": []},
                       "meta": {"n_nodes": n, "n_edges": m, "family": fams[k % 3]}}
                f.write(json.dumps(rec) + "\n")


def write_run(d: Path, harness: str, split: str, correct: dict, model: str, tokens=1000.0, scores=True,
              allow_tools=True):
    d.mkdir(parents=True, exist_ok=True)
    ids = list(correct)
    n = len(ids)
    acc = sum(correct.values()) / n
    by_task = []
    for t in TASKS:
        sub = [correct[i] for i in ids if i.startswith(t + "/")]
        if sub:
            by_task.append({"task": t, "n": len(sub), "accuracy": sum(sub) / len(sub), "parsed": 1.0, "feasible": 1.0})
    summ = {"harness": harness, "model": model, "split": split, "n": n, "duration_s": 10.0 * n / 12,
            "overall": {"accuracy": acc, "parsed": 1.0, "feasible": acc, "mean_nodes": SIZES[split]},
            "by_task": by_task, "tokens": {"total": tokens * n, "mean_total_per_problem": tokens},
            "mean_agent_duration_s": 2.0, "errors": 0,
            "failures": [{"id": i, "task": i.split("/")[0], "n_nodes": 1} for i in ids if not correct[i]][:25],
            "harness_config": {"allow_tools": allow_tools}}
    (d / "summary.json").write_text(json.dumps(summ))
    if scores:
        with open(d / "scores.jsonl", "w") as f:
            for i in ids:
                f.write(json.dumps({"id": i, "task": i.split("/")[0], "correct": correct[i]}) + "\n")


def build_model(root: Path, model: str, p_correct: float, seed: int, legacy_rep1: bool = False):
    rng = random.Random(seed)
    for h_i, h in enumerate(HARNESSES):
        for split_i, split in enumerate(SPLITS):
            for rep in (1, 2):
                p = max(0.05, p_correct - 0.1 * split_i + 0.03 * h_i)
                corr = {i: rng.random() < p for i in _ids(split)}
                d = (root / "scaling" / h / split) if (legacy_rep1 and rep == 1) else \
                    (root / "E2_repeats" / h / f"rep{rep}" / split)
                # legacy rep1 runs have no scores.jsonl: exercises the summary.failures reconstruction
                write_run(d, h, split, corr, model, tokens=1000 + 500 * split_i, scores=not legacy_rep1)
    for cond in ["baseline_a_tools", "baseline_a_text", "baseline_b_v2_tools", "baseline_b_v2_text"]:
        for split in SPLITS[:3]:
            for rep in (1, 2):
                p = p_correct if cond.endswith("tools") else 0.3
                corr = {i: rng.random() < p for i in _ids(split)}
                write_run(root / "E2_tool_access" / f"rep{rep}" / cond / split, cond, split, corr, model)
        if cond.endswith("_text"):
            corr = {i: rng.random() < 0.1 for i in _ids("test_large")}
            write_run(root / "E11_notools_longctx" / cond / "test_large", cond, "test_large", corr, model)
    # optimizer with one accepted edit + its evaluation, and one with none
    od = root / "E3_optimizers" / "skillopt_baseline_b"
    od.mkdir(parents=True)
    hist = [{"round": 0, "accepted": True, "val_accuracy": 0.9, "best_val_accuracy": 0.9, "tokens": 100},
            {"round": 1, "accepted": False, "reason": "x", "val_accuracy": 0.8, "best_val_accuracy": 0.9, "tokens": 200},
            {"round": 2, "accepted": True, "reason": "y", "val_accuracy": 0.95, "best_val_accuracy": 0.95, "tokens": 200}]
    (od / "history.jsonl").write_text("\n".join(json.dumps(h) for h in hist))
    (od / "optimization_summary.json").write_text(json.dumps({
        "start_harness": {"name": "baseline_b"}, "initial_val_accuracy": 0.9, "best_val_accuracy": 0.95,
        "total_tokens": 500, "duration_s": 60.0, "config": {"rrs": False}}))
    for split in SPLITS[1:]:
        corr = {i: rng.random() < p_correct for i in _ids(split)}
        write_run(root / "E3_optimizers" / "eval_skillopt_baseline_b" / "rep1" / split, "best", split, corr, model)
    gd = root / "E3_optimizers" / "gepa_baseline_b"
    gd.mkdir(parents=True)
    (gd / "history.jsonl").write_text(json.dumps({"round": 0, "val_accuracy": 1.0, "tokens": 50}) + "\n" +
                                      json.dumps({"round": 1, "accepted": False, "reason": "no valid candidate", "tokens": 50}))
    (gd / "gepa_summary.json").write_text(json.dumps({
        "start_harness": {"name": "baseline_b"}, "initial_val_accuracy": 1.0, "best_val_accuracy": 1.0,
        "total_tokens": 100, "duration_s": 5.0, "optimizer": "gepa"}))
    # ablation (LAYOUT.md: E12_ablation/<label>/<split>/)
    for split in ("test_large", "test_stress"):
        ad = root / "E12_ablation" / "baseline_b_v2" / split
        full = {i: rng.random() < 0.8 for i in _ids(split)}
        write_run(ad / "full", "baseline_b_v2", split, full, model)
        rows = [{"variant": "full", "rule_index": None, "rule": "", "accuracy": sum(full.values()) / len(full),
                 "by_task": [{"task": t, "n": PER_TASK} for t in TASKS], "tokens": 10}]
        for r in range(4):
            v = {i: rng.random() < 0.8 - 0.1 * r for i in _ids(split)}
            write_run(ad / f"no_rule_{r:02d}", "baseline_b_v2", split, v, model)
            rows.append({"variant": f"no-rule-{r}", "rule_index": r, "rule": f"rule {r} text <answer>",
                         "accuracy": sum(v.values()) / len(v), "tokens": 10})
        (ad / "ablation_summary.json").write_text(json.dumps({
            "harness": {"name": "baseline_b_v2"}, "model": model, "split": split,
            "full_accuracy": rows[0]["accuracy"], "rows": rows}))


def make_fixture(tmp: Path):
    write_data(tmp / "data")
    build_model(tmp / "m4b", "qwen3-4b", 0.85, seed=1, legacy_rep1=True)
    build_model(tmp / "m14b", "qwen3-14b", 0.95, seed=2)
    return tmp


def test_pattern_matching():
    g, rx = layout._pattern_to_glob_and_regex("E2_repeats/{harness}/rep{rep}/{split}/summary.json")
    assert g == "E2_repeats/*/rep*/*/summary.json"
    m = rx.match("E2_repeats/baseline_b_v2/rep3/test_large/summary.json")
    assert m and m.group("harness") == "baseline_b_v2" and m.group("rep") == "3" and m.group("split") == "test_large"
    assert rx.match("E2_repeats/baseline_b/repX/test_large/summary.json") is None


def test_reconstruct_per_problem():
    ids = ["a", "b", "c", "d"]
    d = {"split": "s", "n": 4, "overall": {"accuracy": 0.5}, "failures": [{"id": "b"}, {"id": "d"}]}
    assert layout.per_problem_from_summary(d, {"s": ids}) == {"a": True, "b": False, "c": True, "d": False}
    # truncated failure list (more wrong answers than stored ids) -> not reconstructable
    d2 = dict(d, overall={"accuracy": 0.25})
    assert layout.per_problem_from_summary(d2, {"s": ids}) is None
    # subset run -> not reconstructable
    assert layout.per_problem_from_summary(dict(d, n=3), {"s": ids}) is None


def test_end_to_end_fixture(tmp_path=None):
    tmp = Path(tmp_path or tempfile.mkdtemp())
    make_fixture(tmp)
    out = tmp / "cmp"
    rc = run_all.main(["--base", str(tmp / "m4b"), "--new", str(tmp / "m14b"), "--out", str(out),
                       "--data-dir", str(tmp / "data")])
    assert rc == 0
    summary = (out / "SUMMARY.md").read_text()
    for title in ["1. Scaling", "2. Per-task", "3. Tools", "4. Harness optimizers", "5. Rule ablation",
                  "6. Accuracy by graph characteristics", "7. Cost"]:
        assert f"## {title}" in summary, title
    assert "Not available" not in summary
    assert "14B improves" in summary or "14B lowers" in summary
    for fig in ["fig_accuracy_vs_size", "fig_accuracy_vs_size_panels", "fig_gen_gap_compare",
                "fig_per_task_delta_heatmap", "fig_tools_compare", "fig_ablation_drops"]:
        for ext in ("png", "pdf"):
            p = out / "figures" / f"{fig}.{ext}"
            assert p.exists() and p.stat().st_size > 1000, p
    for tab in ["tab_scaling_compare", "tab_gen_gap_compare", "tab_tools_compare", "tab_optimizers_compare",
                "tab_per_task_delta", "tab_characteristics_compare", "tab_cost_per_problem_compare",
                "tab_ablation_baseline_b_v2_large_compare"]:
        tex = (out / "tables" / f"{tab}.tex").read_text()
        assert "\\toprule" in tex and "\\bottomrule" in tex
        assert "<" not in tex and "±" not in tex and "\\textbackslash{}%" not in tex

    import pandas as pd
    # scaling mean equals the mean of the per-run accuracies
    agg = pd.read_csv(out / "csv" / "scaling_summary.csv")
    long = pd.read_csv(out / "csv" / "scaling_long.csv")
    for (m, h, s), g in long.groupby(["model", "harness", "split"]):
        row = agg[(agg.model == m) & (agg.harness == h) & (agg.split == s)].iloc[0]
        assert abs(row["mean"] - g.accuracy.mean()) < 1e-12 and row["k"] == len(g)
    # every (harness, split) has a paired between-model McNemar over both repeats
    # (4B rep1 is reconstructed from summary failures since it has no scores.jsonl)
    b = pd.read_csv(out / "csv" / "mcnemar_between_models.csv")
    assert len(b) == 12 and (b.reps_paired == 2).all() and b.p_stacked.between(0, 1).all()
    w = pd.read_csv(out / "csv" / "mcnemar_within_model.csv")
    assert set(w.model) == {"4B", "14B"}
    # optimizer: accepted counts and evaluation picked up; no-edit run falls back to the start harness
    o = pd.read_csv(out / "csv" / "optimizers.csv")
    sk = o[(o.model == "14B") & (o.optimizer == "SkillOpt")].iloc[0]
    assert sk.accepted == 1 and sk.rounds == 2 and not pd.isna(sk.eval_test_large)
    ge = o[(o.model == "14B") & (o.optimizer == "GEPA")].iloc[0]
    assert ge.accepted == 0 and bool(ge.eval_is_start)
    # ablation: drop = full - variant
    a = pd.read_csv(out / "csv" / "ablation_long.csv")
    assert ((a.full - a.variant - a.acc_drop).abs() < 1e-12).all()
    assert set(a.label) == {"baseline_b_v2"} and set(a.split) == {"test_large", "test_stress"}
    # characteristics cover both models and all three dimensions
    c = pd.read_csv(out / "csv" / "characteristics_summary.csv")
    assert set(c.model) == {"4B", "14B"} and set(c.dimension) == {"family", "density_bin", "size_bin"}


def test_missing_new_results_are_reported(tmp_path=None):
    tmp = Path(tmp_path or tempfile.mkdtemp())
    write_data(tmp / "data")
    build_model(tmp / "m4b", "qwen3-4b", 0.85, seed=1)
    out = tmp / "cmp"
    assert run_all.main(["--base", str(tmp / "m4b"), "--new", str(tmp / "does_not_exist"), "--out", str(out),
                         "--data-dir", str(tmp / "data"), "--no-figures"]) == 0
    s = (out / "SUMMARY.md").read_text()
    assert "does not exist" in s and "no scaling runs for 14B" in s


def test_real_4b_headlines_reproduce(tmp_path=None):
    final = ROOT / "experiments" / "final" / "E2_repeats" / "summary.csv"
    if not final.exists():
        try:
            import pytest
            pytest.skip("frozen 4B results not in checkout")
        except ImportError:
            return
    out = Path(tmp_path or tempfile.mkdtemp()) / "cmp"
    data_dir = ROOT / "data"
    rc = run_all.main(["--new", str(out / "none"), "--out", str(out), "--no-figures",
                       "--data-dir", str(data_dir)] +
                      ["--base"] + [str(ROOT / p) for p in run_all.DEFAULT_BASE])
    assert rc == 0
    rep = (out / "base_reproduction.md").read_text()
    assert "## Mismatches\n\n- none" in rep, rep
    assert "**NO**" not in rep


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
