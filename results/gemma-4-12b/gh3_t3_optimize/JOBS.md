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
