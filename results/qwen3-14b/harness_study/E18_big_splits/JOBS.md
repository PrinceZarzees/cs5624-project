# E18 extra jobs

2026-11-29: SkillOpt and GEPA medium-validation harnesses on test_large30/test_stress30,
3 reps each, so all three optimizers are compared on the same split as RRSI.
- 9111111 (tinkercliffs): LABELS=skillopt_baseline_a_valmed REPS="1 2 3"
- 9111112 (tinkercliffs): LABELS=gepa_baseline_a_valmed REPS="1 2 3"
Command: sbatch -M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short --time=12:00:00 \
  --export=ALL,REPS="1 2 3",LABELS=<label> scripts/qwen14b/run_e18_big_splits.sbatch
