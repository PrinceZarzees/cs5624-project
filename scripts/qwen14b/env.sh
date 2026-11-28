# Environment for Qwen3-14B + vLLM jobs. Source from the repo root (or anywhere):
#   source scripts/qwen14b/env.sh
# Works on Falcon (L40S), Tinkercliffs (A100/H200) and Owl (B200) nodes.

umask 0007

# Repo root = two levels above this file (works when sourced from any cwd).
_QWEN14B_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export REPO="${REPO:-$(cd "$_QWEN14B_DIR/../.." && pwd)}"

export STORE="${STORE:-/projects/psgroup/zarzees5075}"
export VENV="${VENV:-$STORE/venv-vllm}"
export MODEL_PATH="${MODEL_PATH:-/common/data/models/qwen--Qwen3-14B}"
export SERVED_NAME="${SERVED_NAME:-qwen3-14b}"
export PORT="${PORT:-8000}"

# Modules: CUDA 13.1 toolkit is needed for FlashInfer JIT kernels (nvcc).
module load cuda13.1/toolkit/13.1.1 >/dev/null 2>&1 || echo "warn: module load cuda13.1 failed" >&2
export CUDA_HOME="${CUDA_HOME:-/cm/shared/apps/cuda13.1/toolkit/13.1.1}"

# shellcheck disable=SC1091
source "$VENV/bin/activate"
export PATH="$VENV/bin:$CUDA_HOME/bin:$PATH"

export HF_HOME="${HF_HOME:-$STORE/hf-home}"
export PIP_CACHE_DIR="${PIP_CACHE_DIR:-$STORE/pip-cache}"
export VLLM_CACHE_ROOT="${VLLM_CACHE_ROOT:-$STORE/vllm-cache}"
export FLASHINFER_WORKSPACE_BASE="${FLASHINFER_WORKSPACE_BASE:-$STORE/flashinfer-cache}"
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
export VLLM_NO_USAGE_STATS=1
export DO_NOT_TRACK=1
export TOKENIZERS_PARALLELISM=false
export VLLM_USE_FLASHINFER_SAMPLER=0
export PYTHONUNBUFFERED=1

export PYTHONPATH="$REPO/src${PYTHONPATH:+:$PYTHONPATH}"
export GRAPH_HARNESS_API_KEY=EMPTY
