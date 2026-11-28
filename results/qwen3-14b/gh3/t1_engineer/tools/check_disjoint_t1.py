#!/usr/bin/env python3
"""Graph-disjointness of the private T1 pool against EVERY official split.

Reuses scripts/qwen14b/check_disjoint_all.py (exact graph key + WL hash +
nx.is_isomorphic for equal-size graphs) but with the existing-split list
widened to all gh3 train/dev/test, original and bench splits. It prints only
ids of overlapping graphs and a summary line (no test contents).

    python results/qwen3-14b/gh3/t1_engineer/tools/check_disjoint_t1.py results/qwen3-14b/gh3/t1_engineer/data/t1_train_large.jsonl
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / "scripts" / "qwen14b"))
import check_disjoint_all as cda  # noqa: E402

SPLITS = [
    "data/train.jsonl", "data/val.jsonl", "data/val_medium.jsonl",
    "data/test_small.jsonl", "data/test_medium.jsonl", "data/test_large.jsonl",
    "data/test_stress.jsonl", "data_final/test_small_fresh.jsonl",
    "data/test_large30.jsonl", "data/test_stress30.jsonl",
    "data/gh3/gh3_train_big.jsonl", "data/gh3/gh3_train_medium.jsonl",
    "data/gh3/gh3_dev_large.jsonl", "data/gh3/gh3_unseen_small.jsonl",
    "data/gh3/gh3_unseen_medium.jsonl", "data/gh3/gh3_unseen_large.jsonl",
    "data/gh3/gh3_unseen_np_medium.jsonl", "data/bench/grapharena_easy.jsonl",
    "data/bench/grapharena_hard.jsonl", "data/bench/graphqa_test.jsonl",
]

if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    cda.EXISTING = SPLITS
    sys.exit(cda.main(sys.argv[1:]))
