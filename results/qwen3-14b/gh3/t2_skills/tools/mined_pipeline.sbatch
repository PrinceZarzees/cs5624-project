#!/bin/bash
#SBATCH --job-name=gh3_t2_mined
#SBATCH --account=psgroup
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --gres=gpu:1
#SBATCH --time=06:00:00
#SBATCH --output=results/qwen3-14b/gh3/logs/%x_%j.out
# T2: build the mined skill library from the finished mining run, unit-test it,
# then evaluate t2_mined and t2_prim_mined on the dev splits (3 reps).
# Submit with --dependency=afterok:<mining job>.  Stops (exit 3) if a test fails.
set -uo pipefail
REPO=/home/zarzees5075/cs5624-zarzees; cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
export GRAPH_HARNESS_SANDBOX_NETWORK=require
T2=results/qwen3-14b/gh3/t2_skills
if [[ ! -f $T2/skills/t2_mined_v1.py ]]; then   # never overwrite a frozen library
  python $T2/skills/mine.py --version v1 || exit 3
fi
MINED_VERSION=v1 python $T2/tools/make_harnesses.py t2_mined t2_prim_mined || exit 3
MINED_VERSION=v1 python $T2/skills/test_libs.py mined || { echo "mined library test FAILED"; exit 3; }
export HARNESSES="$T2/harnesses/t2_mined.json $T2/harnesses/t2_prim_mined.json"
export SPLITS="val val_medium gh3_dev_large" REPS="1 2 3" OUT_ROOT=$T2/runs
bash scripts/gh3/eval.sbatch
