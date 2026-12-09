#!/bin/bash
#SBATCH --job-name=q32b_scale_fixed
#SBATCH --account=psgroup
#SBATCH --partition=l40s_normal_q
#SBATCH --qos=fal_l40s_normal_short
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=128G
#SBATCH --gres=gpu:2
#SBATCH --time=10:00:00
#SBATCH --output=results/qwen3-14b/harness_study/logs/%x_%j.out
# R5: Qwen3-32B (2x L40S, tensor parallel 2, thinking off, same settings as the 14B runs and as
# results/qwen3-32b/scaling/*) with the scale-aware harness S *with* check helpers, using the
# current sandbox.py (both check-helper fixes: "VALID:/INVALID:" strings and no check_clique crash).
# The harness config is unchanged (hash 1f764b279afdea6d); only the sandbox helpers changed, so
# the old results/qwen3-32b/scaling/baseline_c_scale rows are the buggy-helper version.
# Output: results/qwen3-32b/scaling/baseline_c_scale_fixed/<split>/rep<R>/
# Optional: SPLITS ("test_large30 test_stress30"), REPS ("1 2 3"), EVAL_ARGS.
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-zarzees}"; cd "$REPO" || exit 1
export VLLM_STARTUP_TIMEOUT="${VLLM_STARTUP_TIMEOUT:-1800}"  # cold vLLM imports took ~9 min on 2026-12-08
export MODEL_PATH=/common/data/models/qwen--Qwen3-32B
export SERVED_NAME=qwen3-32b
export VLLM_EXTRA_ARGS="--tensor-parallel-size 2 ${VLLM_EXTRA_ARGS:-}"
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
SPLITS="${SPLITS:-test_large30 test_stress30}"
OUT="${OUT32:-results/qwen3-32b/scaling/baseline_c_scale_fixed}"
exp_init "q32b_scale_fixed"
start_vllm "$VLLM_LOG" 32768
for R in $REPS; do
  for S in $SPLITS; do
    # shellcheck disable=SC2086
    run_split "$OUT/$S/rep$R" baseline_c_scale "$S" ${EVAL_ARGS:-}
  done
done
exp_finish
