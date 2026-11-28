#!/bin/bash
#SBATCH --job-name=q14b_e15_tool_ladder
#SBATCH --account=psgroup
# Submit on the cluster that worked for the other jobs, e.g.
#   sbatch -M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short --export=ALL,REPS=1 <this file>
#SBATCH --partition=l40s_normal_q
#SBATCH --qos=fal_l40s_normal_short
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --gres=gpu:1
#SBATCH --time=06:00:00
#SBATCH --output=results/qwen3-14b/harness_study/logs/%x_%j.out
# E15 tool-access ladder (levels 1 and 2; levels 0 and 3 are E2_tool_access):
#   {baseline_a, baseline_b_v2} x {py_nolib (stdlib Python only),
#                                  nx_graph_only (G object, NetworkX algorithms disabled)}
# on test_small (150), test_medium (150), test_large subset (5/task = 25) — the same
# problems as E2_tool_access — plus a test_stress subset (5/task = 25).
# One job per rep: --export=ALL,REPS=1.  Per rep: 4 x 350 = 1400 problems.
# Model code runs with NO network access (GRAPH_HARNESS_SANDBOX_NETWORK=require).
# Resumable: resubmit the same command after a timeout/preemption.
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-zarzees}"; cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
export GRAPH_HARNESS_SANDBOX_NETWORK=require
python - <<'PY' || { echo "network isolation unavailable on $(hostname); aborting" >&2; exit 2; }
from graphharness.sandbox import network_isolation_status
s = network_isolation_status(); print("sandbox network:", s)
raise SystemExit(0 if s["sandbox_network_isolated"] else 1)
PY
exp_init "e15_tool_ladder_rep${REPS// /}"
start_vllm "$VLLM_LOG" 32768
HDIR=results/qwen3-14b/harness_study/harnesses/tool_ladder
for R in $REPS; do
  for C in baseline_a_py_nolib baseline_b_v2_py_nolib baseline_a_nx_graph_only baseline_b_v2_nx_graph_only; do
    for S in test_small test_medium; do
      run_split "$Q14/E15_tool_ladder/rep$R/$C/$S" "$HDIR/$C.json" "$S" --no-trajectories
    done
    for S in test_large test_stress; do
      run_split "$Q14/E15_tool_ladder/rep$R/$C/$S" "$HDIR/$C.json" "$S" \
        --limit-per-task 5 --no-trajectories
    done
  done
done
exp_finish
