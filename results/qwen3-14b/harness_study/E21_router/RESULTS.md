# C7/E21: specialists + routers (Qwen3-14B)

Dev accuracy (val + val_medium + gh3_dev_large): baseline_c_scale 98.7, rrsi_baseline_a_valmed 94.7, baseline_b 93.3, spec_clique 92.7, baseline_b_v2 91.7, baseline_a 90.7, spec_sparse 90.3, spec_clique_valmed 83.7, spec_dense 80.7
Best single harness on dev: **baseline_c_scale**

Learned router (best dev harness per task x class): connected_components/dense -> baseline_a; connected_components/sparse -> baseline_a; cycle_detection/dense -> baseline_a; cycle_detection/sparse -> baseline_a; diameter/dense -> baseline_a; diameter/sparse -> baseline_c_scale; max_clique/dense -> baseline_c_scale; max_clique/sparse -> baseline_c_scale; shortest_path/dense -> baseline_a; shortest_path/sparse -> baseline_a

| split | router | rep1 | rep2 | rep3 | mean |
|---|---|---:|---:|---:|---:|
| test_large30 | best_single | 97.8 | 98.9 | 100.0 | 98.9 |
| test_large30 | rule | 90.6 | 89.4 | 90.6 | 90.2 |
| test_large30 | rule_valmed | 97.8 | 96.1 | 97.2 | 97.0 |
| test_large30 | rule+general | 97.8 | 98.3 | 100.0 | 98.7 |
| test_large30 | learned | 100.0 | 97.2 | 98.9 | 98.7 |
| test_large30 | oracle | 100.0 | 100.0 | 100.0 | 100.0 |
| test_large30 | single:baseline_a | 87.8 | 85.0 | 87.2 | 86.7 |
| test_large30 | single:baseline_b | 81.1 | 83.3 | 82.8 | 82.4 |
| test_large30 | single:baseline_b_v2 | 96.7 | 91.1 | 93.9 | 93.9 |
| test_large30 | single:baseline_c_scale | 97.8 | 98.9 | 100.0 | 98.9 |
| test_large30 | single:rrsi_baseline_a_valmed | 95.6 | 95.0 | 98.9 | 96.5 |
| test_large30 | single:spec_sparse | 84.4 | 85.6 | 84.4 | 84.8 |
| test_large30 | single:spec_dense | 70.0 | 69.4 | 70.6 | 70.0 |
| test_large30 | single:spec_clique | 85.0 | 85.0 | 83.9 | 84.6 |
| test_large30 | single:spec_clique_valmed | 79.4 | 80.6 | 81.7 | 80.6 |
| test_stress30 | best_single | 93.3 | 92.2 | 93.9 | 93.1 |
| test_stress30 | rule | 25.0 | 25.6 | 25.6 | 25.4 |
| test_stress30 | rule_valmed | 90.6 | 92.8 | 92.8 | 92.0 |
| test_stress30 | rule+general | 92.2 | 92.8 | 92.8 | 92.6 |
| test_stress30 | learned | 97.2 | 97.8 | 97.8 | 97.6 |
| test_stress30 | oracle | 100.0 | 99.4 | 100.0 | 99.8 |
| test_stress30 | single:baseline_a | 81.1 | 80.0 | 80.6 | 80.6 |
| test_stress30 | single:baseline_b | 76.7 | 76.7 | 79.4 | 77.6 |
| test_stress30 | single:baseline_b_v2 | 78.3 | 81.1 | 80.6 | 80.0 |
| test_stress30 | single:baseline_c_scale | 93.3 | 92.2 | 93.9 | 93.1 |
| test_stress30 | single:rrsi_baseline_a_valmed | 89.4 | 92.2 | 90.6 | 90.7 |
| test_stress30 | single:spec_sparse | 79.4 | 78.3 | 78.9 | 78.9 |
| test_stress30 | single:spec_dense | 0.0 | 0.0 | 0.0 | 0.0 |
| test_stress30 | single:spec_clique | 0.0 | 0.0 | 0.0 | 0.0 |
| test_stress30 | single:spec_clique_valmed | 76.1 | 80.6 | 77.8 | 78.1 |

## Decomposition on disconnected120 (no ground truth used)

