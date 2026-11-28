#!/bin/bash
#SBATCH --job-name=q14b_e11_notools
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
# E11 no-tools on the FULL test_large (100) at 32k: baseline_a_text, baseline_b_v2_text.
# 2 x 100 = 200 problems (~7% of prompts exceed 32k and are recorded as errors).
# Resumable: resubmit the same command after a timeout/preemption; finished
# outputs are skipped and partial runs continue. Layout: results/qwen3-14b/harness_study/LAYOUT.md
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-qwen14b}"; cd "$REPO" || exit 1
: "${WORKERS:=8}"            # 20-40k-token prompts: few fit in KV cache at once
: "${REQUEST_TIMEOUT:=900}"
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
exp_init e11_notools
start_vllm "$VLLM_LOG" 32768
HDIR=results/qwen3-14b/harness_study/harnesses/tool_access
for C in baseline_a_text baseline_b_v2_text; do
  run_split "$Q14/E11_notools_longctx/$C/test_large" "$HDIR/$C.json" test_large --no-trajectories
done
exp_finish
