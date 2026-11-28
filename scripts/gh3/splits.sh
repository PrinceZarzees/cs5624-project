# Split groups and data dirs for the gh3 ("good graph harness") study.
# Source after scripts/qwen14b/exp_lib.sh.
#
# Allowed for DEVELOPMENT (look at failures, tune, accept/reject):
#   train, gh3_train_big, gh3_train_medium   (training pools, seen tasks)
#   val, val_medium, gh3_dev_large           (dev/selection, seen tasks)
# LOCKED TEST (final evaluation only; never used to choose or edit a harness):
#   seen tasks:   test_small_fresh test_medium test_large30 test_stress30
#   unseen tasks: gh3_unseen_small gh3_unseen_medium gh3_unseen_large gh3_unseen_np_medium
#   real bench:   grapharena_easy grapharena_hard graphqa_test (use LIMIT_PER_TASK=100)
export GH3_DEV="val val_medium gh3_dev_large"
export GH3_TEST_SEEN="test_small_fresh test_medium test_large30 test_stress30"
export GH3_TEST_UNSEEN="gh3_unseen_small gh3_unseen_medium gh3_unseen_large gh3_unseen_np_medium"
export GH3_TEST_BENCH="grapharena_easy grapharena_hard graphqa_test"
export GH3="results/qwen3-14b/gh3"

gh3_data_dir() {
  case "$1" in
    gh3_*) echo data/gh3 ;;
    test_small_fresh|disconnected120) echo data_final ;;
    grapharena_easy|grapharena_hard|graphqa_test) echo data/bench ;;
    *) echo data ;;
  esac
}
