#!/bin/bash
#SBATCH --job-name=xm_smoke
#SBATCH --account=psgroup
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=96G
#SBATCH --gres=gpu:1
#SBATCH --time=01:30:00
#SBATCH --output=/home/zarzees5075/cs5624-zarzees/scripts/xmodel/logs/%x_%j.out
# Smoke test for a new actor model:
#   sbatch -M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short \
#     --export=ALL,XMODEL=mistral scripts/xmodel/smoke.sbatch
# 1) server loads, 2) reasoning/output-budget probe (gpt-oss), 3) harness A on
# 20 test_small_fresh problems (4/task), 4) harness S on 6 stress30 problems.
# SMOKE_MAXTOK (space list) = max_tokens values to try for the A run.
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-zarzees}"; cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
source scripts/xmodel/model_env.sh || exit 2
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
export GRAPH_HARNESS_SANDBOX_NETWORK=require
exp_init "smoke_${XMODEL}"
start_vllm "$VLLM_LOG" 32768
SM="$XROOT/smoke/job${SLURM_JOB_ID:-local}"
mkdir -p "$SM"
EFFORTS=""; [[ "$XMODEL" == gptoss ]] && EFFORTS="low medium"
python scripts/xmodel/probe_reasoning.py --base-url "$BASE_URL" --model "$SERVED_NAME" \
  --max-tokens 768 2048 ${EFFORTS:+--efforts $EFFORTS} --n 16 2>&1 | tee "$SM/probe.txt"
for MT in ${SMOKE_MAXTOK:-$MAX_TOKENS}; do
  python -m graphharness.runner --harness baseline_a --split test_small_fresh --data-dir data_final \
    --limit-per-task 4 --max-steps 8 --workers 20 --out "$SM/A_small_mt$MT" \
    --model "$SERVED_NAME" --base-url "$BASE_URL" --max-tokens "$MT" --request-timeout 300 --quiet
done
python -m graphharness.runner --harness results/qwen3-14b/harness_study/harnesses/scale/baseline_c_scale.json \
  --split test_stress30 --data-dir data --limit-per-task 1 --max-steps 8 --workers 6 \
  --out "$SM/S_stress" $MODEL_ARGS --quiet
python - "$SM" <<'PY'
import glob, json, os, sys
for s in sorted(glob.glob(os.path.join(sys.argv[1], "*", "summary.json"))):
    d = json.load(open(s)); o = d["overall"]
    trs = glob.glob(os.path.join(os.path.dirname(s), "trajectories", "*.json"))
    tools = ok = nosteps = 0
    for t in trs:
        j = json.load(open(t))
        for st in j.get("steps", []):
            if st.get("action") == "code":
                tools += 1; ok += bool(st.get("ok"))
            if st.get("action") == "none":
                nosteps += 1
    print(f"{os.path.basename(os.path.dirname(s)):18s} n={o['n']} acc={o['accuracy']:.3f} parsed={o['parsed']:.2f} "
          f"errors={d.get('errors')} code_steps={tools} code_ok={ok} no_action_steps={nosteps} "
          f"tokens={d.get('tokens')} dur={d.get('duration_s',0):.0f}s")
PY
vllm_throughput "$VLLM_LOG"
exp_finish
