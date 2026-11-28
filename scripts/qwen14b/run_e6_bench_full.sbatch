#!/bin/bash
#SBATCH --job-name=q14b_e6_bench_full
#SBATCH --account=psgroup
# Placeholder partition/QOS (Falcon L40S, QOS max wall 1 day): override at submit
# time instead of editing, e.g.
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
# E6_bench_full: baseline_a/b/b_v2 (with tools, as in E2) on the FULL GraphArena /
# GraphQA test files (no sampling), 1 rep. One job per benchmark:
#   sbatch --export=ALL,BENCH=grapharena_easy scripts/qwen14b/run_e6_bench_full.sbatch  # 3 x 1000 = 3000
#   sbatch --export=ALL,BENCH=grapharena_hard scripts/qwen14b/run_e6_bench_full.sbatch  # 3 x  998 = 2994
#   sbatch --export=ALL,BENCH=graphqa_test    scripts/qwen14b/run_e6_bench_full.sbatch  # 3 x 1500 = 4500
# Optional HARNESSES="baseline_b" to split a benchmark by harness (one job each).
# Data: data/bench/<BENCH>.jsonl (bash scripts/qwen14b/build_data.sh, or
# ONLY=v2 bash scripts/qwen14b/build_data.sh); what is included: data/bench/README.md.
# Output: results/qwen3-14b/harness_study/E6_bench_full/<BENCH>/<harness>/
# Resumable: resubmit the same command after a timeout/preemption; finished
# outputs are skipped and partial runs continue. Layout: results/qwen3-14b/harness_study/LAYOUT.md
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-qwen14b}"; cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
: "${BENCH:?set BENCH=grapharena_easy|grapharena_hard|graphqa_test}"
: "${HARNESSES:=baseline_a baseline_b baseline_b_v2}"
case "$BENCH" in grapharena_easy|grapharena_hard|graphqa_test) ;; *) echo "unknown BENCH=$BENCH" >&2; exit 2 ;; esac
DD=data/bench
[[ -s "$DD/$BENCH.jsonl" ]] || { echo "missing $DD/$BENCH.jsonl; run: ONLY=v2 bash scripts/qwen14b/build_data.sh" >&2; exit 2; }
H_TAG="${HARNESSES// /_}"
exp_init "e6_bench_full_${BENCH}${HARNESSES:+_$H_TAG}"
start_vllm "$VLLM_LOG" 32768
for H in $HARNESSES; do
  run_split "$Q14/E6_bench_full/$BENCH/$H" "$H" "$BENCH" --data-dir "$DD" --no-trajectories
done
exp_finish
