#!/bin/bash
#SBATCH --job-name=q14b_e19_opt
#SBATCH --account=psgroup
#SBATCH --partition=l40s_normal_q
#SBATCH --qos=fal_l40s_normal_short
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --gres=gpu:1
#SBATCH --time=05:00:00
#SBATCH --output=results/qwen3-14b/harness_study/logs/%x_%j.out
# E19: extra optimizer seeds for the 14B start-harness-A runs (copy of run_e3_optimize.sbatch
# with a seed-specific output folder). Settings are identical to E3 "main" / "valmed":
#   small : 10 rounds, 6 train/task, val = data/val.jsonl, 30/task (RRSI 15/task per view)
#   valmed: 10 rounds, 6 train/task, val = data/val_medium.jsonl, 20/task (RRSI 10/task)
# What the seed changes (the original E3 runs used SEED=5624):
#   - the train problems sampled each round (random.Random(seed*1000 + round)),
#   - the val subset/order (seed+1; RRSI views seed+7); with the full val split this only reorders,
#   - plus a fresh response cache, so the critic (temperature 0.7 SkillOpt/RRSI, 0.8 GEPA)
#     draws new samples.
# Required: METHOD=skillopt|gepa|rrsi VAL=small|valmed SEED=<int>
# Optional: START (baseline_a), E19_ROOT (results/qwen3-14b/harness_study/E19_optimizer_seeds)
#   sbatch --export=ALL,METHOD=gepa,VAL=valmed,SEED=5625 scripts/qwen14b/run_e19_optimize.sbatch
# Output: $E19_ROOT/<method>_<start>_<val>_s<seed>/opt/  (best_harness.json, history.jsonl, ...)
# Resumable (SQLite cache replay): resubmit the same command.
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-zarzees}"; cd "$REPO" || exit 1
export VLLM_STARTUP_TIMEOUT="${VLLM_STARTUP_TIMEOUT:-1800}"  # cold vLLM imports took ~9 min on 2026-12-08
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
: "${METHOD:?set METHOD}"; : "${VAL:?set VAL=small|valmed}"; : "${SEED:?set SEED}"
START="${START:-baseline_a}"
E19_ROOT="${E19_ROOT:-$Q14/E19_optimizer_seeds}"
RUN="${METHOD}_${START}_${VAL}_s${SEED}"
OPT="$E19_ROOT/$RUN/opt"
EXTRA=()
case "$VAL" in
  small) ;;
  valmed)
    [[ -s data/val_medium.jsonl ]] || { echo "missing data/val_medium.jsonl" >&2; exit 2; }
    export VAL_PER_TASK="${VAL_PER_TASK:-20}"; EXTRA=(--val-split val_medium)
    [[ "$METHOD" == rrsi ]] && export VAL_PER_TASK="${VAL_PER_TASK_RRSI:-10}" ;;
  *) echo "unknown VAL $VAL" >&2; exit 2 ;;
esac
export SEED
exp_init "e19_${RUN}"
start_vllm "$VLLM_LOG" 32768
run_optimizer "$METHOD" "$START" "$OPT" "${EXTRA[@]}"
exp_finish
