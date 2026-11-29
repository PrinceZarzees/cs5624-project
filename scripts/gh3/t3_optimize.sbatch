#!/bin/bash
#SBATCH --job-name=gh3_t3_opt
#SBATCH --account=psgroup
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=96G
#SBATCH --gres=gpu:1
#SBATCH --time=16:00:00
#SBATCH --output=results/qwen3-14b/gh3/logs/%x_%j.out
# T3 optimizer job: runs several optimizer configs (scripts/gh3/t3_configs.sh) against
# one Qwen3-14B vLLM server, PAR at a time, then evaluates each final harness on the
# dev splits (EVAL_SPLITS x EVAL_REPS) and, with CURVE=1, every accepted checkpoint
# (CURVE_SPLITS x rep1) for the learning curve.
#
#   sbatch -M falcon -p l40s_normal_q --qos=fal_l40s_normal_short --job-name=gh3_t3_<what> \
#     --export=ALL,RUNS="so_big6_val_s1 so_train6_val_s1" scripts/gh3/t3_optimize.sbatch
#   Stronger critic (2 GPUs): add CRITIC_MODEL_PATH=/common/data/models/qwen--Qwen3-32B,
#     CRITIC_NAME=qwen3-32b and --gres=gpu:2; runs with _c32 then use it.
#     (A100-80GB: also CRITIC_MAX_LEN=24576 so the KV cache fits next to 64 GB of weights.)
#
# Env: RUNS (required), PAR (2), OPT_WORKERS (32/PAR), EVAL (1), EVAL_SPLITS
#   ("val val_medium gh3_dev_large"), EVAL_REPS ("1 2 3"), CURVE (1),
#   CURVE_SPLITS ("val val_medium gh3_dev_large").
# Outputs: results/qwen3-14b/gh3/t3_optimize/{opt/<run>, harnesses/<run>.json,
#   runs/<run>/<split>/rep<R>, harnesses/curve/<run>__rNN.json, runs_curve/...}
# Other actor model: MODEL_PATH=..., SERVED_NAME=..., T3_ROOT=results/<model>/gh3_t3_optimize
#   (the critic defaults to the actor model).
# Resumable: resubmit the same command (finished optimizers and run dirs are skipped).
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-zarzees}"; cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
source scripts/gh3/splits.sh
source scripts/gh3/t3_configs.sh
: "${RUNS:?set RUNS}"; : "${PAR:=2}"; : "${EVAL:=1}"; : "${CURVE:=1}"
: "${EVAL_SPLITS:=val val_medium gh3_dev_large}"; : "${EVAL_REPS:=1 2 3}"
: "${CURVE_SPLITS:=val val_medium gh3_dev_large}"
T3="${T3_ROOT:-$GH3/t3_optimize}"  # T3_ROOT: another output root, e.g. for another actor model
export GRAPH_HARNESS_SANDBOX_NETWORK=require
python - <<'PY' || { echo "network isolation unavailable on $(hostname); aborting" >&2; exit 2; }
from graphharness.sandbox import network_isolation_status
s = network_isolation_status(); print("sandbox network:", s)
raise SystemExit(0 if s["sandbox_network_isolated"] else 1)
PY
exp_init "gh3_${SLURM_JOB_NAME:-t3}"
export VLLM_LOG="$GH3/logs/vllm_${SLURM_JOB_NAME:-t3}_${SLURM_JOB_ID:-local}.log"
mkdir -p "$T3/opt" "$T3/harnesses/curve" "$T3/runs" "$T3/runs_curve"

