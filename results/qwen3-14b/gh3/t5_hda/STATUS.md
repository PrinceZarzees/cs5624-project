# T5 (HDA): status (2026-11-27, track finished)

## Question
Can the model write ONE solver program per task (the HDA idea from `hda_pipeline/`),
frozen and run with no LLM at test time, instead of solving each instance as an agent?
And are model-written solvers as good as hand-written ones (t2_solvers) when preloaded
as skills?

## What I built (new files only; no shared code changed)
- `scripts/gh3/hda/hda_common.py`: task statements (from `graphharness.tasks` question
  text with symbolic params, e.g. `params['source']`), the program contract
  `solve(adj, nodes, edge_list, params)`, the no-NetworkX sandbox runner, gh3 scorer.
- `scripts/gh3/hda/synth.py`: the HDA loop (up to 5 rounds, early stop when perfect).
  - `labelled`: feedback = results on a fixed train sample (40 `gh3_train_big` + 12
    `gh3_train_medium` per task): pass rate by size, failure categories, 2 smallest
    failing cases with a reference answer.
  - `statement_only`: no labels at all. The model also writes `make_params` and a
    brute-force `check`; the harness runs solve+check on 60 tiny graphs it builds
    itself (2-9 nodes, generic families) and reports disagreements.
  - both modes: runtimes on 4 unlabelled large graphs built by the harness (300-2000 nodes).
  - The model never sees dev data. Best-so-far program (by train/self-test score) is
    shown back with its feedback.
- `scripts/gh3/hda/freeze.py`: labelled runs pick the round with best mean dev accuracy;
  statement-only runs pick by self-test score (no labels). Copies model output verbatim.
- `scripts/gh3/hda/score_programs.py` + `score_test.sbatch`: CPU scoring of a frozen
  programs dir on any split (for the coordinator). `report.py`, `make_skills.py`,
  `freeze_ensemble.py`, `sanity_synthetic.py`, `synth.sbatch`, `partB_hda_grid.sbatch`.
- Limits per problem: 30 s wall (SIGALRM inside the sandbox), 2 GiB, NetworkX blocked,
  network isolated (same as the code-tier harnesses).

Infrastructure lesson (cost 1 cancelled job): one sandbox per problem creates one network
namespace each; at a high rate the node stalls ~8-10 s now and then, which looked like
timeouts on trivial programs. Fixed by running a batch of problems in one sandbox process
with a per-problem alarm.

## Results (dev; seen tasks; pure programs, no LLM at test time)

| frozen programs | mode | model | val | val_medium | gh3_dev_large | LLM tokens (prompt/completion) |
|---|---|---|---:|---:|---:|---|
| `programs/qwen_lab` | labelled | Qwen3-14B think | **100.0** | **100.0** | **100.0** | 2.7k / 25.1k (5 calls) |
| `programs/qwen_so` (seen part) | statement-only | Qwen3-14B think | **100.0** | **100.0** | **100.0** | (seen part) ~3.9k / 33.6k |
| `programs/qwen_lab_nothink` | labelled | Qwen3-14B no-think | 100.0 | 100.0 | 100.0 | 9.2k / 2.3k (10 calls) |
| `programs/qwen_so_nothink` | statement-only | Qwen3-14B no-think | 100.0 | 100.0 | 100.0 | 44.5k / 19.0k (all 15 tasks) |
| `programs/qwen_lab_s2` | labelled, seed 2 | Qwen3-14B think | 94.0 | 91.0 | 90.0 | 10.5k / 57.8k |
| `programs/qwen_so_s2` | statement-only, seed 2 | Qwen3-14B think | 100.0 | 100.0 | 100.0 | 28.4k / 94.6k (all 15 tasks) |
| `programs/gemma_lab` | labelled | Gemma-4-12B-it think | 60.0 | 60.0 | 60.0 | 21k / 263k |
| `programs/gemma_so` | statement-only | Gemma-4-12B-it think | 52.7 | 51.0 | 50.0 | 29k / 357k |
| `programs/gemma_lab_nothink` | labelled | Gemma-4-12B-it no-think | 100.0 | 100.0 | 100.0 | 6.7k / 4.3k |
| `programs/gemma_so_nothink` | statement-only | Gemma-4-12B-it no-think | 100.0 | 100.0 | 100.0 | 23.9k / 29.7k |

