#!/bin/bash
# Final locked-test evaluation for the gh3 study (coordinator only).
#
#   bash scripts/gh3/final_eval.sh <harness.json> [<harness.json> ...]
#
# For each harness submits three jobs into results/qwen3-14b/gh3/final/runs:
#   seen   : test_small_fresh test_medium test_large30 test_stress30, REPS 1 2 3
#   unseen : gh3_unseen_small gh3_unseen_medium gh3_unseen_large gh3_unseen_np_medium, REPS 1 2 3
#   bench  : grapharena_easy grapharena_hard graphqa_test, 100/task, REP 1
# Clusters alternate between tinkercliffs (A100) and falcon (L40S).
# Set DRY=1 to print the commands only. Trajectories are kept for rep 1 only
# (TRAJ=0 for the other reps would need separate jobs, so we keep TRAJ=1).
set -euo pipefail
cd "${REPO:-/home/zarzees5075/cs5624-zarzees}"
OUT="${OUT_OVERRIDE:-results/qwen3-14b/gh3/final/runs}"
LOG="${LOG_OVERRIDE:-results/qwen3-14b/gh3/final/JOBS.md}"
mkdir -p "$OUT"
i=0
for H in "$@"; do
  [[ -f "$H" ]] || { echo "missing $H" >&2; exit 1; }
  stem="$(basename "$H" .json)"
  for grp in seen unseen bench; do
    case "$grp" in
      seen)   S="test_small_fresh test_medium test_large30 test_stress30"; R="${REPS_OVERRIDE:-1 2 3}"; L="" ;;
      unseen) S="gh3_unseen_small gh3_unseen_medium gh3_unseen_large gh3_unseen_np_medium"; R="${REPS_OVERRIDE:-1 2 3}"; L="" ;;
      bench)  S="grapharena_easy grapharena_hard graphqa_test"; R="1"; L=",LIMIT_PER_TASK=100" ;;
    esac
    if (( i % 2 == 0 )); then C="-M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short"
    else C="-M falcon -p l40s_normal_q --qos=fal_l40s_normal_short"; fi
    i=$((i + 1))
    cmd="sbatch $C --time=12:00:00 --job-name=${JOB_PREFIX:-gh3_final}_${grp}_${stem} --export=ALL,HARNESSES=$H,SPLITS=\"$S\",REPS=\"$R\",OUT_ROOT=$OUT$L scripts/gh3/eval.sbatch"
    if [[ "${DRY:-0}" == 1 ]]; then echo "$cmd"; continue; fi
    res="$(eval "$cmd")"
    echo "- \`$cmd\` -> $res" >> "$LOG"
    echo "$res  ($stem $grp)"
  done
done
