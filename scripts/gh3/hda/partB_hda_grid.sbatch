#!/bin/bash
#SBATCH --job-name=gh3_t5_partB
#SBATCH --account=psgroup
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --gres=gpu:1
#SBATCH --time=04:00:00
#SBATCH --output=results/qwen3-14b/gh3/logs/%x_%j.out
# T5 Part B: run the teammate's hda_pipeline given-statement grid (unchanged code,
# 3 iterations, k=5, seed 0, temperature 0.2, as in experiments/hda) against our
# vLLM server with Qwen3-14B BF16 (non-thinking). Data was regenerated with the
# pipeline's own generators into results/qwen3-14b/gh3/t5_hda/partB/data_hda*.
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-qwen14b}"; cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
export PYTHONDONTWRITEBYTECODE=1
B="$REPO/results/qwen3-14b/gh3/t5_hda/partB"
export VLLM_LOG="results/qwen3-14b/gh3/logs/vllm_${SLURM_JOB_NAME:-partB}_${SLURM_JOB_ID:-local}.log"
start_vllm "$VLLM_LOG" "${MAX_MODEL_LEN:-32768}"
cd "$REPO/hda_pipeline"
python -m hda.grid --tasks shortest_path reachability connected_components cycle_detection diameter \
    common_neighbors triangle_count bipartite_check mst_weight max_flow \
  --conditions given --seeds 0 --k 5 --n-iter 3 --steps 8 --data "$B/data_hda" --out "$B/runs_phase1" \
  --model "$SERVED_NAME" --base-url "$BASE_URL" --reasoning-effort "" --temperature 0.2 --max-tokens 4096 --parallel 10 \
  > "$B/phase1.log" 2>&1 &
p1=$!
python -m hda.grid --tasks max_clique max_independent_set min_vertex_cover \
  --conditions given --seeds 0 --k 5 --n-iter 3 --steps 8 --data "$B/data_hda_phase2" --out "$B/runs_phase2" \
  --model "$SERVED_NAME" --base-url "$BASE_URL" --reasoning-effort "" --temperature 0.2 --max-tokens 4096 --parallel 3 \
  > "$B/phase2.log" 2>&1 &
p2=$!
wait $p1 $p2
cd "$REPO"; vllm_throughput "$VLLM_LOG"
tail -15 "$B/phase1.log" "$B/phase2.log"
