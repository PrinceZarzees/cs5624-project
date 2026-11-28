#!/usr/bin/env python3
"""Graph-level disjointness check of new split(s) against ALL existing splits.

Stricter than scripts/final/check_disjoint.py (which keys on task + graph +
params and only knows the original six splits):
  1. exact graph key: node list + undirected edge set, ignoring task/params;
  2. isomorphism-invariant: Weisfeiler-Lehman hash, computed only for graphs
     whose (|V|, |E|) also occurs on the other side (a WL collision is reported
     and then confirmed with nx.is_isomorphic, so it is never a false alarm);
  3. no duplicate graph inside or between the new splits themselves.

    python scripts/qwen14b/check_disjoint_all.py data/test_large30.jsonl data/test_stress30.jsonl

Exit status 1 on any overlap.
"""
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import warnings

import networkx as nx

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
from graphharness.data_loader import load_jsonl, to_graph  # noqa: E402

warnings.filterwarnings("ignore", message="The hashes produced", category=UserWarning)

EXISTING = [
    "data/train.jsonl", "data/val.jsonl", "data/val_medium.jsonl",
    "data/test_small.jsonl", "data/test_medium.jsonl", "data/test_large.jsonl",
    "data/test_stress.jsonl", "data_final/test_small_fresh.jsonl",
    "data/test_large30.jsonl", "data/test_stress30.jsonl",
]


def exact_key(rec):
    edges = sorted(tuple(sorted(map(str, e[:2]))) for e in rec["graph"]["edges"])
    blob = json.dumps([sorted(map(str, rec["graph"]["nodes"])), edges])
    return hashlib.sha256(blob.encode()).hexdigest()


def size_key(rec):
    G = rec["graph"]
    return len(G["nodes"]), len({tuple(sorted(map(str, e[:2]))) for e in G["edges"]})


def main(new_paths):
    old, missing = [], []
    for p in EXISTING:
        path = REPO / p
        if path.exists():
            old += [(p, r) for r in load_jsonl(path)]
        else:
            missing.append(p)
    new_paths = [str(p) for p in new_paths]
    old = [(p, r) for p, r in old if str(REPO / p) not in {str(Path(x).resolve()) for x in new_paths}]
    new = [(p, r) for p in new_paths for r in load_jsonl(p)]
    if missing:
        print("WARNING existing split(s) not found, not checked:", missing)
    bad = 0

    # 1. exact graph identity (new vs old, and new vs new)
    seen = {exact_key(r): (p, r["id"]) for p, r in old}
    for p, r in new:
        k = exact_key(r)
        if k in seen:
            bad += 1
            print("EXACT OVERLAP", r["id"], "==", seen[k])
        seen[k] = (p, r["id"])

    # 2. isomorphism (new vs old, and new vs new) for graphs of equal size
    by_size = defaultdict(list)
    for p, r in old + new:
        by_size[size_key(r)].append((p, r))
    new_ids = {(p, r["id"]) for p, r in new}
    wl_checked = 0
    for group in by_size.values():
        if len(group) < 2 or not any((p, r["id"]) in new_ids for p, r in group):
            continue
        hashes = defaultdict(list)
        for p, r in group:
            G = to_graph(r)
            hashes[nx.weisfeiler_lehman_graph_hash(G, iterations=3)].append((p, r, G))
            wl_checked += 1
        for items in hashes.values():
            for i, (p1, r1, G1) in enumerate(items):
                for p2, r2, G2 in items[i + 1:]:
                    if (p1, r1["id"]) in new_ids or (p2, r2["id"]) in new_ids:
                        if nx.is_isomorphic(G1, G2):
                            bad += 1
                            print("ISOMORPHIC", f"{p1}:{r1['id']}", "~", f"{p2}:{r2['id']}")

    print(f"new={len(new)} ({', '.join(new_paths)}) existing={len(old)} graphs from "
          f"{len(EXISTING) - len(missing)} splits; WL-hashed {wl_checked} same-size graphs; "
          f"overlap={bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))
