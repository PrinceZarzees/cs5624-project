#!/bin/bash
# Optimizer run with custom train/val splits (C7 specialists, C2 4B GEPA).
# Env: METHOD, START, OPT_OUT (dir), OPT_ARGS (extra optimizer args, e.g. "--train-split train_sparse --val-split val_sparse"),
#      ROUNDS/TRAIN_PER_TASK/VAL_PER_TASK, optional CRITIC_PATH (+CRITIC_NAME) to serve a separate critic on the same GPU.
set -uo pipefail
cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
: "${METHOD:?}" "${START:?}" "${OPT_OUT:?}"
exp_init "opt_$(basename "$OPT_OUT")"
if [[ -n "${CRITIC_PATH:-}" ]]; then
  IFS=, read -r -a GPUS <<< "${CUDA_VISIBLE_DEVICES:-0}"
  ALL_GPUS="${CUDA_VISIBLE_DEVICES:-0}"
  if (( ${#GPUS[@]} >= 2 )); then   # actor on the first GPU, critic on the second
    export CUDA_VISIBLE_DEVICES=${GPUS[0]}; CRIT_GPU=${GPUS[1]}; CRITIC_GPU_UTIL=${CRITIC_GPU_UTIL:-0.90}
  else
    export GPU_MEMORY_UTILIZATION=${GPU_MEMORY_UTILIZATION:-0.40}; CRIT_GPU=${GPUS[0]}
  fi
  start_vllm "$VLLM_LOG" "${MAX_MODEL_LEN:-32768}"
  ACTOR_PID=$VLLM_PID; ACTOR_ARGS=$MODEL_ARGS; APORT=$PORT
  CPORT=$((PORT + 7)); CLOG="${VLLM_LOG%.log}_critic.log"
  CUDA_VISIBLE_DEVICES=$CRIT_GPU vllm serve "$CRITIC_PATH" --served-model-name "${CRITIC_NAME:-critic}" --host 127.0.0.1 --port $CPORT \
    --dtype bfloat16 --max-model-len 16384 --gpu-memory-utilization ${CRITIC_GPU_UTIL:-0.45} --max-num-seqs 8 --seed 2 > "$CLOG" 2>&1 &
  CRIT_PID=$!
  for i in $(seq 1 120); do curl -sf http://127.0.0.1:$CPORT/health >/dev/null 2>&1 && break; sleep 5; done
  curl -sf http://127.0.0.1:$CPORT/health >/dev/null || { echo "critic failed"; tail -50 "$CLOG"; exit 1; }
  OPT_ARGS="${OPT_ARGS:-} --critic-model ${CRITIC_NAME:-critic} --critic-base-url http://127.0.0.1:$CPORT/v1"
  trap 'kill $CRIT_PID 2>/dev/null; stop_vllm' EXIT
else
  start_vllm "$VLLM_LOG" "${MAX_MODEL_LEN:-32768}"
fi
# shellcheck disable=SC2086
run_optimizer "$METHOD" "$START" "$OPT_OUT" ${OPT_ARGS:-}
exp_finish
