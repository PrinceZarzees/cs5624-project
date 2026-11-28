#!/bin/bash
# Smoke test for Qwen3-14B on vLLM (thinking disabled).
# Submit from the repo root, on Tinkercliffs (A100 80GB; fastest queue when tested):
#   sbatch -M tinkercliffs scripts/qwen14b/smoke.sbatch
# Alternatives (override partition+qos on the command line):
#   sbatch -M falcon -p l40s_normal_q --qos=fal_l40s_normal_short scripts/qwen14b/smoke.sbatch
#   sbatch -M owl -p b200_normal_q --qos=owl_b200_normal_short scripts/qwen14b/smoke.sbatch
# Check expected start first with: sbatch -M <cluster> --test-only ...
#SBATCH --job-name=q14b_smoke
#SBATCH --account=psgroup
#SBATCH --partition=a100_normal_q
#SBATCH --qos=tc_a100_normal_short
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --gres=gpu:1
#SBATCH --time=01:00:00
#SBATCH --output=results/qwen3-14b/harness_study/E0_smoke/slurm_%j.out

set -uo pipefail
cd "${SLURM_SUBMIT_DIR:-$(dirname "$0")/../..}"
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh

OUT=results/qwen3-14b/harness_study/E0_smoke
mkdir -p "$OUT/logs"
T0=$SECONDS
echo "job=${SLURM_JOB_ID:-local} cluster=${SLURM_CLUSTER_NAME:-?} node=$(hostname)"
python -c "import vllm, torch; print('vllm', vllm.__version__, 'torch', torch.__version__, 'cuda', torch.version.cuda)"

start_vllm "$OUT/logs/vllm.log"
echo "server startup wall: $(( SECONDS - T0 ))s"

echo "=== raw chat request ==="
curl -s "$BASE_URL/chat/completions" -H 'Content-Type: application/json' \
  -d "{\"model\": \"$SERVED_NAME\", \"temperature\": 0, \"max_tokens\": 256,
       \"messages\": [{\"role\": \"user\", \"content\": \"A graph has edges 0-1, 1-2, 2-3. How many edges does it have? Answer with just the number.\"}]}" \
  > "$OUT/logs/raw_chat.json"
cat "$OUT/logs/raw_chat.json"; echo
python - "$OUT/logs/raw_chat.json" <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
m = r["choices"][0]["message"]
text = m.get("content") or ""
print("content:", repr(text))
print("reasoning_content:", repr(m.get("reasoning_content") or m.get("reasoning")))
print("usage:", r.get("usage"))
if "<think>" in text or "</think>" in text:
    print("FAIL: <think> block present in content"); sys.exit(1)
print("OK: no <think> block")
PY
RAW_OK=$?

echo "=== graphharness runner smoke ==="
T1=$SECONDS
# shellcheck disable=SC2086
python -m graphharness.runner --harness baseline_b_v2 --split test_small \
  --limit-per-task 2 --max-steps 8 --workers 8 --no-resume \
  --out "$OUT" $MODEL_ARGS
RUN_RC=$?
RUN_WALL=$(( SECONDS - T1 ))

echo "=== think-tag check on trajectories ==="
grep -rl "<think>" "$OUT" --include='*.jsonl' --include='*.json' | grep -v logs/ || echo "no <think> in outputs"

stop_vllm
echo "=== summary ==="
echo "raw_check_rc=$RAW_OK runner_rc=$RUN_RC runner_wall=${RUN_WALL}s total_wall=$(( SECONDS - T0 ))s"
vllm_throughput "$OUT/logs/vllm.log"
ls "$OUT"
exit $(( RAW_OK || RUN_RC ))
