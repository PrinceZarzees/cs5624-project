#!/bin/bash
#SBATCH --job-name=gh3_t5_score
#SBATCH --account=psgroup
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=48G
#SBATCH --time=04:00:00
#SBATCH --output=results/qwen3-14b/gh3/logs/%x_%j.out
# CPU-only scoring of frozen T5 (HDA) programs on any splits (no LLM, no GPU).
# For the COORDINATOR (final locked-test evaluation); T5 itself ran it only on train/dev.
#   sbatch -M tinkercliffs -p normal_q --export=ALL,PROGRAMS=results/qwen3-14b/gh3/t5_hda/programs/qwen_so,SPLITS="test_small_fresh test_medium test_large30 test_stress30 gh3_unseen_small gh3_unseen_medium gh3_unseen_large gh3_unseen_np_medium" scripts/gh3/hda/score_test.sbatch
# Results: results/qwen3-14b/gh3/t5_hda/scores/<programs dir name>/<split>/summary.json
# OUT_TAG (optional): write to scores/<name>_<OUT_TAG>/<split> instead
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-qwen14b}"; cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
: "${PROGRAMS:?set PROGRAMS}"; : "${SPLITS:?set SPLITS}"
export GRAPH_HARNESS_SANDBOX_NETWORK=require
export GRAPH_HARNESS_SANDBOX_DIR="${TMPDIR:-/tmp}/gh_sandbox_${SLURM_JOB_ID:-$$}"; mkdir -p "$GRAPH_HARNESS_SANDBOX_DIR"
python - <<'PY' || { echo "network isolation unavailable on $(hostname); aborting" >&2; exit 2; }
from graphharness.sandbox import network_isolation_status
s = network_isolation_status(); print("sandbox network:", s)
raise SystemExit(0 if s["sandbox_network_isolated"] else 1)
PY
export HDA_SANDBOX_SLOTS="${HDA_SANDBOX_SLOTS:-$(( $(nproc) - 1 ))}"
for S in $SPLITS; do
  extra=(); [[ -n "${OUT_TAG:-}" ]] && extra=(--out "results/qwen3-14b/gh3/t5_hda/scores/$(basename "$PROGRAMS")_${OUT_TAG}/$S")
  python scripts/gh3/hda/score_programs.py "$PROGRAMS" "$S" "${extra[@]}"
done
