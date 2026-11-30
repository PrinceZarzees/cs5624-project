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
REPO="${REPO:-/home/zarzees5075/cs5624-zarzees}"; cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
: "${LABELS:=baseline_a baseline_b baseline_b_v2 rrsi_baseline_a_valmed}"
for f in data/test_large30.jsonl data/test_stress30.jsonl; do
  [[ -s "$f" ]] || { echo "missing $f; run: ONLY=v2 bash scripts/qwen14b/build_data.sh" >&2; exit 2; }
done
OUT="$Q14/E18_big_splits"
# Frozen copies of the optimized harnesses (any label ending in _valmed, e.g.
# skillopt_baseline_a_valmed, gepa_baseline_a_valmed), so later E3 re-evals cannot
# change them mid-experiment. Example for the other optimizers:
#   sbatch --export=ALL,REPS="1 2 3",LABELS=gepa_baseline_a_valmed <this file>
mkdir -p "$OUT/harnesses"
harness_for() {
  case "$1" in
    *_valmed)
      local src="$Q14/E3_optimizers/eval_$1/harness.json" dst="$OUT/harnesses/$1.json"
      if [[ ! -f "$dst" ]]; then
        [[ -f "$src" ]] || { echo "missing $src" >&2; exit 2; }
        cp "$src" "$dst"
      fi
      echo "$dst" ;;
    *) echo "$1" ;;
  esac
}
for L in $LABELS; do harness_for "$L" >/dev/null || exit 2; done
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