| harness | mode | task | rep accuracies | mean |
|---|---|---|---|---:|
| baseline_b_v2 | global | ALL (excl. components) | 12.2, 14.4, 11.1 | 12.6 |
| baseline_b_v2 | global | connected_components | 100.0, 100.0, 100.0 | 100.0 |
| baseline_b_v2 | global | max_clique | 36.7, 43.3, 33.3 | 37.8 |
| baseline_b_v2 | global | max_independent_set | 0.0, 0.0, 0.0 | 0.0 |
| baseline_b_v2 | global | min_vertex_cover | 0.0, 0.0, 0.0 | 0.0 |
| baseline_c_scale | global | ALL (excl. components) | 30.0, 30.0, 31.1 | 30.4 |
| baseline_c_scale | global | connected_components | 100.0, 100.0, 100.0 | 100.0 |
| baseline_c_scale | global | max_clique | 90.0, 90.0, 93.3 | 91.1 |
| baseline_c_scale | global | max_independent_set | 0.0, 0.0, 0.0 | 0.0 |
| baseline_c_scale | global | min_vertex_cover | 0.0, 0.0, 0.0 | 0.0 |
| baseline_b_v2 | decomposed | ALL (excl. components) | 20.0, 20.0, 17.8 | 19.3 |
| baseline_b_v2 | decomposed | connected_components | 100.0, 100.0, 100.0 | 100.0 |
| baseline_b_v2 | decomposed | max_clique | 60.0, 60.0, 53.3 | 57.8 |
| baseline_b_v2 | decomposed | max_independent_set | 0.0, 0.0, 0.0 | 0.0 |
| baseline_b_v2 | decomposed | min_vertex_cover | 0.0, 0.0, 0.0 | 0.0 |
| baseline_c_scale | decomposed | ALL (excl. components) | 34.4, 35.6, 33.3 | 34.4 |
| baseline_c_scale | decomposed | connected_components | 100.0, 100.0, 100.0 | 100.0 |
| baseline_c_scale | decomposed | max_clique | 100.0, 100.0, 100.0 | 100.0 |
| baseline_c_scale | decomposed | max_independent_set | 3.3, 6.7, 0.0 | 3.3 |
| baseline_c_scale | decomposed | min_vertex_cover | 0.0, 0.0, 0.0 | 0.0 |

## Reading (C7)

- **Specialists optimized on small graphs of one class overfit to small graphs.** SkillOpt (14B, 10 rounds)
  accepted 0 edits for sparse graphs (baseline A already 98.5% on them), and 2 edits each for "dense" and
  max-clique problems (val 96.3 -> 100 and 73.3 -> 100). Both accepted the switch to an `adjacency_list`
  graph view, which helps on 4-50-node graphs and does not fit the 32k context at 2,000 nodes:
  0% on test_stress30 ("no prediction" on all 180 problems). The rule router that uses them falls to 25.4%.
- **Medium-graph validation avoids this.** With val_medium of the same class, sparse and dense accepted
  nothing (already 97-100%), and max clique accepted 3 edits (65 -> 90%) while keeping the compact
  `summary` view. Evaluated (job 975548, 3 reps): max clique on test_stress30 **93%** (rep1) vs 37% for
  baseline A and 0% for the small-graph clique specialist; overall 80.6 / 78.1 on large30 / stress30
  (it was tuned for max clique only, so it is weak on diameter). The valmed rule router (max clique ->
  valmed clique specialist, everything else -> baseline A, since the sparse/dense valmed runs kept A)
  reaches 97.0 / 92.0 on large30 / stress30, close to the best single harness (98.9 / 93.1) and far
  above the small-graph rule router (90.2 / 25.4).
- **A learned router over the general harnesses does help at scale.** Fitted on dev splits only (best dev
  harness per task x graph class), it sends cycle detection, components and shortest path to baseline A and
  diameter and max clique to the scale-aware harness: test_stress30 **97.6%** vs 93.1% for the best single
  harness (scale-aware) and 99.8% for the per-problem oracle; test_large30 98.7% vs 98.9% (tie).
  The gain comes from avoiding the scale-aware harness's weakness on cycle detection at 2,000 nodes.
- **Decomposition** (each component solved by its own call, combined without the ground truth) helps when
  the per-component solver is reliable: max clique 91.1 -> 100% (scale-aware) and 37.8 -> 57.8% (v2) on
  disconnected 400-2,000-node graphs; MIS and MVC stay at 0-3% because per-component optimality is still
  NP-hard at 80-100 nodes. Connected components is 100% either way (decomposition gives it away).
- Correction to the 4B result: its "decomposition + repair 12/12" used the exact solution to repair
  components (see analysis/CONSISTENCY_FIXES.md #12); this table is the oracle-free version.
