#!/bin/bash
#SBATCH --job-name=q14b_e17_decomp
#SBATCH --account=psgroup
# Submit one job per rep, e.g.
#   for R in 1 2 3; do
#     sbatch -M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short \
#       --export=ALL,REPS=$R scripts/qwen14b/run_e17_decomp.sbatch
#   done
# Optional: HARNESSES="text_reduced", SPLITS="test_stress30" to run a subset;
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
# E17 decomposition / exact-reduction view, no tools:
#   text_guard   = baseline_a_text (adjacency list) + context guard: the full
#                  adjacency list when it fits, else the reduced view, else a clean
#                  "context_overflow" result (no API error);
#   text_reduced = baseline_a_text with graph_view "reduced" (answer-preserving
#                  reductions: s-t components, 2-core, k-core, twins), guard on.
# Splits: test_small (150), test_medium (150), test_large30 (180), test_stress30 (180).
# Per rep: 2 x 660 = 1320 problems (~1.5-2 h; long prompts on test_large30).
# Long prompts (up to ~31k tokens) do not fit many at once in the KV cache, so
# WORKERS_LONG (default 8) is used on the large/stress splits, WORKERS (32) otherwise.
# Resumable: resubmit the same command after a timeout/preemption.
# Output: results/qwen3-14b/harness_study/E17_decomp/rep<R>/<harness>/<split>/
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-qwen14b}"; cd "$REPO" || exit 1
: "${REQUEST_TIMEOUT:=900}"
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
: "${HARNESSES:=text_guard text_reduced}"
: "${SPLITS:=test_small test_medium test_large30 test_stress30}"
: "${WORKERS_LONG:=8}"
for f in data/test_large30.jsonl data/test_stress30.jsonl; do
  [[ -s "$f" ]] || { echo "missing $f (build the 30/task splits first)" >&2; exit 2; }
done
exp_init "e17_decomp_rep${REPS// /}"
start_vllm "$VLLM_LOG" 32768
HDIR=results/qwen3-14b/harness_study/harnesses/decomp
WORKERS_SHORT="$WORKERS"
for R in $REPS; do
  for C in $HARNESSES; do
    for S in $SPLITS; do
      case "$S" in
        test_large*|test_stress*) WORKERS="$WORKERS_LONG" ;;
        *) WORKERS="$WORKERS_SHORT" ;;
      esac
      # shellcheck disable=SC2086
      run_split "$Q14/E17_decomp/rep$R/$C/$S" "$HDIR/$C.json" "$S" --no-trajectories ${RUN_EXTRA_ARGS:-}
    done
  done
done
WORKERS="$WORKERS_SHORT"
exp_finish
