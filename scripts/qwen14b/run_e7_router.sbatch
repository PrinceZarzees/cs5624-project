#!/bin/bash
#SBATCH --job-name=q14b_e7_router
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
# P1 E7 router on the 120-problem disconnected set (data_final/disconnected120.jsonl,
# built here by scripts/final/build_disconnected120.py if missing, seed 56243): global v2 vs rule router, plus
# decomposition+repair on 3/task (12). router.py has no --workers (sequential).
# Resumable: resubmit the same command after a timeout/preemption; finished
# outputs are skipped and partial runs continue. Layout: experiments/qwen3_14b/LAYOUT.md
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-qwen14b}"; cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
exp_init e7_router
if [[ ! -s data_final/disconnected120.jsonl ]]; then   # exact per-component answers: >5 min CPU
  "$PY" scripts/final/build_disconnected120.py || { echo "building disconnected120 failed" >&2; exit 2; }
fi
LIB=experiments/review_router/harnesses
start_vllm "$VLLM_LOG" 32768
run_split "$Q14/E7_router/disc/global" "$LIB/baseline_b_v2.json" disconnected120 --no-trajectories
for spec in "rule:routed:" "decomp_rule12:decomposed:--repair-components --limit-per-task 3"; do
  name="${spec%%:*}"; rest="${spec#*:}"; mode="${rest%%:*}"; extra="${rest#*:}"
  out="$Q14/E7_router/disc/$name"
  if [[ -f "$out/summary.json" ]]; then echo "[skip] $out"; continue; fi
  _attempt "$out" start
  # shellcheck disable=SC2086
  "$PY" -m graphharness.router --library "$LIB" --split disconnected120 --data-dir data_final \
    --mode "$mode" $extra --max-steps "$MAX_STEPS" --out "$out" $MODEL_ARGS
  rc=$?; _attempt "$out" end "$rc"; [[ $rc -eq 0 ]] || EXP_FAILS=$((EXP_FAILS + 1))
done
exp_finish
