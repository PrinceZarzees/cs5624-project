#!/bin/bash
#SBATCH --job-name=q14b_e19_start_a
#SBATCH --account=psgroup
#SBATCH --partition=l40s_normal_q
#SBATCH --qos=fal_l40s_normal_short
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --gres=gpu:1
#SBATCH --time=01:30:00
#SBATCH --output=results/qwen3-14b/harness_study/logs/%x_%j.out
# E19 start row: harness A (baseline_a) on test_small_fresh, 3 reps (A on stress30 is in
# E18_big_splits/rep*/baseline_a). Used for optimizer runs that accepted no edit (UNCHANGED).
# Output: results/qwen3-14b/harness_study/E19_optimizer_seeds/start_baseline_a/rep<R>/test_small_fresh/
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-zarzees}"; cd "$REPO" || exit 1
export VLLM_STARTUP_TIMEOUT="${VLLM_STARTUP_TIMEOUT:-1800}"  # cold vLLM imports took ~9 min on 2026-12-08
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
exp_init "e19_start_a"
start_vllm "$VLLM_LOG" 32768
for R in $REPS; do
  run_split "$Q14/E19_optimizer_seeds/start_baseline_a/rep$R/test_small_fresh" baseline_a test_small_fresh
done
exp_finish
