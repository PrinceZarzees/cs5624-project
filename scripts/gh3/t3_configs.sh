# T3 (optimize + data) run configurations. Source after exp_lib.sh and splits.sh.
#
#   t3_config <run_name>   sets T3_METHOD, T3_ROUNDS, T3_TPT, T3_VPT, T3_SEED, T3_ARGS (array)
#
# Run name grammar: [a_]<method>_<pool><tpt>_<accept>[_r<rounds>][_c32][_s<k>]
#   a_     : start from baseline_a_py_nolib (default start: baseline_c_scale_nolib)
#   method : so (SkillOpt) | rrsi | gepa
#   pool   : train (orig, 60/task) | big (gh3_train_big, ~286/task) |
#            mix (gh3_train_big + gh3_train_medium, balanced 50/50 per task)
#   tpt    : training problems per task per round (6 or 24)
#   accept : val (150) | vmed (val_medium, 100) | vboth (val + val_medium, 250)
#   _r20   : 20 rounds (default 10)
#   _c32   : Qwen3-32B critic on a second GPU (needs CRITIC_MODEL_PATH in the job)
#   _s<k>  : optimizer seed index (s1 = 5624 default, s2 = 6624, s3 = 7624)
# Fixed for every T3 run: Qwen3-14B actor, max_steps 8,
# --critic-style nolib --example-select balanced --max-examples 12 --freeze-graph-view
# --critic-max-tokens 3000.
T3_START_C="results/qwen3-14b/gh3/harnesses/baselines/baseline_c_scale_nolib.json"
T3_START_A="results/qwen3-14b/gh3/harnesses/baselines/baseline_a_py_nolib.json"
T3_START="$T3_START_C"
T3_BIG="data/gh3/gh3_train_big"
T3_MED="data/gh3/gh3_train_medium"

t3_config() {
  local name="$1" rest method pool tpt accept
  T3_ROUNDS=10; T3_SEED=5624; T3_ARGS=(); T3_CRITIC32=0
  rest="$name"
  T3_START="$T3_START_C"
  if [[ "$rest" == a_* ]]; then T3_START="$T3_START_A"; rest="${rest#a_}"; fi
  method="${rest%%_*}"; rest="${rest#*_}"
  case "$method" in
    so) T3_METHOD=skillopt ;;
    rrsi) T3_METHOD=rrsi ;;
    gepa) T3_METHOD=gepa ;;
    *) echo "t3_config: bad method in $name" >&2; return 1 ;;
  esac
  local poolspec="${rest%%_*}"; rest="${rest#*_}"
  pool="${poolspec%%[0-9]*}"; tpt="${poolspec#"$pool"}"
  [[ -n "$tpt" ]] || { echo "t3_config: missing train/task in $name" >&2; return 1; }
  T3_TPT="$tpt"
  case "$pool" in
    train) T3_ARGS+=(--train-split train) ;;
    big) T3_ARGS+=(--train-split "$T3_BIG") ;;
    mix) T3_ARGS+=(--train-split "$T3_BIG,$T3_MED" --balance-sources) ;;
    *) echo "t3_config: bad pool in $name" >&2; return 1 ;;
  esac
  accept="${rest%%_*}"; [[ "$rest" == *_* ]] && rest="${rest#*_}" || rest=""
  case "$accept" in
    val) T3_ARGS+=(--val-split val); T3_VPT=30 ;;
    vmed) T3_ARGS+=(--val-split val_medium); T3_VPT=20 ;;
    vboth) T3_ARGS+=(--val-split val,val_medium); T3_VPT=50 ;;
    *) echo "t3_config: bad acceptance split in $name" >&2; return 1 ;;
  esac
  # RRSI splits the acceptance set into 2 disjoint views of VPT/task each.
  [[ "$T3_METHOD" == rrsi ]] && T3_VPT=$(( T3_VPT / 2 ))
  local tok
  for tok in ${rest//_/ }; do
    case "$tok" in
      r[0-9]*) T3_ROUNDS="${tok#r}" ;;
      c32) T3_CRITIC32=1 ;;
      s1) T3_SEED=5624 ;; s2) T3_SEED=6624 ;; s3) T3_SEED=7624 ;;
      *) echo "t3_config: bad suffix $tok in $name" >&2; return 1 ;;
    esac
  done
  T3_ARGS+=(--critic-style nolib --example-select balanced --max-examples 12)
  case "$T3_METHOD" in
    skillopt|rrsi) T3_ARGS+=(--freeze-graph-view --critic-max-tokens 3000) ;;
    gepa) T3_ARGS+=(--critic-max-tokens 3000) ;;
  esac
  return 0
}

# Which dev splits were used for acceptance (not clean for that run's harness).
t3_dirty_splits() {
  case "$1" in
    *_vboth*) echo "val val_medium" ;;
    *_vmed*) echo "val_medium" ;;
    *_val*) echo "val" ;;
  esac
}
