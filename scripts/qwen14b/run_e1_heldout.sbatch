#!/bin/bash
#SBATCH --job-name=q14b_e1_heldout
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
# E1 held-out: baseline_a/b/b_v2 on test_small_fresh (150), REPS (default 1 2 3).
# 3 x 3 x 150 = 1350 problems.
# Resumable: resubmit the same command after a timeout/preemption; finished
# outputs are skipped and partial runs continue. Layout: results/qwen3-14b/harness_study/LAYOUT.md
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-zarzees}"; cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
exp_init e1_heldout
start_vllm "$VLLM_LOG" 32768
for R in $REPS; do
  for H in baseline_a baseline_b baseline_b_v2; do
    run_split "$Q14/E1_heldout/$H/rep$R" "$H" test_small_fresh --no-trajectories
  done
done
exp_finish