References (agent, 3 reps): baseline_a_py_nolib 78.4/76.0/73.3; t2_solvers 100/99/92.

Runtime of the frozen programs (qwen_lab, per problem): every task < 0.01 s except
diameter (mean 0.26 s, max 0.4 s on 500-1000 nodes; all-pairs BFS). Scoring a whole dev
split takes seconds on CPU. qwen_so_s2's max_clique uses its 20 s time check on some
graphs (max 17 s) but is still correct.

Per task (qwen_lab and qwen_so): 100% on every task and split. Round curves
(`python scripts/gh3/hda/report.py <run>`): with thinking, Qwen solved every seen task in
round 1 (labelled and statement-only), so the feedback loop was not needed in the main
run. Where round 1 failed, feedback fixed it: no-think cycle_detection (56 -> 100 dev at
round 3), no-think max_clique (0 -> 100 at round 4), Gemma no-think cycle_detection
(round 3), seed-2 max_clique (round 2), seed-2 statement-only triangle/shortest path.
One failure to recover: seed-2 labelled cycle_detection (returned 2-node "cycles",
then paths without the closing edge, then KeyErrors; best 58 dev).

### Agent with model-written skills (eval.sbatch, Qwen3-14B, 3 reps, err=0)

| harness | val | val_medium | gh3_dev_large | tokens/problem |
|---|---:|---:|---:|---|
| baseline_a_py_nolib | 78.4+-2.7 | 76.0+-1.0 | 73.3+-1.2 | 1793 / 2311 / 5403 |
| t2_solvers (hand-written) | 100.0+-0 | 99.0+-0 | 92.0+-0 | 1409 / 1888 / 4910 |
| **t5_hda_skills** (model-written, qwen_lab) | **100.0+-0** | **99.0+-0** | **92.0+-0** | 1415 / 1893 / 4914 |
| t5_hda_skills_all (15-task dispatcher, qwen_so) | 98.4+-0.4 | 99.0+-0 | 90.0+-0 | 2476 / 3111 / 5673 |

t5_hda_skills ties t2_solvers on every task and split. Its misses are the same diameter
problems (val_medium 95, dev_large 60): the helper returns the right path but the agent
fails to copy a long path into the answer (answer transport, not solving). The pure
program avoids that, which is why programs score 100 where the agent scores 92.
t5_hda_skills_all: val cycle_detection 92 (in the failures I checked, the agent did not call
hda_solve at all and answered by hand, e.g. `[a, b, c]` or a 2-node "cycle"; the longer
15-task doc seems to make it skip the tool more often) and dev_large diameter 50.

## Unseen tasks (statement-only, frozen in `programs/qwen_so`; no unseen data opened)
Synthesis: 12 of 15 tasks perfect in round 1. Hamiltonian path reached self-test 1.0 in
round 3. MIS and MVC never passed the large-graph timing probes (exact search, no time
check, despite the contract asking for one); best self-test 0.94.
Diagnostic only (fresh random ER/BA/WS graphs built by `sanity_synthetic.py` with
NetworkX truth; NOT a test split, nothing was changed because of it):
- all 7 polynomial unseen tasks: 30/30 small (5-50 nodes) and 10/10 medium (100-300).
- Runtime on 12 random 60-100-node graphs: MIS 7 finish / 5 time out; MVC 0 / 12 finish
  (all time out); Hamiltonian path 6 / 6. So expect low scores on `gh3_unseen_np_medium`.

NP sanity accuracy: not measured. Building exact NetworkX truth for MIS/MVC on my random
5-80-node graphs did not finish within 25-40 min on the login node (twice), so I stopped.
Only the runtime check above exists for the NP unseen tasks.

Negative result: picking per task across 3 statement-only runs by self-test score
(`programs/qwen_so_ens3`, label-free) chose an MVC program that brute-forces graphs with
<= 9 nodes (exactly the self-test size) and uses a greedy 2-approximation above that. It
passes every self-test and probe but is rarely optimal on real sizes. Tiny-graph
self-tests can be gamed; I did not make ens3 a finalist.

