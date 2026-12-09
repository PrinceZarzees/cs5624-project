#!/bin/bash
#SBATCH --job-name=q14b_e19_eval
#SBATCH --account=psgroup
#SBATCH --partition=l40s_normal_q
#SBATCH --qos=fal_l40s_normal_short
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --gres=gpu:1
#SBATCH --time=04:00:00
#SBATCH --output=results/qwen3-14b/harness_study/logs/%x_%j.out
# E19 test evaluation of one seed run's best harness (chain after run_e19_optimize.sbatch
# with --dependency=afterok:<jobid>). Same split setup as the existing seed-5624 numbers:
#   test_stress30   (180 = 6 tasks x 30, |V|=2000; report the 5 original tasks, as E18) --no-trajectories
#   test_small_fresh (150 = 5 tasks x 30, |V| 4-50; as E3 eval / E16)
# REPS default "1 2 3". If no edit was accepted (best == start) it writes UNCHANGED.json and
# exits without a GPU run: use the start harness numbers (E18_big_splits/rep*/baseline_a and
# E2_repeats/baseline_a or E16 for small_fresh).
# Required: METHOD VAL SEED (same as the optimize job). Optional: START, E19_ROOT, SPLITS,
# EVAL_ARGS (extra runner args, e.g. "--limit-per-task 1" for a smoke test).
# Output: $E19_ROOT/<run>/eval/{harness.json, rep<R>/<split>/}
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-zarzees}"; cd "$REPO" || exit 1
export VLLM_STARTUP_TIMEOUT="${VLLM_STARTUP_TIMEOUT:-1800}"  # cold vLLM imports took ~9 min on 2026-12-08
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
: "${METHOD:?set METHOD}"; : "${VAL:?set VAL}"; : "${SEED:?set SEED}"
START="${START:-baseline_a}"
E19_ROOT="${E19_ROOT:-$Q14/E19_optimizer_seeds}"
SPLITS="${SPLITS:-test_stress30 test_small_fresh}"
RUN="${METHOD}_${START}_${VAL}_s${SEED}"
OPT="$E19_ROOT/$RUN/opt"; EVAL="$E19_ROOT/$RUN/eval"
SUMMARY="$OPT/$(_opt_summary_name "$METHOD")"
[[ -f "$SUMMARY" && -f "$OPT/best_harness.json" ]] || { echo "optimizer output missing: $SUMMARY" >&2; exit 1; }
mkdir -p "$EVAL"
[[ -f "$EVAL/harness.json" ]] || cp "$OPT/best_harness.json" "$EVAL/harness.json"
if harness_unchanged "$EVAL/harness.json" "$(resolve_start "$START")"; then
  printf '{"run": "%s", "start": "%s", "unchanged": true}\n' "$RUN" "$START" > "$EVAL/UNCHANGED.json"
  echo "no accepted edit: wrote $EVAL/UNCHANGED.json"; exit 0
fi
rm -f "$EVAL/UNCHANGED.json"
exp_init "e19_eval_${RUN}"
start_vllm "$VLLM_LOG" 32768
for R in $REPS; do
  for S in $SPLITS; do
    args=(); [[ "$S" == test_stress30 ]] && args=(--no-trajectories)
    # shellcheck disable=SC2086
    run_split "$EVAL/rep$R/$S" "$EVAL/harness.json" "$S" "${args[@]}" ${EVAL_ARGS:-}
  done
done
exp_finish
