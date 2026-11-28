# gh3: building a good, general graph harness (Qwen3-14B, no graph library)

Started 2026-11-24. This study replaces the "optimize on small, test on large"
workflow with a broader goal: **a harness that lets Qwen3-14B solve many kinds
of graph problems, at many sizes, without calling a graph library.**

## Setting (same for every track unless a track says otherwise)

- Actor: Qwen3-14B (BF16, vLLM, thinking off unless a harness turns it on),
  temperature 0, `--max-tokens 768` unless a harness overrides it.
- Tools: Python sandbox with **NetworkX blocked** (`block_networkx: true`), the
  graph given as `adj`, `edge_list`, `nodes`, `params`; **no network**
  (`GRAPH_HARNESS_SANDBOX_NETWORK=require`, job aborts if isolation is off).
  Full NetworkX appears only as a reference ceiling (`ref_fullnx_c_scale`).
- A "harness" = system prompt + rules + workflow/protocol text + harness flags
  (answer_file, never_empty, verify_helpers, size_aware, graph_view, steps,
  timeouts, ...) + optional `tool_preamble` (code preloaded in the sandbox).
  Any harness whose `tool_preamble` contains algorithm code is reported in a
  separate **code-skill tier**, never mixed with knowledge-only harnesses.

## Data (all built, graph-level disjoint across splits; see data/gh3/manifest_*.json)

Seen tasks (5): shortest_path, connected_components, cycle_detection, diameter, max_clique.
Unseen tasks (10, never used for development): reachability, common_neighbors,
triangle_counting, node_degree, edge_existence, edge_count, disconnected_nodes,
max_independent_set, min_vertex_cover, hamiltonian_path.

| role | split | nodes | size |
|---|---|---|---|
| train | `train` (orig) | 4-50 | 60/task (300) |
| train | `gh3_train_big` | 4-50 | ~286/task (1429) |
| train | `gh3_train_medium` | 100-300 | 40/task (200) |
| dev | `val` | 4-50 | 30/task (150) |
| dev | `val_medium` | 100-300 | 20/task (100) |
| dev | `gh3_dev_large` | 500-1000 | 10/task (50) |
| **test, seen** | `test_small_fresh`, `test_medium`, `test_large30`, `test_stress30` | 4-50 / 100-300 / 500-1000 / 2000 | 150 / 150 / 180 / 180 |
| **test, unseen** | `gh3_unseen_small` (10 tasks), `gh3_unseen_medium` (7 P tasks), `gh3_unseen_large` (7 P tasks), `gh3_unseen_np_medium` (MIS/MVC/Ham. path, 60-100) | | 189 / 140 / 70 / 60 |
| **test, real** | `grapharena_easy`, `grapharena_hard`, `graphqa_test` (100/task) | <= 50 | |

`test_large30`/`test_stress30` also contain reachability (an unseen task).

## Protocol (honesty rules)

1. Develop only on train + dev splits. **Never run a test split while
   developing**, and never edit a harness because of a test result.
2. Each track hands in at most 3 finalists, chosen on dev only, with a short
   reason. The coordinator runs all finalists + baselines on all test splits
   (3 reps for seen/unseen synthetic, 1 rep for the real benchmarks) at the end.
3. Report everything that was tried, including what did not help.
4. Shared code: only additive, default-off changes; keep `pytest` green.

## Tracks

| track | question | dir |
|---|---|---|
| T1 engineer | What does a carefully engineered *knowledge-only* harness (prompt, rules, workflow, flags) reach, designed from failure analysis on train/dev? | `t1_engineer/` |
| T2 skills | Does preloaded *code* help (generic primitives vs task solvers vs skills mined from the model's own correct code), and does it transfer to unseen tasks? | `t2_skills/` |
| T3 optimize + data | Can automatic optimizers (SkillOpt / RRSI / GEPA) find a good no-library harness, and is the training data enough (amount, task mix, size mix, critic strength)? | `t3_optimize/` |
| T4 components | Which single components improve results (answer file, verification, step budget, token budget, thinking mode, self-consistency, worked examples, planning scaffold, graph view)? | `t4_components/` |

Final: coordinator evaluation of all finalists on all locked test splits,
plus a cross-model check (the best harness on another model), then REPORT.md.

## Update 2026-11-24 (after first baseline dev runs)

`baseline_c_scale_nolib` (the original start point) is much weaker without
NetworkX than the plain `baseline_a_py_nolib` (val 65.7 vs 80.0, val_medium 47
vs 76, gh3_dev_large 42 vs 72; diameter 13 vs 65 on val). The v2 rules and/or
the scale components hurt in this setting. All tracks were told to treat
`baseline_a_py_nolib` as the main reference to beat and base for comparisons.
Known wording bug: in no-NetworkX mode the user message still says "inspect
`G`" (only adj/edge_list/nodes exist); the model rarely tries `G`.
