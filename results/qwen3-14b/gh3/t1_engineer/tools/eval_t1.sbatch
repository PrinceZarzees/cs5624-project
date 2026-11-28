#!/bin/bash
#SBATCH --job-name=gh3_eval
#SBATCH --account=psgroup
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --gres=gpu:1
#SBATCH --time=06:00:00
#SBATCH --output=results/qwen3-14b/gh3/logs/%x_%j.out
# T1 copy of scripts/gh3/eval.sbatch: identical, except splits found in results/qwen3-14b/gh3/t1_engineer/data (private training pools) load from there.
# Generic harness evaluation for the gh3 study (Qwen3-14B on vLLM, no network in the sandbox).
#
#   sbatch -M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short \
#     --job-name=gh3_<track>_<what> \
#     --export=ALL,HARNESSES="path/a.json path/b.json",SPLITS="val val_medium",REPS="1",OUT_ROOT=results/qwen3-14b/gh3/<track>/runs \
#     scripts/gh3/eval.sbatch
#   (Falcon L40S also works: sbatch -M falcon -p l40s_normal_q --qos=fal_l40s_normal_short ...)
#
# Env:
#   HARNESSES   space-separated harness JSON paths (or built-in names); required
#   SPLITS      split names (see scripts/gh3/splits.sh for groups); required
#   OUT_ROOT    results go to $OUT_ROOT/<harness stem>/<split>/rep<R>; required
#   REPS        default "1"
#   LIMIT_PER_TASK  optional --limit-per-task N
#   TRAJ        "1" keeps trajectories (default 1; set 0 for big test runs)
#   WORKERS (32) MAX_STEPS (harness value if unset: we pass the harness max_steps) MAX_TOKENS (768)
#   MODEL_PATH / SERVED_NAME to evaluate another model (cross-model check)
#   MAX_MODEL_LEN (32768)
# Resumable: resubmit the same command; finished run dirs are skipped.
set -uo pipefail
REPO="${REPO:-/home/zarzees5075/cs5624-zarzees}"; cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
source scripts/qwen14b/exp_lib.sh
source scripts/gh3/splits.sh
: "${HARNESSES:?set HARNESSES}"; : "${SPLITS:?set SPLITS}"; : "${OUT_ROOT:?set OUT_ROOT}"
: "${REPS:=1}"; : "${TRAJ:=1}"
export GRAPH_HARNESS_SANDBOX_NETWORK=require
python - <<'PY' || { echo "network isolation unavailable on $(hostname); aborting" >&2; exit 2; }
from graphharness.sandbox import network_isolation_status
s = network_isolation_status(); print("sandbox network:", s)
raise SystemExit(0 if s["sandbox_network_isolated"] else 1)
PY
# exp_init checks the original data files and sets up sandbox dir + logs.
exp_init "gh3_${SLURM_JOB_NAME:-eval}"
export VLLM_LOG="$GH3/logs/vllm_${SLURM_JOB_NAME:-eval}_${SLURM_JOB_ID:-local}.log"
start_vllm "$VLLM_LOG" "${MAX_MODEL_LEN:-32768}"
for R in $REPS; do
  for H in $HARNESSES; do
    stem="$(basename "$H" .json)"
    ms="$(python -c "import sys; from graphharness.cli_common import harness_from_arg as h; print(h(sys.argv[1]).max_steps)" "$H")"
    for S in $SPLITS; do
      dd="$(gh3_data_dir "$S")"; [[ -f results/qwen3-14b/gh3/t1_engineer/data/$S.jsonl ]] && dd=results/qwen3-14b/gh3/t1_engineer/data; extra=(--data-dir "$dd")
      [[ -n "${LIMIT_PER_TASK:-}" ]] && extra+=(--limit-per-task "$LIMIT_PER_TASK")
      [[ "$TRAJ" == 1 ]] || extra+=(--no-trajectories)
      MAX_STEPS="${MAX_STEPS_OVERRIDE:-$ms}" run_split "$OUT_ROOT/$stem/$S/rep$R" "$H" "$S" "${extra[@]}"
    done
  done
done
exp_finish
