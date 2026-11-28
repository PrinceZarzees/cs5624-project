# Helpers for running a local Qwen3-14B vLLM server inside a Slurm job.
# Usage (after `source scripts/qwen14b/env.sh`):
#   source scripts/qwen14b/common.sh
#   start_vllm "$OUT/logs/vllm.log" [max_model_len]   # exits the job on failure
#   python -m graphharness.runner ... $MODEL_ARGS
#   stop_vllm
#
# Thinking mode is disabled server-side via
#   --default-chat-template-kwargs '{"enable_thinking": false}'
# so every chat request gets the Qwen3 non-thinking template (empty <think></think>
# is pre-filled by the template and the model answers directly). No client flag
# is needed. Tunables (env): PORT, GPU_MEMORY_UTILIZATION (0.90), MAX_NUM_SEQS (32),
# MAX_MODEL_LEN (32768), VLLM_EXTRA_ARGS, MAX_TOKENS (768), REQUEST_TIMEOUT (300),
# VLLM_STARTUP_TIMEOUT (600 s).

: "${MAX_TOKENS:=768}"
: "${REQUEST_TIMEOUT:=300}"

_qwen14b_port_free() {
  ! (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null
}

_qwen14b_set_model_args() {
  export BASE_URL="http://127.0.0.1:${PORT}/v1"
  export MODEL_ARGS="--model ${SERVED_NAME} --base-url ${BASE_URL} --max-tokens ${MAX_TOKENS} --request-timeout ${REQUEST_TIMEOUT}"
}

# Several 1-GPU jobs may share a node; if PORT was left at the default, derive a
# per-job port so servers do not collide.
if [[ "${PORT}" == "8000" && -n "${SLURM_JOB_ID:-}" ]]; then
  export PORT=$(( 20000 + SLURM_JOB_ID % 20000 ))
fi
_qwen14b_set_model_args

start_vllm() {
  local log="${1:?usage: start_vllm <logfile> [max_model_len]}"
  local max_len="${2:-${MAX_MODEL_LEN:-32768}}"
  local timeout_s="${VLLM_STARTUP_TIMEOUT:-600}"
  mkdir -p "$(dirname "$log")"

  local tries=0
  while ! _qwen14b_port_free "$PORT" && (( tries < 50 )); do
    export PORT=$(( PORT + 1 )); tries=$(( tries + 1 ))
  done
  _qwen14b_set_model_args

  echo "[start_vllm] host=$(hostname) gpu=${CUDA_VISIBLE_DEVICES:-?} port=$PORT max_model_len=$max_len log=$log"
  command -v nvidia-smi >/dev/null && nvidia-smi --query-gpu=name,memory.total --format=csv,noheader

  # shellcheck disable=SC2086
  vllm serve "$MODEL_PATH" \
    --served-model-name "$SERVED_NAME" \
    --host 127.0.0.1 --port "$PORT" \
    --dtype bfloat16 \
    --max-model-len "$max_len" \
    --gpu-memory-utilization "${GPU_MEMORY_UTILIZATION:-0.90}" \
    --max-num-seqs "${MAX_NUM_SEQS:-32}" \
    --seed 1 \
    --default-chat-template-kwargs '{"enable_thinking": false}' \
    ${VLLM_EXTRA_ARGS:-} \
    > "$log" 2>&1 &
  export VLLM_PID=$!
  if [[ -z "$(trap -p EXIT)" ]]; then
    trap stop_vllm EXIT
  fi

  local t0=$SECONDS
  while (( SECONDS - t0 < timeout_s )); do
    if curl -sf "http://127.0.0.1:${PORT}/health" >/dev/null 2>&1; then
      echo "[start_vllm] ready after $(( SECONDS - t0 ))s; MODEL_ARGS=$MODEL_ARGS"
      return 0
    fi
    if ! kill -0 "$VLLM_PID" 2>/dev/null; then
      echo "[start_vllm] vLLM process died during startup" >&2
      break
    fi
    sleep 5
  done
  echo "[start_vllm] FAILED (waited $(( SECONDS - t0 ))s). Last log lines:" >&2
  tail -n 80 "$log" >&2
  stop_vllm
  exit 1
}

stop_vllm() {
  if [[ -n "${VLLM_PID:-}" ]] && kill -0 "$VLLM_PID" 2>/dev/null; then
    echo "[stop_vllm] stopping pid $VLLM_PID"
    kill "$VLLM_PID" 2>/dev/null
    local i
    for i in $(seq 1 30); do
      kill -0 "$VLLM_PID" 2>/dev/null || break
      sleep 1
    done
    kill -9 "$VLLM_PID" 2>/dev/null
    pkill -9 -P "$VLLM_PID" 2>/dev/null
    wait "$VLLM_PID" 2>/dev/null
  fi
  unset VLLM_PID
  return 0
}

# Print vLLM's periodic throughput lines summary: mean generation tokens/s over
# intervals where the engine was busy, and the peak.
vllm_throughput() {
  local log="${1:?usage: vllm_throughput <logfile>}"
  grep -o 'Avg generation throughput: [0-9.]*' "$log" | awk '{v=$4; if (v>0) {s+=v; n++; if (v>m) m=v}} END {if (n) printf "generation throughput: mean %.1f tok/s over %d busy intervals, peak %.1f tok/s\n", s/n, n, m; else print "no throughput lines found"}'
  grep -o 'Avg prompt throughput: [0-9.]*' "$log" | awk '{v=$4; if (v>0) {s+=v; n++}} END {if (n) printf "prompt throughput: mean %.1f tok/s over %d intervals\n", s/n, n}'
}