# ---- optional second server: stronger critic on the second GPU ----
CRITIC_ARGS=()
CRITIC_PID=""
stop_all() { stop_vllm; [[ -n "$CRITIC_PID" ]] && { kill "$CRITIC_PID" 2>/dev/null; sleep 5; kill -9 "$CRITIC_PID" 2>/dev/null; }; return 0; }
trap stop_all EXIT
IFS=',' read -r -a GPUS <<< "${CUDA_VISIBLE_DEVICES:-0}"
if [[ -n "${CRITIC_MODEL_PATH:-}" ]]; then
  (( ${#GPUS[@]} >= 2 )) || { echo "CRITIC_MODEL_PATH needs 2 GPUs" >&2; exit 2; }
  CRITIC_NAME="${CRITIC_NAME:-critic}"
  CPORT=$(( PORT + 50 ))
  CLOG="$GH3/logs/vllm_critic_${SLURM_JOB_NAME:-t3}_${SLURM_JOB_ID:-local}.log"
  echo "[critic] $CRITIC_MODEL_PATH on gpu ${GPUS[1]} port $CPORT"
  CUDA_VISIBLE_DEVICES="${GPUS[1]}" vllm serve "$CRITIC_MODEL_PATH" --served-model-name "$CRITIC_NAME" \
    --host 127.0.0.1 --port "$CPORT" --dtype bfloat16 --max-model-len "${CRITIC_MAX_LEN:-32768}" \
    --gpu-memory-utilization "${CRITIC_GPU_UTIL:-0.92}" --max-num-seqs 8 --seed 1 \
    --default-chat-template-kwargs '{"enable_thinking": false}' > "$CLOG" 2>&1 &
  CRITIC_PID=$!
  CRITIC_ARGS=(--critic-model "$CRITIC_NAME" --critic-base-url "http://127.0.0.1:$CPORT/v1")
  export CUDA_VISIBLE_DEVICES="${GPUS[0]}"
fi
start_vllm "$VLLM_LOG" "${MAX_MODEL_LEN:-32768}"
if [[ -n "$CRITIC_PID" ]]; then
  t0=$SECONDS
  until curl -sf "http://127.0.0.1:$CPORT/health" >/dev/null 2>&1; do
    kill -0 "$CRITIC_PID" 2>/dev/null || { echo "[critic] server died" >&2; tail -50 "$CLOG" >&2; exit 1; }
    (( SECONDS - t0 > 1200 )) && { echo "[critic] startup timeout" >&2; exit 1; }
    sleep 10
  done
  echo "[critic] ready after $(( SECONDS - t0 ))s"
fi

# ---- optimizer runs, PAR at a time ----
run_one() {
  local name="$1"
  t3_config "$name" || return 1
  local extra=("${T3_ARGS[@]}")
  if [[ "$T3_CRITIC32" == 1 ]]; then
    (( ${#CRITIC_ARGS[@]} )) || { echo "[t3] $name needs CRITIC_MODEL_PATH" >&2; return 1; }
    extra+=("${CRITIC_ARGS[@]}")
  fi
  ROUNDS="$T3_ROUNDS" TRAIN_PER_TASK="$T3_TPT" VAL_PER_TASK="$T3_VPT" SEED="$T3_SEED" \
    WORKERS="${OPT_WORKERS:-$(( 32 / PAR ))}" \
    run_optimizer "$T3_METHOD" "$T3_START" "$T3/opt/$name" "${extra[@]}" \
    > "$T3/opt/$name.stdout" 2>&1
  local rc=$?
  echo "[t3] $name optimizer rc=$rc"; tail -4 "$T3/opt/$name.stdout"
  return $rc
}
pids=()
n_running() { local p n=0; for p in "${pids[@]}"; do kill -0 "$p" 2>/dev/null && n=$((n + 1)); done; echo "$n"; }
for name in $RUNS; do
  # (count only our optimizer pids; the vLLM server is a background job too)
  while (( $(n_running) >= PAR )); do sleep 20; done
  run_one "$name" &
  pids+=($!)
  sleep 5
done
for p in "${pids[@]}"; do wait "$p" || EXP_FAILS=$((EXP_FAILS + 1)); done

# ---- final-harness dev evaluation (same layout as scripts/gh3/eval.sbatch) ----
if [[ "$EVAL" == 1 ]]; then
  for R in $EVAL_REPS; do
    for name in $RUNS; do
      best="$T3/opt/$name/best_harness.json"
      [[ -f "$best" ]] || { echo "[t3] no $best" >&2; continue; }
      cp -n "$best" "$T3/harnesses/$name.json"
      ms="$(python -c "import sys; from graphharness.cli_common import harness_from_arg as h; print(h(sys.argv[1]).max_steps)" "$T3/harnesses/$name.json")"
      for S in $EVAL_SPLITS; do
        MAX_STEPS="$ms" run_split "$T3/runs/$name/$S/rep$R" "$T3/harnesses/$name.json" "$S" \
          --data-dir "$(gh3_data_dir "$S")"
      done
    done
  done
fi

# ---- learning curve: every accepted checkpoint except the final one, 1 rep ----
if [[ "$CURVE" == 1 ]]; then
  for name in $RUNS; do
    ck=( "$T3/opt/$name"/checkpoints/round_*.json )
    [[ -f "${ck[0]}" ]] || continue
    n=${#ck[@]}
    for (( i = 0; i < n - 1; i++ )); do
      r="$(basename "${ck[$i]}" .json)"; r="${r#round_}"
      h="$T3/harnesses/curve/${name}__r${r}.json"
      cp -n "${ck[$i]}" "$h"
      for S in $CURVE_SPLITS; do
        MAX_STEPS=8 run_split "$T3/runs_curve/${name}__r${r}/$S/rep1" "$h" "$S" \
          --data-dir "$(gh3_data_dir "$S")" --no-trajectories
      done
    done
  done
fi
exp_finish
