# E19: optimizer seeds (R3) and 32B with the fixed S (R5)

Submitted 2026-12-08 ~14:20 ET, all on **falcon** (l40s_normal_q, QOS fal_l40s_normal_short,
account psgroup). Machine-readable ledger: `submitted_20261208_142030.tsv` (same folder).
Hard deadline for all results: Dec 10, 18:00 ET.

Note: the first submission (14:09, jobs 1059330-1059360, `CANCELLED_submitted_20261208_140938.tsv`)
was cancelled because the smoke job hit the 600 s vLLM startup timeout (cold imports took ~9 min
on fal033). All E19 scripts now default to `VLLM_STARTUP_TIMEOUT=1800`, and everything was
resubmitted at 14:20.

## What runs

**R3 (Qwen3-14B actor + critic, start harness A).** SkillOpt, GEPA and RRSI, each with small
validation (`data/val.jsonl`, 4–50 nodes) and medium validation (`data/val_medium.jsonl`,
100–300 nodes), with 2 new seeds (5625, 5626). The original E3 runs are seed 5624. Settings are
identical to E3: 10 rounds, 6 train/task; val 30/task small (RRSI 15/task per view), 20/task
medium (RRSI 10/task). For GEPA, 2 candidates per round.

What differs between seeds:
- the train problems the critic sees each round (`random.Random(seed*1000 + round)`);
- the val order (the full val set is used, so the same problems);
- a fresh response cache, so the critic (temperature 0.7 for SkillOpt/RRSI, 0.8 for GEPA) draws
  new proposals.

The actor runs at temperature 0. Nothing else changes.

Each optimizer job is followed by an eval job (`--dependency=afterok`) that tests the best
harness on `test_stress30` (180 problems, 2,000 nodes, `--no-trajectories`, as E18; report the
5 original tasks) and `test_small_fresh` (150), with 3 repeats. If no edit was accepted the eval
job writes `eval/UNCHANGED.json` and uses no GPU; the run then counts as harness A.

Extra jobs:
- 1059445: SkillOpt small-val seed 5624 on stress30 (the original only had the old stress split).
- 1059446: harness A on test_small_fresh × 3 (start row and UNCHANGED fallback).

**R5.** Qwen3-32B (2× L40S, TP=2, thinking off) with harness S (`baseline_c_scale`, check
helpers on). It runs with the current `sandbox.py`, which includes both check-helper fixes. The
harness hash (1f764b279afdea6d) is the same as the old `results/qwen3-32b/scaling/baseline_c_scale`
rows; those used the buggy helpers. test_large30 + test_stress30, 3 repeats, trajectories kept.

## Jobs

| Job | Kind | Method | Val | Seed | Depends on |
|---|---|---|---|---|---|
| 1059418 | smoke optimize (1 round, 1 train/val per task) | skillopt | valmed | 1 | – |
| 1059419 | smoke eval (1 problem per task, 1 rep) | skillopt | valmed | 1 | 1059418 |
| 1059420 | **R5** 32B fixed S, large30 + stress30 × 3 | – | – | – | – |
| 1059421 / 1059422 | optimize / eval | skillopt | small | 5625 | smoke / 1059421 |
| 1059423 / 1059424 | optimize / eval | skillopt | valmed | 5625 | smoke / 1059423 |
| 1059425 / 1059426 | optimize / eval | gepa | small | 5625 | smoke / 1059425 |
| 1059427 / 1059428 | optimize / eval | gepa | valmed | 5625 | smoke / 1059427 |
| 1059429 / 1059430 | optimize / eval | rrsi | small | 5625 | smoke / 1059429 |
| 1059431 / 1059432 | optimize / eval | rrsi | valmed | 5625 | smoke / 1059431 |
| 1059433 / 1059434 | optimize / eval | skillopt | small | 5626 | smoke / 1059433 |
| 1059435 / 1059436 | optimize / eval | skillopt | valmed | 5626 | smoke / 1059435 |
| 1059437 / 1059438 | optimize / eval | gepa | small | 5626 | smoke / 1059437 |
| 1059439 / 1059440 | optimize / eval | gepa | valmed | 5626 | smoke / 1059439 |
| 1059441 / 1059442 | optimize / eval | rrsi | small | 5626 | smoke / 1059441 |
| 1059443 / 1059444 | optimize / eval | rrsi | valmed | 5626 | smoke / 1059443 |
| 1059445 | eval stress30 only | skillopt | small | 5624 | smoke |
| 1059446 | harness A, test_small_fresh × 3 | – | – | – | smoke |

"smoke" = `afterok:1059418:1059419`. If the smoke fails, every dependent job stays pending
(DependencyNeverSatisfied): cancel, fix, and resubmit.

## Outputs

- `E19_optimizer_seeds/<method>_baseline_a_<small|valmed>_s<seed>/opt/` holds the optimizer
  output (best_harness.json, history.jsonl, candidates/, cache.sqlite).
- `.../eval/{harness.json, rep<R>/<split>/}` holds the test runs, or `eval/UNCHANGED.json`.
- `*_s5624/opt` are symlinks to the original `E3_optimizers/<method>_baseline_a[_valmed]`.
- `start_baseline_a/rep<R>/test_small_fresh/` is the start row.
- `_smoke/` is the smoke test (ignore).
- `results/qwen3-32b/scaling/baseline_c_scale_fixed/<split>/rep<R>/` is R5.
- Slurm logs: `results/qwen3-14b/harness_study/logs/q14b_e19_*_<job>.out`,
  `q32b_scale_fixed_<job>.out`.

Scripts: `scripts/qwen14b/run_e19_optimize.sbatch`, `run_e19_eval.sbatch`, `run_e19_start_a.sbatch`,
`run_e19_32b_scale_fixed.sbatch`. All are resumable: resubmit the same command after a timeout.

Resubmit example:
`sbatch -M falcon --export=ALL,METHOD=gepa,VAL=valmed,SEED=5625 scripts/qwen14b/run_e19_optimize.sbatch`
(Tinkercliffs overflow: add `-M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short`.)

## Aggregate

```
python3 analysis/scripts/e19_aggregate.py
```

This writes `e19_per_run.csv` (one row per method × val × seed) and `e19_summary.{csv,md}`
(mean ± sd over seeds) in this folder. 32B summary:

```
for s in test_large30 test_stress30; do for r in 1 2 3; do python3 -c "import json,sys;rs=[json.loads(l) for l in open(sys.argv[1]) if json.loads(l)['task']!='reachability'];print(sys.argv[1], round(100*sum(r['correct'] for r in rs)/len(rs),1))" results/qwen3-32b/scaling/baseline_c_scale_fixed/$s/rep$r/scores.jsonl; done; done
```

32B rows use the 5 original tasks, to compare with 14B S = 100.0 on stress30 and the old 32B row.
