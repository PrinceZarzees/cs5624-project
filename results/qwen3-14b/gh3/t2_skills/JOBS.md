# T2 skills: job log

All jobs use `scripts/gh3/eval.sbatch` (Qwen3-14B, vLLM, sandbox network isolated).
Cluster flags: `-M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short` (TC) or
`-M falcon -p l40s_normal_q --qos=fal_l40s_normal_short` (FAL).

| date | job id | cluster | purpose | status | command |
|---|---|---|---|---|---|
| 11-24 | 8975327 | TC | mining on baseline_c_scale_nolib | CANCELLED at 1031/1429 (base switched to baseline_a on coordinator's request); partial output kept in `runs_cancelled_c_mining/`, not used | `sbatch TC --job-name=gh3_t2_mine --export=ALL,HARNESSES="results/qwen3-14b/gh3/harnesses/baselines/baseline_c_scale_nolib.json",SPLITS="gh3_train_big gh3_train_medium",REPS="1",OUT_ROOT=results/qwen3-14b/gh3/t2_skills/runs/mining scripts/gh3/eval.sbatch` |
| 11-24 | 8975363 | TC | t2_prim on baseline_c base | CANCELLED before start (base switch) | - |
| 11-24 | 8975364 | TC | t2_solvers on baseline_c base | CANCELLED before start (base switch) | - |
| 11-24 | 8975566 | TC | mining: baseline_a_py_nolib on training pools, trajectories kept | done, err=0 (train_big 80.3, train_medium 74.0) | `sbatch TC --job-name=gh3_t2_mine_a --export=ALL,HARNESSES="results/qwen3-14b/gh3/harnesses/baselines/baseline_a_py_nolib.json",SPLITS="gh3_train_big gh3_train_medium",REPS="1",OUT_ROOT=results/qwen3-14b/gh3/t2_skills/runs/mining scripts/gh3/eval.sbatch` |
| 11-24 | 8975567 | TC | dev eval t2_prim, 3 reps | done, err=0 | `sbatch TC --job-name=gh3_t2_prim --export=ALL,HARNESSES="results/qwen3-14b/gh3/t2_skills/harnesses/t2_prim.json",SPLITS="val val_medium gh3_dev_large",REPS="1 2 3",OUT_ROOT=results/qwen3-14b/gh3/t2_skills/runs scripts/gh3/eval.sbatch` |
| 11-24 | 8975568 | TC | dev eval t2_solvers, 3 reps | done, err=0 | same, `--job-name=gh3_t2_solvers`, `HARNESSES="results/qwen3-14b/gh3/t2_skills/harnesses/t2_solvers.json"` |
| 11-24 | 8975629 | TC | after 8975566 (afterany; changed from afterok with scontrol): run mine.py -> t2_mined_v1.py, build t2_mined + t2_prim_mined, unit-test (test_libs.py mined), then dev eval of both, 3 reps | FAILED exit 3 at unit test: mining OK (4 skills), but test_libs.py keyed roles by entry name, so `bfs_shortest_path` (2 kept skills with that entry name) got the wrong args. Test bug fixed (map by position); no eval ran | `sbatch -M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short --dependency=afterany:8975566 results/qwen3-14b/gh3/t2_skills/tools/mined_pipeline.sbatch` |
| 11-24 | 8977564 | TC | round 2: rerun mined pipeline (library v1 already frozen -> mining skipped; harnesses rebuilt; fixed unit test; dev eval t2_mined + t2_prim_mined, 3 reps). Unit test passed on login node first | done, err=0 (mined 93.1/87.0/82.7; prim_mined 82.0/84.7/82.0) | `sbatch -M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short results/qwen3-14b/gh3/t2_skills/tools/mined_pipeline.sbatch` |
| 11-24 | 8977565 | TC | round 2: t2_prim_doc2 (same library, need-indexed doc) + t2_prim_small (7 helpers), dev 3 reps | done, err=0 (doc2 90.4/83.7/72.7; small 85.6/78.7/69.3) | `sbatch TC --job-name=gh3_t2_prim2 --export=ALL,HARNESSES="results/qwen3-14b/gh3/t2_skills/harnesses/t2_prim_doc2.json results/qwen3-14b/gh3/t2_skills/harnesses/t2_prim_small.json",SPLITS="val val_medium gh3_dev_large",REPS="1 2 3",OUT_ROOT=results/qwen3-14b/gh3/t2_skills/runs scripts/gh3/eval.sbatch` |
