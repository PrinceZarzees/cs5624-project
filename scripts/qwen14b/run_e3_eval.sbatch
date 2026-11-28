#!/bin/bash
#SBATCH --job-name=q14b_e3_eval
#SBATCH --account=psgroup
# Placeholder partition/QOS (Falcon L40S, QOS max wall 1 day): the infra agent
# will confirm the final cluster. Override at submit time instead of editing, e.g.
#   sbatch -M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short <this file>
#SBATCH --partition=l40s_normal_q
#SBATCH --qos=fal_l40s_normal_short
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --gres=gpu:1
#SBATCH --time=06:00:00
#SBATCH --output=results/qwen3-14b/harness_study/logs/%x_%j.out
# E3 evaluation of one optimizer's best harness on test_small_fresh/medium/large/stress,
# REPS (default 1 2 3); 3 x 450 = 1350 problems. Same METHOD/START/VARIANT as run_e3_optimize.
# If no edit was accepted (best == start) it writes UNCHANGED.json and exits
# without starting vLLM (use E1/E2 baseline runs instead).
# Resumable: resubmit the same command after a timeout/preemption; finished
# outputs are skipped and partial runs continue. Layout: results/qwen3-14b/harness_study/LAYOUT.md
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-zarzees}"; cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
: "${METHOD:?set METHOD}"; : "${START:?set START}"; VARIANT="${VARIANT:-}"
SUF="${VARIANT:+_$VARIANT}"
exp_init "e3_eval_${METHOD}_${START}${SUF}"
RUN="${METHOD}_${START}${SUF}"
if [[ "$METHOD" == evoskill ]]; then OPT="$Q14/E4_evoskill/${START}${SUF}"; else OPT="$Q14/E3_optimizers/$RUN"; fi
EVAL="$Q14/E3_optimizers/eval_$RUN"
SUMMARY="$OPT/$(_opt_summary_name "$METHOD")"
[[ -f "$SUMMARY" && -f "$OPT/best_harness.json" ]] || { echo "optimizer output missing: $SUMMARY" >&2; exit 1; }
mkdir -p "$EVAL"
cp "$OPT/best_harness.json" "$EVAL/harness.json"
if harness_unchanged "$EVAL/harness.json" "$(resolve_start "$START")"; then
  printf '{"run": "%s", "start": "%s", "unchanged": true, "use": ["E1_heldout/%s", "E2_repeats/%s"]}\n' \
    "$RUN" "$START" "$START" "$START" > "$EVAL/UNCHANGED.json"
  echo "no accepted edit: wrote $EVAL/UNCHANGED.json"; exit 0
fi
rm -f "$EVAL/UNCHANGED.json"
start_vllm "$VLLM_LOG" 32768
for R in $REPS; do
  for S in test_small_fresh test_medium test_large test_stress; do
    run_split "$EVAL/rep$R/$S" "$EVAL/harness.json" "$S"
  done
done
exp_finish
