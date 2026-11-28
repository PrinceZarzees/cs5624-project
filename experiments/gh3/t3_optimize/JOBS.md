# T3 jobs (every sbatch command, with job ids)

Run-name grammar and fixed settings: `scripts/gh3/t3_configs.sh`. Job script: `scripts/gh3/t3_optimize.sbatch`
(optimizers, then final-harness dev eval 3 reps, then 1-rep checkpoint curve).

## Phase 1
- `sbatch -M falcon -p l40s_normal_q --qos=fal_l40s_normal_short --job-name=gh3_t3_p1a --export=ALL,RUNS="so_big6_val_s1 so_big6_val_s2" scripts/gh3/t3_optimize.sbatch` -> Submitted batch job 938347 on cluster falcon
- `sbatch -M falcon -p l40s_normal_q --qos=fal_l40s_normal_short --job-name=gh3_t3_p1b --export=ALL,RUNS="so_train6_val_s1 so_big24_val_s1" scripts/gh3/t3_optimize.sbatch` -> Submitted batch job 938348 on cluster falcon
- `sbatch -M falcon -p l40s_normal_q --qos=fal_l40s_normal_short --job-name=gh3_t3_p1c --export=ALL,RUNS="so_big6_vmed_s1 so_mix6_val_s1" scripts/gh3/t3_optimize.sbatch` -> Submitted batch job 938349 on cluster falcon
- `sbatch -M falcon -p l40s_normal_q --qos=fal_l40s_normal_short --job-name=gh3_t3_p1d --export=ALL,RUNS="rrsi_big6_val_s1 so_big6_vboth_s1" scripts/gh3/t3_optimize.sbatch` -> Submitted batch job 938350 on cluster falcon

938348, 938349, 938350 were cancelled (938348 after ~15 min, the others before starting) when the
coordinator reported that baseline_c_scale_nolib is much weaker than baseline_a_py_nolib. The
data-factor grid was moved to start = baseline_a_py_nolib (run names with prefix `a_`).
938347 (start c, 2 seeds) was kept as the "repair a weak harness" experiment. It runs its two
optimizers one after the other (bug in the PAR slot counter, fixed for later jobs).

## Phase 1 (start = baseline_a_py_nolib)
- `sbatch -M falcon -p l40s_normal_q --qos=fal_l40s_normal_short --job-name=gh3_t3_a1 --export=ALL,RUNS="a_so_big6_val_s1 a_so_big6_val_s2" scripts/gh3/t3_optimize.sbatch` -> Submitted batch job 938391 on cluster falcon
- `sbatch -M falcon -p l40s_normal_q --qos=fal_l40s_normal_short --job-name=gh3_t3_a2 --export=ALL,RUNS="a_so_train6_val_s1 a_so_big24_val_s1 a_so_train24_val_s1" scripts/gh3/t3_optimize.sbatch` -> Submitted batch job 938392 on cluster falcon
- `sbatch -M falcon -p l40s_normal_q --qos=fal_l40s_normal_short --job-name=gh3_t3_a3 --export=ALL,RUNS="a_so_big6_vmed_s1 a_so_mix6_val_s1 a_so_mix6_vboth_s1" scripts/gh3/t3_optimize.sbatch` -> Submitted batch job 938393 on cluster falcon

## Phase 2 (start = baseline_a_py_nolib; submitted together, run as slots free)
- `sbatch -M falcon -p l40s_normal_q --qos=fal_l40s_normal_short --job-name=gh3_t3_a4 --export=ALL,RUNS="a_so_big6_vboth_s1 a_so_big6_val_r20_s1 a_rrsi_big6_val_s1" scripts/gh3/t3_optimize.sbatch` -> Submitted batch job 938411 on cluster falcon
- `sbatch -M falcon -p l40s_normal_q --qos=fal_l40s_normal_short --job-name=gh3_t3_a5 --export=ALL,RUNS="a_gepa_big6_val_s1 a_rrsi_big6_vmed_s1 a_so_big6_vmed_s2" scripts/gh3/t3_optimize.sbatch` -> Submitted batch job 938412 on cluster falcon
- `sbatch -M falcon -p l40s_normal_q --qos=fal_l40s_normal_short --job-name=gh3_t3_a6 --export=ALL,RUNS="a_so_train6_val_s2 a_so_big24_val_s2 a_so_mix6_val_s2" scripts/gh3/t3_optimize.sbatch` -> Submitted batch job 938413 on cluster falcon
- `sbatch -M falcon -p l40s_normal_q --qos=fal_l40s_normal_short --job-name=gh3_t3_a7 --export=ALL,RUNS="a_so_mix6_vboth_s2 a_so_big6_vboth_s2 a_so_big6_val_s3" scripts/gh3/t3_optimize.sbatch` -> Submitted batch job 938414 on cluster falcon
- `sbatch -M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short --gres=gpu:2 --job-name=gh3_t3_c32 --export=ALL,RUNS="a_so_big6_val_c32_s1 a_so_big6_val_c32_s2",CRITIC_MODEL_PATH=/common/data/models/qwen--Qwen3-32B,CRITIC_NAME=qwen3-32b,CRITIC_MAX_LEN=24576 scripts/gh3/t3_optimize.sbatch` -> Submitted batch job 8975619 on cluster tinkercliffs
