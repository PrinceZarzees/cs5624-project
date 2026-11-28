# Experiment helpers for the Qwen3-14B reruns. Source AFTER env.sh and common.sh:
#   source scripts/qwen14b/env.sh
#   source scripts/qwen14b/common.sh
#   source scripts/qwen14b/exp_lib.sh
#   exp_init <exp_name>
#
# Every helper is idempotent/resumable: a finished output is skipped, a partial
# one is resumed (runner reuses predictions.jsonl; optimizers replay their
# SQLite response cache), so a timed-out or preempted job can simply be
# resubmitted with the same command. Layout: results/qwen3-14b/harness_study/LAYOUT.md.
#
# Tunables (env): WORKERS (32), MAX_STEPS (8), REPS ("1 2 3").

: "${WORKERS:=32}"
: "${MAX_STEPS:=8}"
: "${REPS:=1 2 3}"
export Q14="${Q14:-results/qwen3-14b/harness_study}"
PY="${PY:-python}"

# Dry-run hook (login node, no GPU): replace the vLLM server with any
# OpenAI-compatible stand-in, e.g. Q14_FAKE_SERVER_CMD="python fake.py --port {PORT}".
if [[ -n "${Q14_FAKE_SERVER_CMD:-}" ]]; then
  start_vllm() {
    mkdir -p "$(dirname "$1")"
    ${Q14_FAKE_SERVER_CMD//\{PORT\}/$PORT} > "$1" 2>&1 &
    export VLLM_PID=$!
    trap stop_vllm EXIT
    local i
    for i in $(seq 1 60); do
      curl -sf "http://127.0.0.1:${PORT}/health" >/dev/null 2>&1 && { echo "[fake] ready port=$PORT"; return 0; }
      sleep 0.5
    done
    echo "[fake] server did not start" >&2; exit 1
  }
fi

exp_init() {
  export EXP="${1:?exp_init <name>}"
  cd "$REPO" || exit 1
  mkdir -p "$Q14/logs"
  export GRAPH_HARNESS_SANDBOX_DIR="${TMPDIR:-/tmp}/gh_sandbox_${SLURM_JOB_ID:-$$}"
  mkdir -p "$GRAPH_HARNESS_SANDBOX_DIR"
  export VLLM_LOG="$Q14/logs/vllm_${EXP}_${SLURM_JOB_ID:-local}.log"
  echo "[exp] $EXP job=${SLURM_JOB_ID:-local} cluster=${SLURM_CLUSTER_NAME:-?} node=$(hostname) start=$(date -u +%FT%TZ)"
  echo "[exp] WORKERS=$WORKERS MAX_STEPS=$MAX_STEPS REPS='$REPS' MAX_TOKENS=${MAX_TOKENS:-} REQUEST_TIMEOUT=${REQUEST_TIMEOUT:-}"
  local f
  for f in data/train.jsonl data/val.jsonl data/test_small.jsonl data/test_medium.jsonl \
           data/test_large.jsonl data/test_stress.jsonl data_final/test_small_fresh.jsonl; do
    [[ -s "$f" ]] || { echo "[exp] missing $f; run: bash scripts/qwen14b/build_data.sh" >&2; exit 2; }
  done
  EXP_FAILS=0
}

_attempt() {  # _attempt <dir> start|end [rc]
  mkdir -p "$1"
  echo "$(date -u +%FT%TZ) job=${SLURM_JOB_ID:-local} $2${3:+ rc=$3}" >> "$1/attempts.log"
}

# Complete = summary.json present with errors == 0.
run_complete() {
  [[ -f "$1/summary.json" ]] || return 1
  "$PY" - "$1/summary.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
sys.exit(0 if d.get("errors", 1) == 0 else 1)
PY
}

_data_dir_for() {
  case "$1" in
    test_small_fresh|disconnected120) echo data_final ;;
    *) echo data ;;
  esac
}

# run_split <out_dir> <harness> <split> [extra runner args, e.g. --limit-per-task 5 --no-trajectories]
run_split() {
  local out="$1" harness="$2" split="$3"; shift 3
  if run_complete "$out"; then echo "[skip] $out complete"; return 0; fi
  echo "[run] $out  harness=$harness split=$split $*"
  _attempt "$out" start
  # shellcheck disable=SC2086
  "$PY" -m graphharness.runner --harness "$harness" --split "$split" \
    --data-dir "$(_data_dir_for "$split")" --max-steps "$MAX_STEPS" --workers "$WORKERS" \
    --out "$out" "$@" $MODEL_ARGS
  local rc=$?
  _attempt "$out" end "$rc"
  if [[ $rc -ne 0 ]]; then
    echo "[fail] $out rc=$rc" >&2; EXP_FAILS=$((EXP_FAILS + 1))
  elif ! run_complete "$out"; then
    echo "[warn] $out finished with errors>0 (resubmit to retry missing problems)" >&2
  fi
  return 0
}

