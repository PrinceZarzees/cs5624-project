"""Private TRAINING pool of large graphs (seen tasks only) for T1 failure analysis.

No official training pool has 500-2000-node graphs, so this builds one with the
project's own generator (graphharness.build_data.make_record) and a seed that
is not used by any official split.  Used only for diagnosis, never selection.
    python results/qwen3-14b/gh3/t1_engineer/tools/build_train_large.py
"""
import json, random, zlib
from pathlib import Path
from graphharness.build_data import make_record

OUT = Path(__file__).resolve().parents[1] / "data" / "t1_train_large.jsonl"
TASKS = ["shortest_path", "connected_components", "cycle_detection", "diameter", "max_clique"]
SEED, PER_TASK, SPLIT = 77123, 12, "t1_train_large"
recs = []
for task in TASKS:
    rng = random.Random(SEED * 1_000_003 + zlib.crc32(f"{SPLIT}/{task}".encode()))
    for i in range(PER_TASK):
        n = rng.choice([rng.randint(500, 1000), rng.randint(1000, 2000)])
        recs.append(make_record(task, SPLIT, len(recs), n, rng))
OUT.parent.mkdir(parents=True, exist_ok=True)
with OUT.open("w") as f:
    for r in recs:
        f.write(json.dumps(r) + "\n")
print(OUT, len(recs))
