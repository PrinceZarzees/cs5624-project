#!/bin/bash
#SBATCH --job-name=q14b_e2_tool_access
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
# E2 tool access at 32k context: {baseline_a,baseline_b_v2} x {tools,text}
# on test_small (150), test_medium (150), test_large subset (5/task = 25).
# One job per rep: sbatch --export=ALL,REPS=1 ...  Per rep: 4 x 325 = 1300 problems.
# Resumable: resubmit the same command after a timeout/preemption; finished
# outputs are skipped and partial runs continue. Layout: results/qwen3-14b/harness_study/LAYOUT.md
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-qwen14b}"; cd "$REPO" || exit 1
: "${REQUEST_TIMEOUT:=600}"   # long no-tools prompts queue behind each other
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
exp_init "e2_tool_access_rep${REPS// /}"
start_vllm "$VLLM_LOG" 32768
HDIR=results/qwen3-14b/harness_study/harnesses/tool_access
for R in $REPS; do
  for C in baseline_a_tools baseline_b_v2_tools baseline_a_text baseline_b_v2_text; do
    for S in test_small test_medium; do
      run_split "$Q14/E2_tool_access/rep$R/$C/$S" "$HDIR/$C.json" "$S" --no-trajectories
    done
    run_split "$Q14/E2_tool_access/rep$R/$C/test_large" "$HDIR/$C.json" test_large \
      --limit-per-task 5 --no-trajectories
  done
done
exp_finish
