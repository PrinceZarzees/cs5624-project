#!/bin/bash
#SBATCH --job-name=q4b_gepa_rerun
#SBATCH --account=psgroup
#SBATCH --partition=l40s_normal_q
#SBATCH --qos=fal_l40s_normal_short
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --gres=gpu:1
#SBATCH --time=04:00:00
#SBATCH --output=results/qwen3-4b/gepa_rerun/logs/%x_%j.out
# Rerun of Samin's Qwen3-4B GEPA run (master: experiments/final/E3_optimizers/gepa_baseline_b)
# with the fixed GEPA critic (the old critic never changed the system prompt, so every
# round was "no valid candidate"). Same setup as scripts/final/run_e3.sbatch on master:
# actor Qwen3-4B + critic Qwen2.5-7B-Instruct on one GPU, max-model-len 8192,
# --max-tokens 768, 10 rounds, 2 candidates/round, train 4/task, val 10/task, seed 5624.
# If GEPA accepts an edit, the new harness is also evaluated (3 reps) on
# test_small_fresh/test_medium/test_large/test_stress like the other 4B optimizer rows.
#   sbatch scripts/qwen4b/rerun_gepa_4b.sbatch            (STARTS="baseline_b" by default)
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-zarzees}"; cd "$REPO" || exit 1
: "${STARTS:=baseline_b}"
STORE=/projects/psgroup/zarzees5075; VENV=$STORE/venv-vllm
OUT=results/qwen3-4b/gepa_rerun; mkdir -p "$OUT/logs"
module load cuda13.1/toolkit/13.1.1 >/dev/null 2>&1 || true
export CUDA_HOME=${CUDA_HOME:-/cm/shared/apps/cuda13.1/toolkit/13.1.1}
export PATH="$VENV/bin:$CUDA_HOME/bin:$PATH" PYTHONPATH="$REPO/src" PYTHONUNBUFFERED=1
export HF_HOME=$STORE/hf-home VLLM_CACHE_ROOT=$STORE/vllm-cache HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1 VLLM_NO_USAGE_STATS=1 TOKENIZERS_PARALLELISM=false
export GRAPH_HARNESS_API_KEY=EMPTY GRAPH_HARNESS_SANDBOX_DIR=$OUT/sandbox
ACTOR=/common/data/models/qwen--Qwen3-4B; CRITIC=/common/data/models/qwen--Qwen2.5-7B-Instruct
# Start the two servers one after the other with fixed KV-cache sizes: started together,
# each one's memory profiling counts the other's weights (job 975029 failed this way).
vllm serve "$CRITIC" --served-model-name qwen2.5-7b --host 127.0.0.1 --port 8001 --dtype bfloat16 \
  --max-model-len 8192 --kv-cache-memory 8000000000 --gpu-memory-utilization 0.55 --max-num-seqs 8 --seed 2 \
  > "$OUT/logs/critic_${SLURM_JOB_ID:-x}.log" 2>&1 &
C=$!
trap 'kill $C ${A:-} 2>/dev/null; wait $C ${A:-} 2>/dev/null' EXIT
wait_up() { for _ in $(seq 120); do curl -sf "http://127.0.0.1:$1/v1/models" >/dev/null && return 0; sleep 5; done; return 1; }
wait_up 8001 || { tail -60 "$OUT/logs/critic_${SLURM_JOB_ID:-x}.log"; exit 1; }
vllm serve "$ACTOR" --served-model-name qwen3-4b --host 127.0.0.1 --port 8000 --dtype bfloat16 \
  --max-model-len 8192 --kv-cache-memory 6000000000 --gpu-memory-utilization 0.40 --max-num-seqs 8 --seed 1 \
  > "$OUT/logs/actor_${SLURM_JOB_ID:-x}.log" 2>&1 &
A=$!
wait_up 8000 || { tail -60 "$OUT/logs/actor_${SLURM_JOB_ID:-x}.log"; exit 1; }
M="--model qwen3-4b --base-url http://127.0.0.1:8000/v1 --max-tokens 768 --request-timeout 180"
MC="--critic-model qwen2.5-7b --critic-base-url http://127.0.0.1:8001/v1"
for S in $STARTS; do
  python -m graphharness.gepa --start "$S" --rounds 10 --candidates-per-round 2 \
    --train-per-task 4 --val-per-task 10 --workers 8 --out "$OUT/gepa_${S}" $M $MC
  changed=$(python - "$OUT/gepa_${S}/gepa_summary.json" <<'PY'
import json, sys
s = json.load(open(sys.argv[1]))
print(int(s["best_harness"] != s["start_harness"]))
PY
)
  echo "[gepa_${S}] harness changed: $changed"
  if [[ "$changed" == 1 ]]; then
    python -c "import json,sys; json.dump(json.load(open(sys.argv[1]))['best_harness'], open(sys.argv[2],'w'), indent=2)" \
      "$OUT/gepa_${S}/gepa_summary.json" "$OUT/gepa_${S}/best_harness_eval.json"
    for R in 1 2 3; do
      for SP in test_small_fresh test_medium test_large test_stress; do
        DD=data; [[ $SP == test_small_fresh ]] && DD=data_final
        python -m graphharness.runner --harness "$OUT/gepa_${S}/best_harness_eval.json" --split "$SP" \
          --data-dir "$DD" --workers 8 --out "$OUT/eval_gepa_${S}/rep$R/$SP" $M
      done
    done
  fi
done
echo done
