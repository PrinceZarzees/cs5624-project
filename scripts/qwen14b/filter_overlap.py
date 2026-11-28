#!/usr/bin/env python3
"""Drop records from new gh3 splits whose graph is isomorphic to a graph in a
DIFFERENT split (output of check_disjoint_all.py). Duplicates inside one
training split are kept (they cannot leak into evaluation).

    python scripts/qwen14b/filter_overlap.py <check_output.txt> data/gh3/*.jsonl
"""
import json, re, sys
from pathlib import Path

report, files = sys.argv[1], sys.argv[2:]
drop = {}  # file -> set(ids)
for line in open(report):
    m = re.match(r"(EXACT|ISOMORPHIC|DUP\w*) (\S+?):(\S+) ~ (\S+?):(\S+)", line.strip())
    if not m:
        continue
    fa, ia, fb, ib = m.group(2), m.group(3), m.group(4), m.group(5)
    if fa == fb:
        continue
    for f, i in ((fa, ia), (fb, ib)):
        if "data/gh3/" in f:
            drop.setdefault(f, set()).add(i)
for f in files:
    ids = drop.get(f, set())
    rows = [json.loads(l) for l in open(f)]
    keep = [r for r in rows if r["id"] not in ids]
    Path(f).write_text("".join(json.dumps(r) + "\n" for r in keep))
    print(f"{f}: {len(rows)} -> {len(keep)} (dropped {len(rows) - len(keep)})")
