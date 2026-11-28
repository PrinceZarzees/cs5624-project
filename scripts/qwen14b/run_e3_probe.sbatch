#!/bin/bash
#SBATCH --job-name=q14b_e3_probe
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
#SBATCH --output=experiments/qwen3_14b/logs/%x_%j.out
# P1 E3 overfitting probe (as 4B run_e3c): SkillOpt and RRSI from baseline_b with a
# 10-problem acceptance batch drawn from TRAIN (--val-split train --val-per-task 2), 8 rounds;
# then start + every accepted checkpoint on val (150) and test_large (100).
# Resumable: resubmit the same command after a timeout/preemption; finished
# outputs are skipped and partial runs continue. Layout: experiments/qwen3_14b/LAYOUT.md
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-qwen14b}"; cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
exp_init e3_probe
start_vllm "$VLLM_LOG" 32768
for M in skillopt rrsi; do
  P="$Q14/E3_probe/${M}_probe"
  ROUNDS=8 TRAIN_PER_TASK=4 VAL_PER_TASK=2 run_optimizer "$M" baseline_b "$P" --val-split train
  [[ -f "$P/optimization_summary.json" ]] || continue
  for S in val test_large; do
    run_split "$P/start/$S" baseline_b "$S" --no-trajectories
    for CKPT in "$P"/checkpoints/*.json; do
      [[ -e "$CKPT" ]] || continue
      run_split "$P/$(basename "$CKPT" .json)/$S" "$CKPT" "$S" --no-trajectories
    done
  done
done
exp_finish