## Part B: teammate's hda_pipeline with Qwen3-14B (GPU, BF16, no-think)
Unchanged code, given statement, k=5, 3 iterations, seed 0, temperature 0.2 (as in
experiments/hda); data regenerated with the pipeline's own generators into
`partB/data_hda*`. Runs: `partB/runs_phase1`, `partB/runs_phase2` (final.json per task).
Wall: 12 min total on one A100 (teammate: CPU, Qwen3-4B Q4).

| task | Qwen3-4B (teammate) val / test small..stress | Qwen3-14B val / test small..stress |
|---|---|---|
| 8 tasks (sp, reach, cc, cycle, common nbrs, bipartite, mst, + triangle) | 1.0 / 100% (triangle large 96.7) | 1.0 / 100% (triangle large 93.3) |
| diameter | 0.9 / 77.5, 80, 83.3, 70, 80 | **1.0 / 100 all** |
| max_flow | 1.0 / 100,100,100,100, **30** | 0.48 / 57.5, 60, 50, 75, 80 |
| max_clique (q, test_small) | 0.944 / 0.931 | **1.0 / 1.0** (medium 0.9, large 0.875, xl/stress 1.0) |
| MIS (q, test_small) | 0.965 / 0.971 | 0.95 / 0.95 (medium+ all TLE -> 0) |
| MVC (q, test_small) | 0.455 / 0.490 (feasible) | **0.0 / 0.0** (all WA: infeasible covers) |

So 14B fixes diameter and clique, is worse on max_flow and MVC. The grid script crashed
only in its last print for quality tasks (`KeyError: 'accuracy'`); all final.json files
were written first.

## What helped / what did not
- Writing one program per task works extremely well for these tasks: 100% dev on all
  seen tasks with no LLM at test time, from ~25k generated tokens total, once.
- Labels were not needed: statement-only synthesis matched labelled synthesis on seen
  dev (100 vs 100, two seeds). Labels mainly help when round 1 is wrong.
- Thinking: not needed for Qwen (no-think also 100, ~10x fewer tokens, but needed more
  rounds). Gemma with thinking failed (systematic SyntaxErrors: stray ')' in 3/5 tasks,
  and outputs hitting the 24k cap); Gemma without thinking reached 100.
- Seed variance is real: 1 of 4 Qwen-think runs left one task broken (seed-2 cycle).
- Model-written skills = hand-written skills as agent tools (t5_hda_skills = t2_solvers).
- NP-hard unseen tasks are the weak spot: exact searches with no time cap, and the
  self-test can be gamed.

## Cost
GPU: about 3.0 A100-hours over all jobs (main synthesis 24 min, Gemma 50+13 min,
ablations 19+22 min, skills eval 32 min, Part B 12 min, cancelled 5.5 min).
Synthesis tokens, main Qwen run: 30.2k prompt + 147.5k completion for all 15 tasks
(labelled seen 2.7k/25.1k; statement-only 15 tasks 27.4k/122.4k, of which MIS/MVC/HP
70k). Test-time cost of the program tier: 0 tokens, < 1 s per problem.

## For the coordinator
Score frozen programs (CPU only, no GPU):
```
sbatch -M tinkercliffs -p normal_q --export=ALL,PROGRAMS=results/qwen3-14b/gh3/t5_hda/programs/qwen_so,SPLITS="test_small_fresh test_medium test_large30 test_stress30 gh3_unseen_small gh3_unseen_medium gh3_unseen_large gh3_unseen_np_medium" scripts/gh3/hda/score_test.sbatch
```
(or directly: `source scripts/qwen14b/env.sh; GRAPH_HARNESS_SANDBOX_NETWORK=require python scripts/gh3/hda/score_programs.py results/qwen3-14b/gh3/t5_hda/programs/qwen_so <split>`).
Results land in `results/qwen3-14b/gh3/t5_hda/scores/qwen_so/<split>/summary.json`; `overall`
covers tasks with a program, `overall_all_tasks` counts missing programs as wrong
(qwen_so has all 15 tasks). Verified on a normal_q CPU node with the dev splits (job 9066155).
Agent harnesses: `harnesses/t5_hda_skills.json`, `harnesses/t5_hda_skills_all.json` with eval.sbatch.
