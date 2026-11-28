#!/usr/bin/env python3
"""Write the T4 one-factor-at-a-time harness variants.

    python results/qwen3-14b/gh3/t4_components/make_harnesses.py

Main base (coordinator update 2026-11-24): baseline_a_py_nolib ("A").
`a_*` files add ONE factor to A.  `t4_no_*` files remove one scale flag from
baseline_c_scale_nolib ("C"; removal ablations, started before the update).
Each variant differs from its base in exactly one factor (plus name/notes).
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASES = ROOT.parents[0] / "harnesses/baselines"
A = json.loads((BASES / "baseline_a_py_nolib.json").read_text())
C = json.loads((BASES / "baseline_c_scale_nolib.json").read_text())
EX_PLAIN = (ROOT / "example_diameter_plain.txt").read_text().strip()
EX_HELPERS = (ROOT / "example_diameter.txt").read_text().strip()

# --- additions to A --------------------------------------------------------
A_VARIANTS = {
    # existing scale flags, one at a time
    "a_answer_file": {"answer_file": True},
    "a_never_empty": {"never_empty": True},
    "a_verify": {"verify_helpers": True},
    "a_size_aware": {"size_aware": True},
    "a_context_guard": {"context_guard": True},
    # no-NetworkX wording fix (user message names adj/edge_list instead of G)
    "a_nolib_hint": {"nolib_hint": True},
    # step / time / token budgets
    "a_steps4": {"max_steps": 4},
    "a_steps12": {"max_steps": 12},
    "a_steps16": {"max_steps": 16},
    "a_timeout60": {"tool_timeout_s": 60.0},
    "a_tok2048": {"max_tokens": 2048},
    # prompt scaffolds
    "a_plan_first": {"plan_first": True},
    # one worked example (training problem diameter/gh3_train_medium/00002,
    # run in the real sandbox; plain version without the C helpers)
    "a_example": {"example_trajectory": EX_PLAIN},
    # graph view: text only on graphs up to N nodes (summary above)
    "a_view_edges50": {"graph_view": "edge_list", "text_view_max_nodes": 50},
    "a_view_adj50": {"graph_view": "adjacency_list", "text_view_max_nodes": 50},
    "a_view_adj300": {"graph_view": "adjacency_list", "text_view_max_nodes": 300},
    # self-consistency: 5 attempts (1 greedy + 4 at T=0.7), all recorded, so
    # majority / verified / retry and k=1..5 can be compared offline
    "a_sc5": {"n_samples": 5, "vote": "verified", "sample_temperature": 0.7},
    # thinking mode (needs a large reply budget)
    "a_think8k": {"enable_thinking": True, "max_tokens": 8192},
}

# --- removals from C (and C-based extras kept for reference) ---------------
C_VARIANTS = {
    "t4_no_answer_file": {"answer_file": False},
    "t4_no_never_empty": {"never_empty": False},
    "t4_no_verify": {"verify_helpers": False},
    "t4_no_size_aware": {"size_aware": False},
    "t4_no_context_guard": {"context_guard": False},
    "t4_steps4": {"max_steps": 4},
    "t4_steps12": {"max_steps": 12},
    "t4_steps16": {"max_steps": 16},
    "t4_timeout60": {"tool_timeout_s": 60.0},
    "t4_tok2048": {"max_tokens": 2048},
    "t4_plan_first": {"plan_first": True},
    "t4_view_edges50": {"graph_view": "edge_list", "text_view_max_nodes": 50},
    "t4_view_adj50": {"graph_view": "adjacency_list", "text_view_max_nodes": 50},
    "t4_view_adj300": {"graph_view": "adjacency_list", "text_view_max_nodes": 300},
    "t4_sc5": {"n_samples": 5, "vote": "verified", "sample_temperature": 0.7},
    "t4_think8k": {"enable_thinking": True, "max_tokens": 8192},
    "t4_example": {"example_trajectory": EX_HELPERS},
}


def write(base, base_name, name, changes):
    h = dict(base)
    h.update(changes)
    h["name"] = name
    shown = {k: (v if k != "example_trajectory" else "<example text>") for k, v in changes.items()}
    h["notes"] = f"T4 one-factor variant of {base_name}: {json.dumps(shown)}"
    (ROOT / "harnesses" / f"{name}.json").write_text(json.dumps(h, indent=2) + "\n")


if __name__ == "__main__":
    for name, ch in A_VARIANTS.items():
        write(A, "baseline_a_py_nolib", name, ch)
    for name, ch in C_VARIANTS.items():
        write(C, "baseline_c_scale_nolib", name, ch)
    print("wrote", len(A_VARIANTS) + len(C_VARIANTS), "harnesses")
