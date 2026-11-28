#!/bin/bash
#SBATCH --job-name=q14b_e18_big_splits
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
# E18 big splits: baseline_a, baseline_b, baseline_b_v2 and the best medium-validation
# optimized harness (rrsi_baseline_a_valmed, chosen on val_medium only) on
# test_large30 (180 = 6 tasks x 30, |V| 500-1000) and test_stress30 (180, |V| 2000).
# Tasks = the 5 original + reachability; report 5-task numbers for comparability and
# reachability separately (filter on the `task` field of scores.jsonl).
# One job per rep (3 reps):
#   sbatch --export=ALL,REPS=1 scripts/qwen14b/run_e18_big_splits.sbatch
#   sbatch --export=ALL,REPS=2 scripts/qwen14b/run_e18_big_splits.sbatch
#   sbatch --export=ALL,REPS=3 scripts/qwen14b/run_e18_big_splits.sbatch
# Per rep: 4 harnesses x 360 = 1440 problems. Optional LABELS="baseline_a" subset.
# Output: results/qwen3-14b/harness_study/E18_big_splits/rep<R>/<label>/<split>/
# Resumable: resubmit the same command after a timeout/preemption; finished
# outputs are skipped and partial runs continue. Layout: results/qwen3-14b/harness_study/LAYOUT.md
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-qwen14b}"; cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
: "${LABELS:=baseline_a baseline_b baseline_b_v2 rrsi_baseline_a_valmed}"
for f in data/test_large30.jsonl data/test_stress30.jsonl; do
  [[ -s "$f" ]] || { echo "missing $f; run: ONLY=v2 bash scripts/qwen14b/build_data.sh" >&2; exit 2; }
done
OUT="$Q14/E18_big_splits"
# Frozen copy of the optimized harness, so later E3 re-evals cannot change it mid-experiment.
OPT_SRC="$Q14/E3_optimizers/eval_rrsi_baseline_a_valmed/harness.json"
OPT_H="$OUT/harnesses/rrsi_baseline_a_valmed.json"
mkdir -p "$OUT/harnesses"
if [[ ! -f "$OPT_H" ]]; then
  [[ -f "$OPT_SRC" ]] || { echo "missing $OPT_SRC" >&2; exit 2; }
  cp "$OPT_SRC" "$OPT_H"
fi
harness_for() {
  case "$1" in
    rrsi_baseline_a_valmed) echo "$OPT_H" ;;
    *) echo "$1" ;;
  esac
}
exp_init "e18_big_splits_rep${REPS// /}"
start_vllm "$VLLM_LOG" 32768
for R in $REPS; do
  for L in $LABELS; do
    for S in test_large30 test_stress30; do
      run_split "$OUT/rep$R/$L/$S" "$(harness_for "$L")" "$S" --no-trajectories
    done
  done
done
exp_finish
