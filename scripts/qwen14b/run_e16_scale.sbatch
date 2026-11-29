#!/bin/bash
#SBATCH --job-name=q14b_e16_scale
#SBATCH --account=psgroup
# Submit one job per rep on the cluster that worked for the other jobs, e.g.
#   for R in 1 2 3; do
#     sbatch -M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short \
#       --export=ALL,REPS=$R scripts/qwen14b/run_e16_scale.sbatch
#   done
# Optional: HARNESSES="baseline_c_scale baseline_c_scale_no_verify" to run a subset
# (e.g. to split a rep over two jobs), SPLITS="test_stress30" likewise;
# RUN_EXTRA_ARGS="--limit-per-task 1" for a quick dry run (with Q14_FAKE_SERVER_CMD).
#SBATCH --partition=l40s_normal_q
#SBATCH --qos=fal_l40s_normal_short
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --gres=gpu:1
#SBATCH --time=06:00:00
#SBATCH --output=results/qwen3-14b/harness_study/logs/%x_%j.out
# E16 scale-aware harness: baseline_c_scale (tools, full NetworkX, summary view,
# answer_file + size_aware + never_empty + verify_helpers + context guard) and its
# four one-flag ablations, on test_small_fresh (150, data_final), test_medium (150),
# test_large30 (180, 500-1000 nodes) and test_stress30 (180, 2000 nodes).
# Same budget as the baselines: 8 tool steps, 30 s per code run, 16 KB output.
# Per rep: 5 harnesses x 660 = 3300 problems (~2 h on one A100; stress dominates).
# Model code runs with NO network access (GRAPH_HARNESS_SANDBOX_NETWORK=require).
# Trajectories are kept for rep(s) in TRAJ_REPS (default "1") only.
# Resumable: resubmit the same command after a timeout/preemption.
# Output: results/qwen3-14b/harness_study/$OUT_SUBDIR/rep<R>/<harness>/<split>/
# (OUT_SUBDIR defaults to E16_scale; E16b_verify_fix = rerun after the check-helper
# "VALID:" fix, so the original E16 results stay untouched).
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-zarzees}"; cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
: "${HARNESSES:=baseline_c_scale baseline_c_scale_no_answer_file baseline_c_scale_no_size_aware baseline_c_scale_no_never_empty baseline_c_scale_no_verify}"
: "${SPLITS:=test_small_fresh test_medium test_large30 test_stress30}"
: "${TRAJ_REPS:=1}"
: "${OUT_SUBDIR:=E16_scale}"
export GRAPH_HARNESS_SANDBOX_NETWORK=require
python - <<'PY' || { echo "network isolation unavailable on $(hostname); aborting" >&2; exit 2; }
from graphharness.sandbox import network_isolation_status
s = network_isolation_status(); print("sandbox network:", s)
raise SystemExit(0 if s["sandbox_network_isolated"] else 1)
PY
for f in data/test_large30.jsonl data/test_stress30.jsonl; do
  [[ -s "$f" ]] || { echo "missing $f (build the 30/task splits first)" >&2; exit 2; }
done
exp_init "${OUT_SUBDIR,,}_rep${REPS// /}"
start_vllm "$VLLM_LOG" 32768
HDIR=results/qwen3-14b/harness_study/harnesses/scale
for R in $REPS; do
  TRAJ=--no-trajectories
  [[ " $TRAJ_REPS " == *" $R "* ]] && TRAJ=""
  for C in $HARNESSES; do
    for S in $SPLITS; do
      # shellcheck disable=SC2086
      run_split "$Q14/$OUT_SUBDIR/rep$R/$C/$S" "$HDIR/$C.json" "$S" $TRAJ ${RUN_EXTRA_ARGS:-}
    done
  done
done
exp_finish
