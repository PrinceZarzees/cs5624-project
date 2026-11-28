#!/bin/bash
# Submit the Qwen3-14B experiment jobs (see experiments/qwen3_14b/PLAN.md).
#   bash scripts/qwen14b/submit_all.sh            # P0 jobs
#   P1=1 bash scripts/qwen14b/submit_all.sh       # P0 + P1 jobs
#   ONLY_P1=1 bash scripts/qwen14b/submit_all.sh  # P1 jobs only
#   DRY_RUN=1 bash scripts/qwen14b/submit_all.sh  # print the sbatch commands only
# Cluster/partition: SBATCH_ARGS is put in front of every sbatch, e.g.
#   SBATCH_ARGS="-M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short" bash ...
# (the #SBATCH lines in the job files are L40S placeholders).
#
# Dependencies (only where needed):
#   run_e3_optimize (METHOD,START) --afterok--> run_e3_eval (same METHOD,START)
#   all main run_e3_optimize jobs --afterany--> run_e12_ablation LABEL=best_optimized
# Everything else is independent. All jobs are resumable: to retry a failed or
# timed-out job, resubmit the same sbatch line (finished outputs are skipped).
set -euo pipefail
umask 0007
REPO="${REPO:-/home/zarzees5075/cs5624-qwen14b}"
cd "$REPO"
J=scripts/qwen14b
mkdir -p experiments/qwen3_14b/logs
: "${SBATCH_ARGS:=}"
LEDGER=experiments/qwen3_14b/logs/submitted_$(date +%Y%m%d_%H%M%S).tsv

for f in data/train.jsonl data/val.jsonl data/test_small.jsonl data/test_medium.jsonl \
         data/test_large.jsonl data/test_stress.jsonl data_final/test_small_fresh.jsonl data/val_medium.jsonl; do
  [[ -s "$f" ]] || { echo "missing $f: run bash $J/build_data.sh first" >&2; exit 1; }
done

# sub <label> <export vars or ""> <dependency or ""> <job file>  -> prints job id
sub() {
  local label="$1" exports="$2" dep="$3" file="$4" args=()
  [[ -n "$exports" ]] && args+=("--export=ALL,$exports")
  [[ -n "$dep" ]] && args+=("--dependency=$dep" "--kill-on-invalid-dep=yes")
  # shellcheck disable=SC2086
  if [[ "${DRY_RUN:-0}" == 1 ]]; then
    echo "sbatch $SBATCH_ARGS --parsable ${args[*]} $file" >&2
    echo "DRY_$label"
    return
  fi
  local out id
  # shellcheck disable=SC2086
  out=$(sbatch $SBATCH_ARGS --parsable "${args[@]}" "$file")
  id="${out%%;*}"
  printf '%s\t%s\t%s\t%s\t%s\n' "$id" "$label" "$exports" "$dep" "$file" >> "$LEDGER"
  echo "submitted $label -> $id ${dep:+(dep $dep)}" >&2
  echo "$id"
}

P0=1; [[ "${ONLY_P1:-0}" == 1 ]] && P0=0
DO_P1=0; [[ "${P1:-0}" == 1 || "${ONLY_P1:-0}" == 1 ]] && DO_P1=1

if [[ $P0 == 1 ]]; then
  # --- independent evaluation jobs ---
  sub e1_heldout "" "" $J/run_e1_heldout.sbatch >/dev/null
  for R in 1 2 3; do
    sub "e2_scaling_rep$R" "REPS=$R" "" $J/run_e2_scaling.sbatch >/dev/null
    sub "e2_tool_access_rep$R" "REPS=$R" "" $J/run_e2_tool_access.sbatch >/dev/null
  done
  sub e11_notools "" "" $J/run_e11_notools.sbatch >/dev/null
  for S in test_large test_stress; do
    sub "e12_v2_$S" "LABEL=baseline_b_v2,SPLITS=$S" "" $J/run_e12_ablation.sbatch >/dev/null
  done

  # --- optimizers (main profile) -> their evaluation; all -> best_optimized ablation ---
  OPT_IDS=()
  for spec in skillopt:baseline_a gepa:baseline_a rrsi:baseline_a meta:baseline_a evoskill:baseline_a \
              skillopt:baseline_b gepa:baseline_b rrsi:baseline_b; do
    M="${spec%%:*}"; S="${spec#*:}"
    id=$(sub "opt_${M}_$S" "METHOD=$M,START=$S" "" $J/run_e3_optimize.sbatch)
    OPT_IDS+=("$id")
    sub "eval_${M}_$S" "METHOD=$M,START=$S" "afterok:$id" $J/run_e3_eval.sbatch >/dev/null
  done
  DEP="afterany:$(IFS=:; echo "${OPT_IDS[*]}")"
  for S in test_large test_stress; do
    sub "e12_best_$S" "LABEL=best_optimized,SPLITS=$S" "$DEP" $J/run_e12_ablation.sbatch >/dev/null
  done
fi

if [[ $DO_P1 == 1 ]]; then
  # 4B-identical optimizer settings (strict 4B-vs-14B comparison) and medium-graph validation
  for spec in skillopt:baseline_b:4bcfg gepa:baseline_b:4bcfg rrsi:baseline_b:4bcfg \
              skillopt:baseline_b:valmed gepa:baseline_b:valmed; do
    IFS=: read -r M S V <<< "$spec"
    id=$(sub "opt_${M}_${S}_$V" "METHOD=$M,START=$S,VARIANT=$V" "" $J/run_e3_optimize.sbatch)
    sub "eval_${M}_${S}_$V" "METHOD=$M,START=$S,VARIANT=$V" "afterok:$id" $J/run_e3_eval.sbatch >/dev/null
  done
  sub e3_probe "" "" $J/run_e3_probe.sbatch >/dev/null
  sub e7_router "" "" $J/run_e7_router.sbatch >/dev/null
  if [[ -s data/grapharena_eval100/ga_easy.jsonl && -s data/graphqa_eval50/graphqa_test.jsonl ]]; then
    for B in ga_easy ga_hard graphqa_test; do
      sub "e6_$B" "BENCHES=$B" "" $J/run_e6_real_bench.sbatch >/dev/null
    done
  else
    echo "skip E6: data/grapharena_eval100 and/or data/graphqa_eval50 missing (see PLAN.md)" >&2
  fi
fi
[[ "${DRY_RUN:-0}" == 1 ]] || echo "ledger: $LEDGER" >&2
