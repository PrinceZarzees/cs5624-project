#!/bin/bash
# C6/E20: labels from the oracle runs, then zero-shot + SkillLift-style evolved rubric (Qwen3-14B judge).
set -uo pipefail
cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
python scripts/bk/e20_analyze.py --labels-only || exit 1
start_vllm "results/qwen3-14b/harness_study/E20_proxy/vllm_rubric_${SLURM_JOB_ID:-local}.log" 32768
python scripts/bk/e20_rubric.py --model "$SERVED_NAME" --base-url "$BASE_URL" --folds 4 --rounds 5 --sample 16
rc=$?
stop_vllm
python scripts/bk/e20_analyze.py
exit $rc