_opt_summary_name() {
  case "$1" in
    skillopt|rrsi) echo optimization_summary.json ;;
    gepa) echo gepa_summary.json ;;
    meta) echo meta_summary.json ;;
    evoskill) echo evoskill_summary.json ;;
    *) echo "unknown method $1" >&2; return 1 ;;
  esac
}

# run_optimizer <method> <start> <out_dir> [extra optimizer args]
#   method: skillopt | rrsi | gepa | meta | evoskill
# Defaults ("main" profile, 14B): 10 rounds, 6 train/task (30), 30 val/task = the whole
# 150-problem val split (RRSI: 15/task in each of its 2 disjoint views = 150), so val
# accuracy has 0.67-pt resolution and is less saturated than the 4B runs' 50.
# The 4B settings were 6 rounds, 4 train/task, 10 val/task (use ROUNDS/TRAIN_PER_TASK/VAL_PER_TASK).
run_optimizer() {
  local method="$1" start="$2" out="$3"; shift 3
  local summary; summary="$(_opt_summary_name "$method")" || return 1
  if [[ -f "$out/$summary" ]]; then echo "[skip] $out/$summary exists"; return 0; fi
  local dv=30; [[ "$method" == rrsi ]] && dv=15
  local rounds="${ROUNDS:-10}" tpt="${TRAIN_PER_TASK:-6}" vpt="${VAL_PER_TASK:-$dv}"
  local cmd
  case "$method" in
    skillopt) cmd=(-m graphharness.optimizer) ;;
    rrsi)     cmd=(-m graphharness.optimizer --rrs) ;;
    gepa)     cmd=(-m graphharness.gepa --candidates-per-round "${CANDIDATES_PER_ROUND:-2}") ;;
    meta)     cmd=(-m graphharness.meta_harness) ;;
    evoskill) cmd=(-m graphharness.evoskill) ;;
  esac
  mkdir -p "$out"
  echo "[opt] $method start=$start out=$out rounds=$rounds train/task=$tpt val/task=$vpt $*"
  _attempt "$out" start
  # shellcheck disable=SC2086
  "$PY" "${cmd[@]}" --start "$(resolve_start "$start")" --rounds "$rounds" \
    --train-per-task "$tpt" --val-per-task "$vpt" --max-steps "$MAX_STEPS" \
    --seed "${SEED:-5624}" --workers "$WORKERS" --out "$out" "$@" \
    --cache "$out/cache.sqlite" $MODEL_ARGS 2>&1 | tee -a "$out/optimizer.log"
  local rc=${PIPESTATUS[0]}
  _attempt "$out" end "$rc"
  if [[ $rc -ne 0 || ! -f "$out/$summary" ]]; then
    echo "[fail] optimizer $out rc=$rc" >&2; EXP_FAILS=$((EXP_FAILS + 1)); return 1
  fi
  return 0
}

# resolve_start <label> -> a built-in harness name, or the JSON file for a
# non-built-in start label (e.g. baseline_a_text, baseline_a_py_nolib).
resolve_start() {
  local d
  for d in results/qwen3-14b/harness_study/harnesses/tool_access results/qwen3-14b/harness_study/harnesses/tool_ladder; do
    if [[ -f "$d/$1.json" ]]; then echo "$d/$1.json"; return 0; fi
  done
  echo "$1"
}

# harness_unchanged <best_harness.json> <start> -> 0 if same config (ignoring name/notes)
harness_unchanged() {
  "$PY" - "$1" "$2" <<'PY'
import sys
from graphharness.cli_common import harness_from_arg
a = harness_from_arg(sys.argv[1]).to_dict(); b = harness_from_arg(sys.argv[2]).to_dict()
for d in (a, b):
    d.pop("name", None); d.pop("notes", None)
sys.exit(0 if a == b else 1)
PY
}

# run_ablation <out_dir> <harness> <split>
run_ablation() {
  local out="$1" harness="$2" split="$3"
  if [[ -f "$out/ablation_summary.json" ]]; then echo "[skip] $out ablation done"; return 0; fi
  echo "[ablate] $harness on $split -> $out"
  _attempt "$out" start
  # shellcheck disable=SC2086
  "$PY" -m graphharness.ablation --harness "$harness" --split "$split" \
    --data-dir "$(_data_dir_for "$split")" --max-steps "$MAX_STEPS" --workers "$WORKERS" \
    --out "$out" $MODEL_ARGS
  local rc=$?
  _attempt "$out" end "$rc"
  [[ $rc -eq 0 ]] || { echo "[fail] ablation $out rc=$rc" >&2; EXP_FAILS=$((EXP_FAILS + 1)); }
  return 0
}

exp_finish() {
  stop_vllm
  command -v vllm_throughput >/dev/null && [[ -f "$VLLM_LOG" ]] && vllm_throughput "$VLLM_LOG"
  echo "[exp] $EXP end=$(date -u +%FT%TZ) failures=$EXP_FAILS"
  exit $(( EXP_FAILS > 0 ? 1 : 0 ))
}
