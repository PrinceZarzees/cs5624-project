# Gemma-4-12B-it: optimizer run directly on Gemma (2026-11-29)

Question: does optimizing the harness *for Gemma* beat reusing the Qwen-optimized harness?
Same config as Qwen's a_so_big6_val_r20 (SkillOpt, start baseline_a_py_nolib, gh3_train_big
6/task, val acceptance, 20 rounds). Actor = critic = Gemma-4-12B-it. Dev eval 3 reps, no curve.

- seed 1: `sbatch -M falcon -p l40s_normal_q --qos=fal_l40s_normal_short --time=12:00:00 --job-name=gemma_t3_so_r20_s1 -o "results/gemma-4-12b/gh3_t3_optimize/logs/%x_%j.out" --export=ALL,MODEL_PATH=/common/data/models/google--gemma-4-12B-it,SERVED_NAME=gemma-4-12b-it,T3_ROOT=results/gemma-4-12b/gh3_t3_optimize,PAR=1,OPT_WORKERS=32,CURVE=0,RUNS=a_so_big6_val_r20_s1 scripts/gh3/t3_optimize.sbatch` -> Submitted batch job 972742 on cluster falcon
- seed 2: `sbatch -M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short --time=12:00:00 --job-name=gemma_t3_so_r20_s2 -o "results/gemma-4-12b/gh3_t3_optimize/logs/%x_%j.out" --export=ALL,MODEL_PATH=/common/data/models/google--gemma-4-12B-it,SERVED_NAME=gemma-4-12b-it,T3_ROOT=results/gemma-4-12b/gh3_t3_optimize,PAR=1,OPT_WORKERS=32,CURVE=0,RUNS=a_so_big6_val_r20_s2 scripts/gh3/t3_optimize.sbatch` -> Submitted batch job 9110461 on cluster tinkercliffs

## Reps 2-3 for the Gemma rows we compare against (baseline_a_py_nolib, Qwen-optimized a_so_big6_val_r20_s1)
- seen: Submitted batch job 9110462 on cluster tinkercliffs
- unseen: Submitted batch job 972743 on cluster falcon

## Moved to tinkercliffs (falcon queue was slow): 972742 -> Submitted batch job 9110515 on cluster tinkercliffs ; 972743 -> Submitted batch job 9110516 on cluster tinkercliffs

## Result and test eval (2026-11-29)
Dev (3 reps): s1 val 75.6 / val_medium 77.7 / dev_large 64.7; s2 val 98.2 / val_medium 98.0 / dev_large 76.0.
Picked s2 on dev only; copied to harnesses/gemma_opt_so_big6_s2.json (distinct name: the crossmodel
runs dir already has the Qwen-optimized a_so_big6_val_r20_s1). Test, 3 reps, OUT_ROOT=results/gemma-4-12b/gh3_crossmodel/runs:
- seen (test_small_fresh test_medium test_large30 test_stress30): Submitted batch job 9121293 on cluster tinkercliffs
- unseen (gh3_unseen_small/medium/large/np_medium): Submitted batch job 9121294 on cluster tinkercliffs

## Test results (Nov 29, jobs 9121293/9121294 COMPLETED)
gemma_opt_so_big6_s2 on Gemma, 3 reps: small 96.4, medium 93.6, large30 83.5, stress30 71.7,
unseen small 78.0, medium 81.4, large 80.0, np_medium 24.4.
Qwen-tuned a_so_big6_val_r20_s1 on Gemma (3 reps): 78.7 / 82.2 / 79.1 / 72.0 / 70.9 / 78.8 / 79.0 / 41.7.
Summary: tuning on Gemma wins up to medium size, ties on stress30, loses on unseen NP-hard. Report §5.9.
