# T2 skills: status (2026-11-24, TRACK FINISHED)

Round 2 done, err=0. FINALISTS.json written (solvers = ceiling, mined, prim_doc2).
REPORT.md: the subagent's write was blocked by a tool guard; the full text was handed back to the coordinator to save.
No further jobs. Open problems: answer_file for long diameter paths; prim_doc2+mined; a generic cycle primitive.


## Done
- Base switched to `baseline_a_py_nolib` (coordinator request). Variants change only
  `tool_preamble` (comment block documenting the helpers + one import line of a frozen
  library file in `skills/`). No rules are added. "No preamble" reference = coordinator's
  `results/qwen3-14b/gh3/baselines/runs/baseline_a_py_nolib` (3 reps).
- Libraries (all unit-tested on the login node: correctness vs NetworkX, 2000-node speed
  inside the real sandbox, no name collisions, NetworkX still blocked):
  - `skills/t2_prim_v1.py` primitives (adj_sets, bfs_dist, bfs_parents, path_to, dfs_parents,
    component_labels, components, UnionFind, degrees, core_numbers, degeneracy_order,
    induced, complement, Budget). Worst sandbox run 0.3 s on 2000 nodes.
  - `skills/t2_solvers_v1.py` solvers (shortest_path, component_reps, find_cycle,
    diameter_path [exact, eccentricity bounds], max_clique [exact B&B]). 450/450
    dev+train_medium records correct, slowest 0.08 s.
  - `skills/mine.py` automatic mining pipeline (extract defs from correct solutions on 70%
    of training problems -> dedup by alpha-renamed AST -> map params by name -> test on
    the other 30% + synthetic 1000-2000-node graphs -> keep best per role -> emit library +
    doc). Debugged on the cancelled baseline_c mining data (gave 6 skills: SP path, components,
    has_cycle, find_cycle, diameter, reachable set; no clique yet). Only automatic
    transform besides renaming: a recursion-limit wrapper (`_deep`).
- Tools: `tools/make_harnesses.py` (builds harness JSONs), `tools/analyze.py` (acc, tokens,
  code runs, helper-call usage from trajectories), `skills/test_libs.py [prim|solvers|mined]`.

## Round 1 results (dev, 3 reps, err=0 everywhere)
| harness | val | val_medium | gh3_dev_large | tok/prob (val/med/large) |
|---|---:|---:|---:|---|
| baseline_a_py_nolib | 78.4+-2.7 | 76.0+-1.0 | 73.3+-1.2 | 1793 / 2311 / 5403 |
| t2_prim | 72.7+-2.4 | 72.3+-1.2 | 64.7+-1.2 | 2773 / 3325 / 6089 |
| t2_solvers (ceiling) | 100.0+-0 | 99.0+-0 | 92.0+-0 | 1409 / 1888 / 4910 |

Why t2_prim hurts (from scores + trajectories, all 9 dev runs):
- Almost all of the loss is **diameter**: val 65.6->35.6, val_medium 95->36.7, large 60->23.3.
  110/180 prim diameter answers are only the **two endpoints** `[a, b]` ("no edge between a and b").
  The model does not call the helpers for diameter (use% 0-3), but its own code changes:
  it imitates the distance-only style of the doc (`bfs_dist`), finds the right far pair, and
  answers with the pair instead of the path (base: writes `bfs_shortest_path` and returns the path).
  So it is a priming / wrong-output effect, not helper bugs or time.
- cycle_detection slightly worse (val 70->63, large 70->50): no cycle helper in prim, model's own
  DFS returns True instead of a cycle, then it invents nodes ([0, 1, ..., 28] -> "unknown node").
  Base fails the same way but with real node ids.
- max_clique **better** (val +8, val_medium +43, large +13): invalid cliques drop from 58 to 3
  (answers are valid but sometimes not maximum). Helpers called in ~40/180 (degrees, core_numbers).
- components / shortest_path: 100 both, helpers used 100%.
- Cost: +~1000 prompt tokens/problem (the 18-line doc is resent every step).

Mined variant (job 8975629): mining itself worked (4 skills from baseline_a's correct code:
has_cycle [bool], bfs_shortest_path(start, adj) [distances], max_clique(adj, nodes) [clique
enumeration, 5 s on 2000 nodes], bfs_shortest_path_2(adj, start, end) [path]; no components
skill, no diameter skill (compute_diameter returned an int -> 0/51 held-out); see
`skills/mined/mining_log_v1.json`). The job then stopped at the unit test because test_libs.py
mapped args by entry name and two kept skills share `bfs_shortest_path`. Fixed (map by
position); the test passes on the login node (worst 2000-node sandbox run 5.9 s). Library
unchanged (still the frozen v1).

## Round 2 (submitted 2026-11-24, tinkercliffs)
| job | harnesses | question |
|---|---|---|
| 8977564 gh3_t2_mined | t2_mined, t2_prim_mined | do mined skills help; does prim+mined fix prim's diameter loss? |
| 8977565 gh3_t2_prim2 | t2_prim_doc2, t2_prim_small | does a need-indexed doc (path_to says "full node list, not just the endpoints") fix diameter; does a 7-helper set do as well with fewer tokens? |

New code (T2-owned files only): `tools/make_harnesses.py` (PRIM_DOC2, PRIM_SMALL_DOC, explicit
`names=` import for a subset), `tools/analyze.py` (reads explicit imports), `skills/test_libs.py`
(test_mined fix). Old harness JSONs unchanged.

## What to check when they finish
1. `python analysis/scripts/gh3_aggregate.py results/qwen3-14b/gh3/t2_skills/runs results/qwen3-14b/gh3/baselines/runs --harness baseline_a_py_nolib t2_prim t2_prim_doc2 t2_prim_small t2_mined t2_prim_mined t2_solvers --by-task` (err=0 in every cell; if not, resubmit the same command).
2. `python results/qwen3-14b/gh3/t2_skills/tools/analyze.py --by-task` (use%, tok/prob).
3. Diameter endpoint-only count (same script as round 1: scores notes "no edge between" with
   2 answer nodes) for doc2/small/prim_mined.

## Next step depending on outcome
- doc2 or small >= baseline_a on all 3 splits -> it is the prim finalist; pick the cheaper if tied.
- diameter still endpoints-only -> the doc cannot undo the priming; try prim_v2 library with
  a generic `tree_path(parent, u, v)` / `farthest(adj, s)` or drop bfs_dist from the doc (one job).
- mined: if t2_mined >= baseline_a -> finalist (mined tier). Note the mined clique skill is an
  exponential clique enumeration; check gh3_dev_large max_clique time/timeouts.
- Then write REPORT.md + FINALISTS.json (up to 3, tier "code": best prim, best mined, solvers
  as reference ceiling only if a slot is free).

## Round 1 plan notes (kept for reference)
### round-1 next steps
- If helpers are rarely called (use% low) -> try a v2 doc that names the helper per need
  (still doc-only text) or show full code inline; one job, 3 reps.
- If prim helps on diameter/components but not clique -> consider prim_v2 adding a generic
  bounded search helper? (Only if generic; do not add task solvers to prim.)
- If mined is empty for clique/diameter -> report as finding (model's own code too slow/wrong);
  optionally v2 mining from baseline_a + T2 prim runs on train pools.
- Then choose finalists (best prim, best mined, solvers as reference), write REPORT.md,
  FINALISTS.json.
