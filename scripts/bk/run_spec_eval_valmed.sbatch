#!/bin/bash
# C7: evaluate the medium-validated max-clique specialist (the only valmed specialist that changed).
set -uo pipefail
cd "$REPO" || exit 1
H=results/qwen3-14b/harness_study/harnesses/specialists/spec_clique_valmed.json
export HARNESSES="$H" TRAJ=0 OUT_ROOT=results/qwen3-14b/harness_study/E21_router/dev SPLITS="val val_medium gh3_dev_large" REPS=1
bash scripts/gh3/eval.sbatch
export OUT_ROOT=results/qwen3-14b/harness_study/E21_router/test SPLITS="test_large30 test_stress30" REPS="1 2 3"
bash scripts/gh3/eval.sbatch
