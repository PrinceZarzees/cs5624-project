# C5: HDA (model writes one C++ solver per task) across models

Protocol (all models): k=5 examples, 3 iterations, 8 tool steps, seeds 0-2, 32k context (gpt-oss 64k).
Accuracy = share of test graphs solved exactly by the frozen program (no LLM at test time).

## Phase 1: 10 polynomial tasks, mean over tasks and seeds

| model | condition | runs | val | test_small | test_medium | test_large | test_xl | test_stress |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Qwen3-4B | given | 30 | 0.986 | 0.983 | 0.967 | 0.958 | 0.960 | 0.957 |
| Qwen3-4B | hidden | 30 | 0.521 | 0.584 | 0.564 | 0.551 | 0.573 | 0.580 |
| Qwen3-14B | given | 30 | 0.923 | 0.941 | 0.941 | 0.927 | 0.958 | 0.967 |
| Qwen3-14B | hidden | 30 | 0.319 | 0.422 | 0.407 | 0.391 | 0.418 | 0.430 |
| gpt-oss-120b | given | 30 | 0.990 | 0.994 | 0.991 | 0.996 | 0.993 | 0.993 |
| gpt-oss-120b | hidden | 30 | 0.991 | 0.988 | 0.990 | 0.996 | 0.992 | 0.993 |

## Phase 1 per task (mean test accuracy over 5 sizes and 3 seeds)

| task | condition | Qwen3-4B | Qwen3-14B | gpt-oss-120b |
|---|---|---:|---:|---:|
| bipartite_check | given | 1.00 | 1.00 | 1.00 |
| bipartite_check | hidden | 0.69 | 0.49 | 1.00 |
| common_neighbors | given | 1.00 | 1.00 | 1.00 |
| common_neighbors | hidden | 1.00 | 0.77 | 0.98 |
| connected_components | given | 1.00 | 1.00 | 1.00 |
| connected_components | hidden | 0.67 | 0.00 | 1.00 |
| cycle_detection | given | 1.00 | 1.00 | 1.00 |
| cycle_detection | hidden | 0.72 | 0.50 | 1.00 |
| diameter | given | 0.85 | 1.00 | 0.94 |
| diameter | hidden | 0.01 | 0.00 | 0.94 |
| max_flow | given | 0.81 | 0.65 | 1.00 |
| max_flow | hidden | 0.49 | 0.16 | 1.00 |
| mst_weight | given | 1.00 | 1.00 | 1.00 |
| mst_weight | hidden | 0.25 | 0.08 | 1.00 |
| reachability | given | 1.00 | 1.00 | 1.00 |
| reachability | hidden | 0.90 | 0.67 | 1.00 |
| shortest_path | given | 1.00 | 1.00 | 1.00 |
| shortest_path | hidden | 0.66 | 0.98 | 1.00 |
| triangle_count | given | 0.99 | 0.82 | 1.00 |
| triangle_count | hidden | 0.33 | 0.49 | 1.00 |

## Phase 2: NP-hard tasks, statement given (quality = value / best known; 0 if infeasible)

| model | task | runs | test_small | test_medium | test_large | test_xl | test_stress |
|---|---|---:|---|---|---|---|---|
| Qwen3-4B (1 seed) | max_clique | 1 | 0.93 (F 1.00) | 0.00 (F 0.00) | 0.00 (F 0.00) | 0.00 (F 0.00) | 0.00 (F 0.00) |
| Qwen3-4B (1 seed) | max_independent_set | 1 | 0.97 (F 1.00) | 0.00 (F 0.00) | 0.00 (F 0.00) | 0.00 (F 0.00) | 0.00 (F 0.00) |
| Qwen3-4B (1 seed) | min_vertex_cover | 1 | 0.49 (F 1.00) | 0.00 (F 0.00) | 0.00 (F 0.00) | 0.00 (F 0.00) | 0.00 (F 0.00) |
| Qwen3-14B | max_clique | 3 | 0.67 (F 0.67) | 0.60 (F 0.60) | 0.58 (F 0.58) | 0.67 (F 0.67) | 0.67 (F 0.67) |
| Qwen3-14B | max_independent_set | 3 | 0.29 (F 0.33) | 0.29 (F 0.33) | 0.27 (F 0.33) | 0.02 (F 0.07) | 0.02 (F 0.33) |
| Qwen3-14B | min_vertex_cover | 3 | 0.33 (F 0.67) | 0.32 (F 0.67) | 0.00 (F 0.00) | 0.00 (F 0.00) | 0.00 (F 0.00) |
| gpt-oss-120b | max_clique | 3 | 1.00 (F 1.00) | 1.00 (F 1.00) | 0.92 (F 0.92) | 1.00 (F 1.00) | 1.00 (F 1.00) |
| gpt-oss-120b | max_independent_set | 3 | 1.00 (F 1.00) | 0.99 (F 1.00) | 0.94 (F 0.96) | 0.18 (F 0.53) | 0.05 (F 1.00) |
| gpt-oss-120b | min_vertex_cover | 3 | 0.99 (F 1.00) | 0.93 (F 1.00) | 0.65 (F 0.67) | 0.00 (F 0.00) | 0.00 (F 0.00) |

Mean tokens per phase-1 run (prompt / completion): Qwen3-4B 76,688 / 15,150; Qwen3-14B 71,739 / 9,225; gpt-oss-120b 54,227 / 8,517
