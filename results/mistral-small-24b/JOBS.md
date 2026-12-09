# Job ledger (mistral)

| job | what | submit env |
|---|---|---|
| 9381192 | r1_scaling_rep1 | `OUT_SUBDIR=scaling,REPS=1` (-M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short --time=12:00:00 ) |
| 9381193 | r1_scaling_rep2 | `OUT_SUBDIR=scaling,REPS=2` (-M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short --time=12:00:00 ) |
| 9381194 | r1_scaling_rep3 | `OUT_SUBDIR=scaling,REPS=3` (-M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short --time=12:00:00 ) |
| 9381195 | r4_transfer | `OUT_SUBDIR=transfer,REPS=1 2 3,SPLITS=test_small_fresh test_stress30,HARNESSES=skillopt_baseline_a_valmed_q14b=results/qwen3-14b/harness_study/E3_optimizers/skillopt_baseline_a_valmed/best_harness.json rrsi_baseline_a_valmed_q14b=results/qwen3-14b/harness_study/E3_optimizers/rrsi_baseline_a_valmed/best_harness.json` (-M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short --time=12:00:00 ) |
| 9381908 | r2_opt_small_s5624 | `METHOD=skillopt,START=baseline_a,VARIANT=small,SEED=5624` (-M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short --time=10:00:00 ) |
| 9381909 | r2_eval_small_s5624 | `OUT_SUBDIR=optimized,REPS=1 2 3,SPLITS=test_small_fresh test_large30 test_stress30,SKIP_IF_SAME_AS=baseline_a,HARNESSES=skillopt_baseline_a_small_s5624=results/mistral-small-24b/optimizers/skillopt_baseline_a_small_s5624/best_harness.json` (-M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short --time=10:00:00 --dependency=afterok:9381908) |
| 9381910 | r2_opt_small_s5625 | `METHOD=skillopt,START=baseline_a,VARIANT=small,SEED=5625` (-M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short --time=10:00:00 ) |
| 9381911 | r2_eval_small_s5625 | `OUT_SUBDIR=optimized,REPS=1 2 3,SPLITS=test_small_fresh test_large30 test_stress30,SKIP_IF_SAME_AS=baseline_a,HARNESSES=skillopt_baseline_a_small_s5625=results/mistral-small-24b/optimizers/skillopt_baseline_a_small_s5625/best_harness.json` (-M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short --time=10:00:00 --dependency=afterok:9381910) |
| 9381912 | r2_opt_valmed_s5624 | `METHOD=skillopt,START=baseline_a,VARIANT=valmed,SEED=5624` (-M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short --time=10:00:00 ) |
| 9381913 | r2_eval_valmed_s5624 | `OUT_SUBDIR=optimized,REPS=1 2 3,SPLITS=test_small_fresh test_large30 test_stress30,SKIP_IF_SAME_AS=baseline_a,HARNESSES=skillopt_baseline_a_valmed_s5624=results/mistral-small-24b/optimizers/skillopt_baseline_a_valmed_s5624/best_harness.json` (-M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short --time=10:00:00 --dependency=afterok:9381912) |
| 9381914 | r2_opt_valmed_s5625 | `METHOD=skillopt,START=baseline_a,VARIANT=valmed,SEED=5625` (-M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short --time=10:00:00 ) |
| 9381915 | r2_eval_valmed_s5625 | `OUT_SUBDIR=optimized,REPS=1 2 3,SPLITS=test_small_fresh test_large30 test_stress30,SKIP_IF_SAME_AS=baseline_a,HARNESSES=skillopt_baseline_a_valmed_s5625=results/mistral-small-24b/optimizers/skillopt_baseline_a_valmed_s5625/best_harness.json` (-M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short --time=10:00:00 --dependency=afterok:9381914) |
