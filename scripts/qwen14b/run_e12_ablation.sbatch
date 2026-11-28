#!/bin/bash
#SBATCH --job-name=q14b_e12_ablation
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
# E12 rule ablation (remove one rule at a time) on SPLITS (default "test_large test_stress").
# LABEL=baseline_b_v2 (14 rules -> 15 variants; 1500 problems on large, 750 on stress)
# LABEL=best_optimized: harness chosen on VALIDATION by select_best_harness.py from
#   the finished E3/E4 runs (submit with afterany on the optimizer jobs).
# Intended: one job per (LABEL, split): sbatch --export=ALL,LABEL=baseline_b_v2,SPLITS=test_large ...
# Resumable: resubmit the same command after a timeout/preemption; finished
# outputs are skipped and partial runs continue. Layout: results/qwen3-14b/harness_study/LAYOUT.md
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-qwen14b}"; cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
: "${LABEL:=baseline_b_v2}"; : "${SPLITS:=test_large test_stress}"
exp_init "e12_${LABEL}_${SPLITS// /_}"
D="$Q14/E12_ablation/$LABEL"
case "$LABEL" in
  baseline_b_v2) HARN=baseline_b_v2 ;;
  best_optimized)
    if [[ ! -f "$D/harness.json" ]]; then
      "$PY" scripts/qwen14b/select_best_harness.py --root "$Q14" --out "$D"
      rc=$?
      [[ $rc -eq 3 ]] && { echo "nothing to ablate"; exit 0; }
      [[ $rc -eq 0 ]] || exit $rc
    fi
    HARN="$D/harness.json" ;;
  *) echo "unknown LABEL $LABEL" >&2; exit 2 ;;
esac
start_vllm "$VLLM_LOG" 32768
for S in $SPLITS; do
  run_ablation "$D/$S" "$HARN" "$S"
done
exp_finish
