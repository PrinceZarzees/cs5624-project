#!/bin/bash
#SBATCH --job-name=q14b_e6_real_bench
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
# P1 E6 real benchmarks: baseline_a/b/b_v2 on GraphArena easy/hard (100/task, 1000 each)
# and GraphQA test (50/source task, 600). Needs data/grapharena_eval100/ and
# data/graphqa_eval50/ (not in this checkout). 3 x 2600 = 7800 problems: split by
# BENCHES, e.g. --export=ALL,BENCHES=ga_easy
# Resumable: resubmit the same command after a timeout/preemption; finished
# outputs are skipped and partial runs continue. Layout: experiments/qwen3_14b/LAYOUT.md
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-qwen14b}"; cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
: "${BENCHES:=ga_easy ga_hard graphqa_test}"
exp_init "e6_${BENCHES// /_}"
for B in $BENCHES; do
  case "$B" in ga_*) DD=data/grapharena_eval100 ;; graphqa_test) DD=data/graphqa_eval50 ;; esac
  [[ -s "$DD/$B.jsonl" ]] || { echo "missing $DD/$B.jsonl" >&2; exit 2; }
done
start_vllm "$VLLM_LOG" 32768
for B in $BENCHES; do
  case "$B" in ga_*) DD=data/grapharena_eval100 ;; graphqa_test) DD=data/graphqa_eval50 ;; esac
  for H in baseline_a baseline_b baseline_b_v2; do
    run_split "$Q14/E6_real_bench/$B/$H" "$H" "$B" --data-dir "$DD" --no-trajectories
  done
done
exp_finish
