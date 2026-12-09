#!/bin/bash
#SBATCH --job-name=xm_eval
#SBATCH --account=psgroup
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=96G
#SBATCH --gres=gpu:1
#SBATCH --time=14:00:00
#SBATCH --output=/home/zarzees5075/cs5624-zarzees/scripts/xmodel/logs/%x_%j.out
# Cross-model test runs (R1 scaling, R4 transfer, R2 test evals): one vLLM server,
# many harness x split x rep runs. Same budget as Qwen3-14B (8 steps, 30 s per
# code run, 16 KB output, temperature 0, 32k context, sandbox without network).
#   sbatch -M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short \
#     --export=ALL,XMODEL=mistral,OUT_SUBDIR=scaling,REPS=1 scripts/xmodel/run_eval.sbatch
# Env:
#   XMODEL      mistral | gptoss | qwen36            (scripts/xmodel/model_env.sh)
#   OUT_SUBDIR  scaling | transfer | optimized       -> $XROOT/$OUT_SUBDIR/<label>/<split>/rep<R>/
#   HARNESSES   space list of label=harness (built-in name or JSON path);
#               default = R1 set A, B, B v2, S (fixed check helpers)
#   SPLITS      default "test_small_fresh test_medium test_large30 test_stress30"
#   REPS        default "1 2 3";  TRAJ_REPS (default "1") keeps trajectories
#   SKIP_IF_SAME_AS  optional start harness: skip a label whose harness equals it
#               (an optimizer run that accepted no edit)
# Resumable: resubmit the same command after a timeout.
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-zarzees}"; cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
source scripts/xmodel/model_env.sh || exit 2
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
: "${OUT_SUBDIR:=scaling}"
: "${HARNESSES:=baseline_a=baseline_a baseline_b=baseline_b baseline_b_v2=baseline_b_v2 baseline_c_scale=results/qwen3-14b/harness_study/harnesses/scale/baseline_c_scale.json}"
: "${SPLITS:=test_small_fresh test_medium test_large30 test_stress30}"
: "${TRAJ_REPS:=1}"
export GRAPH_HARNESS_SANDBOX_NETWORK=require
python - <<'PY' || { echo "network isolation unavailable on $(hostname); aborting" >&2; exit 2; }
from graphharness.sandbox import network_isolation_status
s = network_isolation_status(); print("sandbox network:", s)
raise SystemExit(0 if s["sandbox_network_isolated"] else 1)
PY
exp_init "${XMODEL}_${OUT_SUBDIR}_rep${REPS// /}"
start_vllm "$VLLM_LOG" "${MAX_MODEL_LEN:-32768}"
for R in $REPS; do
  TRAJ=--no-trajectories
  [[ " $TRAJ_REPS " == *" $R "* ]] && TRAJ=""
  for HS in $HARNESSES; do
    L="${HS%%=*}"; H="${HS#*=}"
    if [[ -n "${SKIP_IF_SAME_AS:-}" && "$H" == *.json && -f "$H" ]] && harness_unchanged "$H" "$SKIP_IF_SAME_AS"; then
      echo "[skip] $L: harness equals $SKIP_IF_SAME_AS (no accepted edit)"; mkdir -p "$XROOT/$OUT_SUBDIR/$L"
      echo "UNCHANGED (equals $SKIP_IF_SAME_AS)" > "$XROOT/$OUT_SUBDIR/$L/UNCHANGED"; continue
    fi
    for S in $SPLITS; do
      # shellcheck disable=SC2086
      run_split "$XROOT/$OUT_SUBDIR/$L/$S/rep$R" "$H" "$S" $TRAJ ${RUN_EXTRA_ARGS:-}
    done
  done
done
exp_finish
