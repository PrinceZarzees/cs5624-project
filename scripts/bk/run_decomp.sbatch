#!/bin/bash
# C7/E21b: global vs per-component decomposition on disconnected120 (400-2000 nodes, 5-20 components).
set -uo pipefail
cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
: "${REPS:=1 2 3}"
export GRAPH_HARNESS_SANDBOX_NETWORK=require
D="${DECOMP_OUT:-results/qwen3-14b/harness_study/E21_router/decomp}"
exp_init "decomp"
start_vllm "$VLLM_LOG" 32768
for R in $REPS; do
  for H in ${DECOMP_HARNESSES:-results/qwen3-14b/harness_study/harnesses/scale/baseline_c_scale.json baseline_b_v2}; do
    s=$(basename "$H" .json)
    run_split "$D/global/$s/rep$R" "$H" disconnected120 --no-trajectories
    [[ -f "$D/decomposed/$s/rep$R/summary.json" ]] || \
      python scripts/bk/e21_decomp.py --harness "$H" --split disconnected120 --data-dir data_final \
        --out "$D/decomposed/$s/rep$R" --workers 32 $MODEL_ARGS
  done
done
exp_finish
