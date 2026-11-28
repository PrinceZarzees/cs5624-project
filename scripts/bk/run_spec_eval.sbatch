#!/bin/bash
# C7: evaluate the three class-specialist harnesses (after their optimizer runs).
# Copies each best_harness.json to a unique name, then: dev splits (1 rep, router training)
# and test_large30/test_stress30 (3 reps, router evaluation), using one vLLM server per call.
set -uo pipefail
cd "$REPO" || exit 1
S=results/qwen3-14b/harness_study/E21_router/specialists
L=results/qwen3-14b/harness_study/harnesses/specialists; mkdir -p $L
HS=""
for n in sparse dense clique sparse_valmed dense_valmed clique_valmed; do
  f=$S/skillopt_$n/best_harness.json
  [[ -f $f ]] && { cp $f $L/spec_$n.json; HS="$HS $L/spec_$n.json"; }
done
[[ -n "$HS" ]] || { echo "no specialist harness found"; exit 1; }
export HARNESSES="$HS" TRAJ=0 OUT_ROOT=results/qwen3-14b/harness_study/E21_router/dev SPLITS="val val_medium gh3_dev_large" REPS=1
bash scripts/gh3/eval.sbatch
export OUT_ROOT=results/qwen3-14b/harness_study/E21_router/test SPLITS="test_large30 test_stress30" REPS="1 2 3"
bash scripts/gh3/eval.sbatch
