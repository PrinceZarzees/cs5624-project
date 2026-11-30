#!/bin/bash
#SBATCH --job-name=q4b_diag_think
#SBATCH --account=psgroup
#SBATCH --partition=l40s_normal_q
#SBATCH --qos=fal_l40s_normal_short
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --gres=gpu:1
#SBATCH --time=01:00:00
#SBATCH --output=results/qwen3-4b/gepa_rerun/logs/%x_%j.out
# Diagnostic: the 4B GEPA rerun's start harness (baseline_b) scored 48% on val (50 problems),
# master's run scored 100%. Test whether Qwen3 thinking mode (on by default in the chat
# template) is the cause: same 50 val problems, thinking default vs thinking off.
set -uo pipefail
REPO=/home/zarzees5075/cs5624-zarzees; cd "$REPO" || exit 1
STORE=/projects/psgroup/zarzees5075; VENV=$STORE/venv-vllm
OUT=results/qwen3-4b/gepa_rerun/diag_thinking; mkdir -p "$OUT"
module load cuda13.1/toolkit/13.1.1 >/dev/null 2>&1 || true
export CUDA_HOME=${CUDA_HOME:-/cm/shared/apps/cuda13.1/toolkit/13.1.1}
export PATH="$VENV/bin:$CUDA_HOME/bin:$PATH" PYTHONPATH="$REPO/src" PYTHONUNBUFFERED=1
export HF_HOME=$STORE/hf-home VLLM_CACHE_ROOT=$STORE/vllm-cache HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1 VLLM_NO_USAGE_STATS=1 TOKENIZERS_PARALLELISM=false
export GRAPH_HARNESS_API_KEY=EMPTY GRAPH_HARNESS_SANDBOX_DIR=$OUT/sandbox
ACTOR=/common/data/models/qwen--Qwen3-4B
wait_up() { for _ in $(seq 120); do curl -sf "http://127.0.0.1:8000/v1/models" >/dev/null && return 0; sleep 5; done; return 1; }
M="--model qwen3-4b --base-url http://127.0.0.1:8000/v1 --max-tokens 768 --request-timeout 180"
for MODE in default nothink; do
  EXTRA=(); [[ $MODE == nothink ]] && EXTRA=(--default-chat-template-kwargs '{"enable_thinking": false}')
  vllm serve "$ACTOR" --served-model-name qwen3-4b --host 127.0.0.1 --port 8000 --dtype bfloat16 \
    --max-model-len 8192 --gpu-memory-utilization 0.85 --max-num-seqs 8 --seed 1 "${EXTRA[@]}" \
    > "$OUT/server_${MODE}.log" 2>&1 &
  P=$!
  wait_up || { tail -40 "$OUT/server_${MODE}.log"; kill $P; exit 1; }
  python -m graphharness.runner --harness baseline_b --split val --limit-per-task 10 --workers 8 \
    --out "$OUT/$MODE" $M
  kill $P; wait $P 2>/dev/null; sleep 5
done
for MODE in default nothink; do echo "== $MODE"; cat "$OUT/$MODE/summary.txt" 2>/dev/null | head -12; done
