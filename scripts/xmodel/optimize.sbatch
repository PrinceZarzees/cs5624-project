#!/bin/bash
#SBATCH --job-name=xm_opt
#SBATCH --account=psgroup
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=96G
#SBATCH --gres=gpu:1
#SBATCH --time=10:00:00
#SBATCH --output=/home/zarzees5075/cs5624-zarzees/scripts/xmodel/logs/%x_%j.out
# R2: optimize ON the new model (it is actor AND critic, same server), same settings
# as the Qwen3-14B E3 runs (scripts/qwen14b/run_e3_optimize.sbatch):
#   10 rounds, 6 train problems/task, accept an edit only if validation improves.
#   VARIANT=small : validation = data/val.jsonl (4-50 nodes), 30/task (150 problems)
#   VARIANT=valmed: validation = data/val_medium.jsonl (100-300 nodes), 20/task (100)
#   sbatch -M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short \
#     --export=ALL,XMODEL=mistral,METHOD=skillopt,START=baseline_a,VARIANT=valmed,SEED=5624 \
#     scripts/xmodel/optimize.sbatch
# Output: $XROOT/optimizers/<method>_<start>_<variant>_s<seed>/ (best_harness.json, history.jsonl, ...)
# Resumable via the SQLite response cache in the output dir.
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-zarzees}"; cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
source scripts/xmodel/model_env.sh || exit 2
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
: "${METHOD:=skillopt}" "${START:=baseline_a}" "${VARIANT:?small|valmed}" "${SEED:=5624}"
export SEED GRAPH_HARNESS_SANDBOX_NETWORK=require
exp_init "${XMODEL}_opt_${METHOD}_${START}_${VARIANT}_s${SEED}"
OPT="$XROOT/optimizers/${METHOD}_${START}_${VARIANT}_s${SEED}"
EXTRA=()
case "$VARIANT" in
  small) ;;
  valmed) export VAL_PER_TASK=20; EXTRA=(--val-split val_medium)
          [[ "$METHOD" == rrsi ]] && export VAL_PER_TASK=10 ;;
  *) echo "unknown VARIANT $VARIANT" >&2; exit 2 ;;
esac
start_vllm "$VLLM_LOG" 32768
run_optimizer "$METHOD" "$START" "$OPT" "${EXTRA[@]}"
exp_finish
