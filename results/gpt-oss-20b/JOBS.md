# Job ledger (gptoss)

| job | what | submit env |
|---|---|---|
| 1059687 | r1_scaling_rep1 | `OUT_SUBDIR=scaling,REPS=1` (-M falcon -p a30_normal_q --qos=fal_a30_normal_short --time=14:00:00 ) |
| 1059688 | r1_scaling_rep2 | `OUT_SUBDIR=scaling,REPS=2` (-M falcon -p a30_normal_q --qos=fal_a30_normal_short --time=14:00:00 ) |
| 1059689 | r1_scaling_rep3 | `OUT_SUBDIR=scaling,REPS=3` (-M falcon -p a30_normal_q --qos=fal_a30_normal_short --time=14:00:00 ) |
| 1059690 | r4_transfer | `OUT_SUBDIR=transfer,REPS=1 2 3,SPLITS=test_small_fresh test_stress30,HARNESSES=skillopt_baseline_a_valmed_q14b=results/qwen3-14b/harness_study/E3_optimizers/skillopt_baseline_a_valmed/best_harness.json rrsi_baseline_a_valmed_q14b=results/qwen3-14b/harness_study/E3_optimizers/rrsi_baseline_a_valmed/best_harness.json` (-M falcon -p a30_normal_q --qos=fal_a30_normal_short --time=14:00:00 ) |
| 1059691 | r2_opt_small_s5624 | `METHOD=skillopt,START=baseline_a,VARIANT=small,SEED=5624` (-M falcon -p a30_normal_q --qos=fal_a30_normal_short --time=14:00:00 ) |
| 1059692 | r2_eval_small_s5624 | `OUT_SUBDIR=optimized,REPS=1 2 3,SPLITS=test_small_fresh test_large30 test_stress30,SKIP_IF_SAME_AS=baseline_a,HARNESSES=skillopt_baseline_a_small_s5624=results/gpt-oss-20b/optimizers/skillopt_baseline_a_small_s5624/best_harness.json` (-M falcon -p a30_normal_q --qos=fal_a30_normal_short --time=14:00:00 --dependency=afterok:1059691) |
| 1059693 | r2_opt_small_s5625 | `METHOD=skillopt,START=baseline_a,VARIANT=small,SEED=5625` (-M falcon -p a30_normal_q --qos=fal_a30_normal_short --time=14:00:00 ) |
| 1059694 | r2_eval_small_s5625 | `OUT_SUBDIR=optimized,REPS=1 2 3,SPLITS=test_small_fresh test_large30 test_stress30,SKIP_IF_SAME_AS=baseline_a,HARNESSES=skillopt_baseline_a_small_s5625=results/gpt-oss-20b/optimizers/skillopt_baseline_a_small_s5625/best_harness.json` (-M falcon -p a30_normal_q --qos=fal_a30_normal_short --time=14:00:00 --dependency=afterok:1059693) |
| 1059695 | r2_opt_valmed_s5624 | `METHOD=skillopt,START=baseline_a,VARIANT=valmed,SEED=5624` (-M falcon -p a30_normal_q --qos=fal_a30_normal_short --time=14:00:00 ) |
| 1059696 | r2_eval_valmed_s5624 | `OUT_SUBDIR=optimized,REPS=1 2 3,SPLITS=test_small_fresh test_large30 test_stress30,SKIP_IF_SAME_AS=baseline_a,HARNESSES=skillopt_baseline_a_valmed_s5624=results/gpt-oss-20b/optimizers/skillopt_baseline_a_valmed_s5624/best_harness.json` (-M falcon -p a30_normal_q --qos=fal_a30_normal_short --time=14:00:00 --dependency=afterok:1059695) |
| 1059697 | r2_opt_valmed_s5625 | `METHOD=skillopt,START=baseline_a,VARIANT=valmed,SEED=5625` (-M falcon -p a30_normal_q --qos=fal_a30_normal_short --time=14:00:00 ) |
| 1059698 | r2_eval_valmed_s5625 | `OUT_SUBDIR=optimized,REPS=1 2 3,SPLITS=test_small_fresh test_large30 test_stress30,SKIP_IF_SAME_AS=baseline_a,HARNESSES=skillopt_baseline_a_valmed_s5625=results/gpt-oss-20b/optimizers/skillopt_baseline_a_valmed_s5625/best_harness.json` (-M falcon -p a30_normal_q --qos=fal_a30_normal_short --time=14:00:00 --dependency=afterok:1059697) |
