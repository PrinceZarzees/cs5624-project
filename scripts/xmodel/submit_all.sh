#!/bin/bash
# Submit the cross-model runs for one model (R1 scaling, R4 transfer, R2 optimize + eval).
#   bash scripts/xmodel/submit_all.sh mistral "r1 r4 r2"
# SUB_EXTRA = extra sbatch args for every job (e.g. --time=06:00:00 or --dependency=afterok:ID).
#   CLUSTER_ARGS="-M tinkercliffs -p h200_normal_q --qos=tc_h200_normal_short" bash scripts/xmodel/submit_all.sh gptoss "r1 r4"
# Appends job ids to $XROOT/JOBS.md. All jobs are resumable: resubmitting the same
# line continues where a job stopped.
set -uo pipefail
cd /home/zarzees5075/cs5624-zarzees || exit 1
XMODEL="${1:?mistral|gptoss|qwen36}"; WHAT="${2:-r1 r4 r2}"
: "${CLUSTER_ARGS:=-M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short}"
: "${SEEDS:=5624 5625}"
XROOT=$(XMODEL=$XMODEL bash -c 'source scripts/xmodel/model_env.sh >/dev/null; echo $XROOT')
mkdir -p "$XROOT"; LEDGER="$XROOT/JOBS.md"
[[ -f "$LEDGER" ]] || printf '# Job ledger (%s)\n\n| job | what | submit env |\n|---|---|---|\n' "$XMODEL" > "$LEDGER"
H14=results/qwen3-14b/harness_study/E3_optimizers

sub() {  # sub <what> <env> <script> [extra sbatch args]
  local what="$1" env="$2" script="$3"; shift 3
  local out id
  # shellcheck disable=SC2086
  out=$(sbatch --parsable $CLUSTER_ARGS ${SUB_EXTRA:-} "$@" --job-name="xm_${XMODEL}_${what}" \
        --export="ALL,XMODEL=$XMODEL,$env" "$script") || { echo "submit failed: $what" >&2; return 1; }
  id="${out%%;*}"
  echo "| $id | $what | \`$env\` (${CLUSTER_ARGS} ${SUB_EXTRA:-} $*) |" >> "$LEDGER"
  echo "$id"
}

if [[ " $WHAT " == *" r1 "* ]]; then
  for R in 1 2 3; do
    id=$(sub "r1_scaling_rep$R" "OUT_SUBDIR=scaling,REPS=$R" scripts/xmodel/run_eval.sbatch); echo "R1 rep$R: $id"
  done
fi
if [[ " $WHAT " == *" r4 "* ]]; then
  HS="skillopt_baseline_a_valmed_q14b=$H14/skillopt_baseline_a_valmed/best_harness.json rrsi_baseline_a_valmed_q14b=$H14/rrsi_baseline_a_valmed/best_harness.json"
  id=$(sub "r4_transfer" "OUT_SUBDIR=transfer,REPS=1 2 3,SPLITS=test_small_fresh test_stress30,HARNESSES=$HS" scripts/xmodel/run_eval.sbatch); echo "R4: $id"
fi
if [[ " $WHAT " == *" r2 "* ]]; then
  for V in small valmed; do
    for SEED in $SEEDS; do
      name="skillopt_baseline_a_${V}_s${SEED}"
      oid=$(sub "r2_opt_${V}_s$SEED" "METHOD=skillopt,START=baseline_a,VARIANT=$V,SEED=$SEED" scripts/xmodel/optimize.sbatch)
      eid=$(sub "r2_eval_${V}_s$SEED" "OUT_SUBDIR=optimized,REPS=1 2 3,SPLITS=test_small_fresh test_large30 test_stress30,SKIP_IF_SAME_AS=baseline_a,HARNESSES=$name=$XROOT/optimizers/$name/best_harness.json" \
            scripts/xmodel/run_eval.sbatch --dependency=afterok:$oid)
      echo "R2 $name: opt $oid -> eval $eid"
    done
  done
fi
