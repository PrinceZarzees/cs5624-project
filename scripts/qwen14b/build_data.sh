#!/bin/bash
# Rebuild the synthetic splits (CPU, ~15 s) and verify them against the
# committed manifests. data/*.jsonl and data_final/ are gitignored, so a fresh
# checkout needs this once before any GPU job.
#   bash scripts/qwen14b/build_data.sh
#
# - data/{train,val,test_small,test_medium,test_large,test_stress}.jsonl
#   seed 5624 (configs/data_splits.json), checked against data/manifest.json
# - data_final/test_small_fresh.jsonl
#   seed 56240, 30/task, |V| 4-50, checked against data/manifest_final.json,
#   then checked disjoint from the six splits (scripts/final/check_disjoint.py)
# - data/val_medium.jsonl (14B optimizer variant "valmed"): seed 56241, 20/task,
#   |V| 100-300, checked disjoint from the six splits; sha256 printed (no manifest)
# - data/test_large30.jsonl, data/test_stress30.jsonl (v2, E18): seed 56242
#   (configs/data_splits_v2.json), 6 tasks incl. reachability x 30, |V| 500-1000 /
#   2000, checked against data/manifest_v2.json and graph-level disjoint (exact +
#   isomorphism) from ALL earlier splits (scripts/qwen14b/check_disjoint_all.py)
# - data/bench/{grapharena_easy,grapharena_hard,graphqa_test}.jsonl (E6_bench_full):
#   full GraphArena/GraphQA test sets converted from the Phase-1 files
#   (python -m graphharness.bench_full); skipped with a warning if those are absent.
#   Counts/exclusions in data/bench/manifest.json and data/bench/README.md.
#
# ONLY=v2 bash scripts/qwen14b/build_data.sh   builds/verifies only the last two
# items and leaves the original splits untouched (safe while jobs read them).
set -euo pipefail
umask 0007
REPO="${REPO:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
cd "$REPO"
PY="${PY:-python3}"
export PYTHONPATH="$REPO/src${PYTHONPATH:+:$PYTHONPATH}"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT

build_v2() {
  "$PY" -m graphharness.build_data --config configs/data_splits_v2.json --out "$TMP/v2"
  "$PY" - "$TMP/v2" <<'PY'
import hashlib, json, sys
from pathlib import Path
tmp = Path(sys.argv[1]); ok = True
for name, info in json.load(open("data/manifest_v2.json"))["files"].items():
    got = hashlib.sha256((tmp / name).read_bytes()).hexdigest()
    good = got == info["sha256"]; ok &= good
    print(f"{'OK ' if good else 'BAD'} {name} {got[:16]} (manifest {info['sha256'][:16]})")
sys.exit(0 if ok else 1)
PY
  "$PY" scripts/qwen14b/check_disjoint_all.py "$TMP/v2/test_large30.jsonl" "$TMP/v2/test_stress30.jsonl"
  cp "$TMP/v2/test_large30.jsonl" "$TMP/v2/test_stress30.jsonl" data/
  if [[ -e data/tasks_grapharena_easy.jsonl && -e data/tasks_graphqa_test.jsonl ]]; then
    "$PY" -m graphharness.bench_full --data-dir data --out "$TMP/bench"
    mkdir -p data/bench
    cp "$TMP/bench/"*.jsonl "$TMP/bench/manifest.json" data/bench/
  else
    echo "WARNING: Phase-1 benchmark files missing in data/; data/bench not built" >&2
  fi
}
if [[ "${ONLY:-}" == v2 ]]; then build_v2; echo "v2 data ready"; exit 0; fi

"$PY" -m graphharness.build_data --out "$TMP/main"
cat > "$TMP/final.json" <<'EOF'
{"seed": 56240,
 "tasks": ["shortest_path", "connected_components", "cycle_detection", "diameter", "max_clique"],
 "splits": {"test_small_fresh": {"n_range": [4, 50], "per_task": 30}}}
EOF
"$PY" -m graphharness.build_data --config "$TMP/final.json" --out "$TMP/final"
cat > "$TMP/valmed.json" <<'EOF2'
{"seed": 56241,
 "tasks": ["shortest_path", "connected_components", "cycle_detection", "diameter", "max_clique"],
 "splits": {"val_medium": {"n_range": [100, 300], "per_task": 20}}}
EOF2
"$PY" -m graphharness.build_data --config "$TMP/valmed.json" --out "$TMP/valmed"

"$PY" - "$TMP" <<'PY'
import hashlib, json, sys
from pathlib import Path
tmp = Path(sys.argv[1]); ok = True
for manifest, sub in (("data/manifest.json", "main"), ("data/manifest_final.json", "final")):
    for name, info in json.load(open(manifest))["files"].items():
        got = hashlib.sha256((tmp / sub / name).read_bytes()).hexdigest()
        good = got == info["sha256"]; ok &= good
        print(f"{'OK ' if good else 'BAD'} {name} {got[:16]} (manifest {info['sha256'][:16]})")
sys.exit(0 if ok else 1)
PY

mkdir -p data_final
for s in train val test_small test_medium test_large test_stress; do
  # data/ may hold symlinks to another checkout; replace them with real files
  rm -f "data/$s.jsonl"; cp "$TMP/main/$s.jsonl" "data/$s.jsonl"
done
cp "$TMP/final/test_small_fresh.jsonl" data_final/test_small_fresh.jsonl
cp data/manifest_final.json data_final/manifest.json
"$PY" scripts/final/check_disjoint.py data_final/test_small_fresh.jsonl
cp "$TMP/valmed/val_medium.jsonl" data/val_medium.jsonl
"$PY" scripts/final/check_disjoint.py data/val_medium.jsonl
sha256sum data/val_medium.jsonl
build_v2
echo "data ready"
