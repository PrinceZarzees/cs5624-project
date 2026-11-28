#!/bin/bash
#SBATCH --job-name=q14b_e3_optimize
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
# E3/E4 optimizer run, Qwen3-14B as actor AND critic (same server).
# Required: METHOD in skillopt|gepa|rrsi|meta|evoskill, START = built-in harness name
# (baseline_a|baseline_b) or a label resolved by resolve_start (baseline_a_text, baseline_a_py_nolib, ...)
# Optional: VARIANT = "" (main) | 4bcfg | valmed
#   sbatch --export=ALL,METHOD=skillopt,START=baseline_a scripts/qwen14b/run_e3_optimize.sbatch
# main  : 10 rounds, 6 train/task, full 150-problem val (exp_lib.sh defaults)
# 4bcfg : the 4B settings (6 rounds, 4 train/task, 10 val/task) -> <method>_<start>_4bcfg
# valmed: main settings but validation on data/val_medium.jsonl (100-300 nodes,
#         20/task, seed 56241, disjoint from all test splits) -> <method>_<start>_valmed
# Resumable via the SQLite response cache in the output dir (a rerun replays cached calls).
# Resumable: resubmit the same command after a timeout/preemption; finished
# outputs are skipped and partial runs continue. Layout: results/qwen3-14b/harness_study/LAYOUT.md
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-qwen14b}"; cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
: "${METHOD:?set METHOD}"; : "${START:?set START}"; VARIANT="${VARIANT:-}"
SUF="${VARIANT:+_$VARIANT}"
exp_init "e3_${METHOD}_${START}${SUF}"
if [[ "$METHOD" == evoskill ]]; then OPT="$Q14/E4_evoskill/${START}${SUF}"; else OPT="$Q14/E3_optimizers/${METHOD}_${START}${SUF}"; fi
EXTRA=()
case "$VARIANT" in
  "") ;;
  4bcfg) export ROUNDS=6 TRAIN_PER_TASK=4 VAL_PER_TASK=10 ;;
  valmed)
    [[ -s data/val_medium.jsonl ]] || { echo "missing data/val_medium.jsonl (bash scripts/qwen14b/build_data.sh)" >&2; exit 2; }
    export VAL_PER_TASK=20; EXTRA=(--val-split val_medium)
    [[ "$METHOD" == rrsi ]] && export VAL_PER_TASK=10 ;;
  *) echo "unknown VARIANT $VARIANT" >&2; exit 2 ;;
esac
start_vllm "$VLLM_LOG" 32768
run_optimizer "$METHOD" "$START" "$OPT" "${EXTRA[@]}"
exp_finish
