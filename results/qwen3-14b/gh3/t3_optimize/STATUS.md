# T3 status (2026-11-24, ~16:00 EST)

## Done
- Code (additive, default off), `src/graphharness/optimizer.py` and `gepa.py`:
  `--critic-style nolib` (critic text for the no-NetworkX setting; shows the full
  rendered prompt; rejects edits that use NetworkX), `--example-select balanced`
  (critic examples round-robin over task x source split; the old code showed the
  first 12 failures by id, so mostly connected_components/cycle_detection),
  `--max-examples`, `--balance-sources` (mixed pools split each task's quota evenly
  over source splits), `--freeze-graph-view`, comma/path pools for `--train-split`
  and `--val-split` (`load_pool`), `train_problems_seen` in history.jsonl.
  GEPA also has `--critic-max-tokens` (was the actor's 768). 6 new tests in
  `tests/test_optimizer.py`; full suite: only the 2 known scipy failures.
- Checked: the critic can only change system_prompt / rules (/ graph_view unless
  frozen). block_networkx, answer_file, limits and tool_preamble are copied from
  the start harness (test `test_critic_cannot_change_flags_or_limits`).
- Scripts: `scripts/gh3/t3_configs.sh` (run-name grammar), `scripts/gh3/t3_optimize.sbatch`
  (optimizers -> final-harness dev eval 3 reps -> 1-rep eval of every earlier
  accepted checkpoint for the learning curve), `scripts/gh3/t3_analyze.py`.
- Login-node dry run of SkillOpt / RRSI / GEPA against a fake server: OK.

## Fixed settings for every run
Qwen3-14B actor (and critic unless `_c32`), max_steps 8, 10 rounds, critic-style nolib,
balanced examples (12), frozen graph_view, critic max tokens 3000. Acceptance set =
the whole split (val 150, val_medium 100, both 250; RRSI = 2 disjoint halves).

## Jobs (all submitted; evals run inside each job, nothing else to submit)
| job | cluster | runs | tests |
|---|---|---|---|
| 938347 p1a | falcon | so_big6_val_s1, so_big6_val_s2 | start = weak baseline_c: can the optimizer repair it? (runs serially, slot-counter bug, fine) |
| 938391 a1 | falcon | a_so_big6_val_s1, s2 | reference config from baseline_a (2 seeds) |
| 938392 a2 | falcon | a_so_train6_val_s1, a_so_big24_val_s1, a_so_train24_val_s1 | amount (train 60/task vs big 286/task) at batch 6 and 24; batch 6 vs 24 |
| 938393 a3 | falcon | a_so_big6_vmed_s1, a_so_mix6_val_s1, a_so_mix6_vboth_s1 | acceptance size (val_medium); training size mix (small+medium); both |
| 938411 a4 | falcon | a_so_big6_vboth_s1, a_so_big6_val_r20_s1, a_rrsi_big6_val_s1 | acceptance on val+val_medium; 20 rounds; RRSI |
| 938412 a5 | falcon | a_gepa_big6_val_s1, a_rrsi_big6_vmed_s1, a_so_big6_vmed_s2 | GEPA; RRSI with medium acceptance; 2nd seed of vmed |
| 938413 a6 | falcon | a_so_train6_val_s2, a_so_big24_val_s2, a_so_mix6_val_s2 | 2nd seeds of amount / batch / mix |
| 938414 a7 | falcon | a_so_mix6_vboth_s2, a_so_big6_vboth_s2, a_so_big6_val_s3 | 2nd seeds of vboth; 3rd seed of reference |
| 8975619 c32 | tinkercliffs 2xA100 | a_so_big6_val_c32_s1, s2 | Qwen3-32B critic (GPU 1) vs 14B critic (compare with a_so_big6_val_s1/s2/s3) |

If a job fails or times out: resubmit the same command from JOBS.md (optimizers resume
from the SQLite cache, finished runs and evals are skipped). If the c32 critic server
fails to start on A100 (KV cache too small), resubmit on H200:
`-M tinkercliffs -p h200_normal_q --qos=tc_h200_normal_short --gres=gpu:2` without CRITIC_MAX_LEN.

## What to look at when they finish
1. `python scripts/gh3/t3_analyze.py --curve` -> run table (accepted rounds, train problems
   seen, optimizer val init->best, final dev acc 3 reps with '*' on the acceptance split,
   tokens, hours) and learning-curve rows (round 0 = baseline from coordinator runs).
2. `python analysis/scripts/gh3_aggregate.py results/qwen3-14b/gh3/t3_optimize/runs results/qwen3-14b/gh3/baselines/runs --by-task`.
3. Logs: `results/qwen3-14b/gh3/logs/gh3_t3_*.out` (err>0 / failures), `opt/<run>/optimizer.log`.
4. GPU hours: `sacct -M falcon -j <ids> -o JobName,Elapsed,AllocTRES%40` (c32 counts 2 GPUs).
5. Read the accepted rules in `harnesses/<run>.json` (check no NetworkX / no data leakage).

## Comparisons (clean splits only)
- val-acceptance runs: compare on val_medium + gh3_dev_large.
- vmed runs: val + gh3_dev_large. vboth runs: gh3_dev_large only (50 problems, noisy).
- Run-to-run spread: a_so_big6_val_s1/s2/s3 (and seed pairs). A factor "helps" only if
  its gain exceeds the seed spread.
- Questions: amount = a_so_train24 vs a_so_big24 (and train6 vs big6); batch = big6 vs
  big24; rounds = big6_val vs big6_val_r20; size mix = big6 vs mix6 (val acceptance),
  val vs vmed vs vboth acceptance; critic = c32 vs 14B; optimizer = so vs rrsi vs gepa.

## Next step depending on outcome
- If some configs beat baseline_a_py_nolib on the clean splits beyond seed spread:
  pick up to 3 finalists (FINALISTS.json, tier "knowledge"), preferring ones clean on
  gh3_dev_large + another split. Possibly one confirmation run (3rd seed) of the best config.
- If nothing beats baseline_a: report that the optimizers do not help from a strong
  simple start; check whether the bottleneck is acceptance noise (optimizer val gain vs
  clean-split change) or critic quality (c32 vs 14B, accepted-rule content).
- Then write REPORT.md (questions, tables, learning curve, cost) and FINALISTS.json.
