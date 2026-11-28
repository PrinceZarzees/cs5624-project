#!/bin/bash
#SBATCH --job-name=gh3_t5_synth
#SBATCH --account=psgroup
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=96G
#SBATCH --gres=gpu:1
#SBATCH --time=06:00:00
#SBATCH --output=results/qwen3-14b/gh3/logs/%x_%j.out
# T5 (HDA): program synthesis with a local vLLM server, then dev-based freezing.
#
#   sbatch -M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short --job-name=gh3_t5_<what> \
#     --export=ALL,SPECS="qwen_lab:labelled:seen qwen_so:statement_only:all" scripts/gh3/hda/synth.sbatch
#
# SPECS: space-separated name:mode:taskset (taskset = seen | unseen | all | t1,t2,...)
#   runs go to results/qwen3-14b/gh3/t5_hda/runs/<name>, frozen programs to
#   results/qwen3-14b/gh3/t5_hda/programs/<name>, dev scores (seen tasks only) to
#   results/qwen3-14b/gh3/t5_hda/scores/<name>/<split>.
# Env: THINKING (1), ROUNDS (5), MAX_TOKENS (28000), MODEL_PATH/SERVED_NAME, SEED (1),
#      SYNTH_EXTRA (extra synth.py args)
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-qwen14b}"; cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
: "${SPECS:?set SPECS}"; : "${THINKING:=1}"; : "${ROUNDS:=5}"; : "${SEED:=1}"
SYN_MAX_TOKENS="${SYN_MAX_TOKENS:-28000}"
export GRAPH_HARNESS_SANDBOX_NETWORK=require
export GRAPH_HARNESS_SANDBOX_DIR="${TMPDIR:-/tmp}/gh_sandbox_${SLURM_JOB_ID:-$$}"; mkdir -p "$GRAPH_HARNESS_SANDBOX_DIR"
export HDA_SANDBOX_SLOTS="${HDA_SANDBOX_SLOTS:-$(( $(nproc) - 2 ))}"
python - <<'PY' || { echo "network isolation unavailable on $(hostname); aborting" >&2; exit 2; }
from graphharness.sandbox import network_isolation_status
s = network_isolation_status(); print("sandbox network:", s)
raise SystemExit(0 if s["sandbox_network_isolated"] else 1)
PY
T5=results/qwen3-14b/gh3/t5_hda
SEEN="shortest_path connected_components cycle_detection diameter max_clique"
UNSEEN="reachability common_neighbors triangle_counting node_degree edge_existence edge_count disconnected_nodes max_independent_set min_vertex_cover hamiltonian_path"
export VLLM_LOG="results/qwen3-14b/gh3/logs/vllm_${SLURM_JOB_NAME:-t5}_${SLURM_JOB_ID:-local}.log"
start_vllm "$VLLM_LOG" "${MAX_MODEL_LEN:-40960}"
pids=()
for spec in $SPECS; do
  IFS=: read -r name mode tset <<< "$spec"
  case "$tset" in seen) tasks="$SEEN";; unseen) tasks="$UNSEEN";; all) tasks="$SEEN $UNSEEN";; *) tasks="${tset//,/ }";; esac
  mkdir -p "$T5/runs/$name"
  python scripts/gh3/hda/synth.py --mode "$mode" --tasks $tasks --out "$T5/runs/$name" \
    --model "$SERVED_NAME" --base-url "$BASE_URL" --thinking "$THINKING" --rounds "$ROUNDS" \
    --max-tokens "$SYN_MAX_TOKENS" --seed "$SEED" ${SYNTH_EXTRA:-} > "$T5/runs/$name/synth.log" 2>&1 &
  pids+=($!)
done
for p in "${pids[@]}"; do wait "$p"; done
vllm_throughput "$VLLM_LOG"
stop_vllm
for spec in $SPECS; do
  IFS=: read -r name mode tset <<< "$spec"
  tail -25 "$T5/runs/$name/synth.log"
  python scripts/gh3/hda/freeze.py "$T5/runs/$name" "$T5/programs/$name"
  for S in val val_medium gh3_dev_large; do
    python scripts/gh3/hda/score_programs.py "$T5/programs/$name" "$S" --tasks $SEEN
  done
done
echo "done $(date)"
