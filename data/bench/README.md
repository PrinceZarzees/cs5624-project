# data/bench: full GraphArena / GraphQA test files (runner-ready, no sampling)

Built by `python -m graphharness.bench_full` (called from
`scripts/qwen14b/build_data.sh`; `ONLY=v2 bash scripts/qwen14b/build_data.sh`
rebuilds just these and the v2 synthetic splits). The `*.jsonl` files are
gitignored; this README and `manifest.json` (counts, per-row exclusions,
sha256) are tracked. Used by `scripts/qwen14b/run_e6_bench_full.sbatch` (E6_bench_full)
with `--data-dir data/bench --split <name>`.

These replace the teammate's sampled subsets (`data/grapharena_eval100`,
`data/graphqa_eval50`); nothing here is sampled.

## Source

The Phase-1 converted files (old schema: `task_id`, `graph_id`, `task_type`,
prompt in `question`), symlinked into `data/` from the main checkout:

| source file | rows | task types |
|---|---:|---|
| `tasks_grapharena_easy.jsonl` (+ `graphs_grapharena.jsonl`) | 1000 | Distance 500, Connected 500 |
| `tasks_grapharena_hard.jsonl` (+ `graphs_grapharena.jsonl`) | 1000 | Distance 500, Connected 500 |
| `tasks_graphqa_test.jsonl` (graph parsed from the prompt) | 1500 | shortest_path 500, cycle_check 500, reachability 500 (all GraphQA `er` zero-shot test) |

Conversion reuses the existing adapters (`grapharena_adapter.convert_problem`,
`graphqa_adapter.convert_item`), so rows have the same form as the adapters'
output: GraphArena nodes are the original entity/person names, ground truth is
recomputed exactly with NetworkX, and every row is cross-checked against the
benchmark's own answer (GraphArena `exact_answer`, GraphQA yes/no or length).
No pickle is loaded.

## Included (what E6_bench_full evaluates)

| file | rows | per task | nodes |
|---|---:|---|---|
| `grapharena_easy.jsonl` | **1000** | shortest_path 500, connected_components 500 | 4-19 |
| `grapharena_hard.jsonl` | **998** | shortest_path 500, connected_components 498 | 15-50 |
| `graphqa_test.jsonl` | **1500** | shortest_path 500, cycle_detection 500, reachability 500 | 5-19 |
| total | **3498** | | |

All 3498 rows: recomputed truth == source answer; the ground-truth answer
scores correct and a wrong answer scores incorrect on every row
(`tests/test_bench_full.py`).

Scoring is the project's usual exact scorer (`evaluate_answer.score_response`):
the answer is the last `[...]` list. shortest_path needs a real shortest path
(GraphArena: entity names); connected_components one node per component;
cycle_detection a real cycle or `[]`; reachability a real path or `[]`. GraphQA
itself only asks for yes/no (or a length); we require a verifiable witness (the
same convention as our synthetic tasks), which is stricter than the GraphQA paper.

GraphQA answer balance: reachability 419 yes / 81 no; cycle_detection 416 yes /
84 no; shortest_path 419 with a path / 81 with **no path** (truth `[]`).
Because 81 GraphQA shortest-path pairs have no path, every GraphQA shortest_path
question (all 500, so it leaks nothing) ends with "If there is no path between
them, answer with an empty list: []." The synthetic shortest_path question is
unchanged (synthetic pairs always have a path).

## Excluded

| benchmark | task | rows | reason |
|---|---|---:|---|
| grapharena_hard | connected_components | 2 | two nodes share a name, so a named answer is ambiguous (adapter rule). Phase-1 ids `grapharena_connected_hard_0343`, `_0353` |

Task types not present in the Phase-1 files, and therefore **not** part of
E6_bench_full (no raw data in this checkout; would need the original downloads):

* GraphArena: Diameter, MCP, Neighbor, MIS, MVC, GED, MCS, TSP (only Distance and
  Connected were ingested in Phase 1; `data/raw_grapharena/` holds only those 4 pickles).
* GraphQA: node_count, edge_count, node_degree, edge_existence, connected_nodes,
  disconnected_nodes, triangle_counting, node_classification, maximum_flow (Phase 1
  ingested only shortest_path, cycle_check, reachability). node_classification and
  maximum_flow could not be checked exactly anyway (source labels / flows kept as is).

Row ids: `<task>/<bench>/<index>`, where index is the row's position among that
task type in the Phase-1 file (so the 2 excluded rows leave gaps);
`meta.phase1_task_id` has the Phase-1 id.
