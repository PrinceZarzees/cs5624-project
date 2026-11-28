#!/usr/bin/env python3
"""C6/E20: build the candidate-harness pool for the SkillLift-style proxy study.

Collects every candidate harness written by the Qwen3-14B optimizer runs (E3) with
tools (full NetworkX) or Python-without-NetworkX, plus each run's start harness,
dedupes them by content, and writes uniquely named copies plus a pool.csv with the
optimizer, start, round, tool mode and the validation accuracy the optimizer measured.
No-tools (text) runs are excluded: on large graphs their prompts overflow the context,
so they would make any ranking look trivially good.
"""
import csv, hashlib, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
E3 = ROOT / "results/qwen3-14b/harness_study/E3_optimizers"
OUT = ROOT / "results/qwen3-14b/harness_study/E20_proxy"
RUNS = [d for d in sorted(E3.iterdir()) if d.is_dir() and not d.name.startswith("eval_")
        and (d / "candidates").is_dir() and not d.name.endswith("_text")]

def key(h):
    h = dict(h); h.pop("name", None); h.pop("notes", None); h.pop("version", None)
    return hashlib.sha256(json.dumps(h, sort_keys=True).encode()).hexdigest()[:16]

def val_accs(run):
    """round -> list of candidate val accuracies, in candidate order; round 0 -> start."""
    out = {}
    for line in open(run / "history.jsonl"):
        r = json.loads(line)
        if r.get("role") == "initial" or r.get("round") == 0:
            out[0] = [r.get("val_accuracy")]
        elif "candidates" in r:
            out[r["round"]] = [c.get("accuracy") for c in r["candidates"]]
        elif "val_accuracy" in r:   # skillopt/rrsi: one candidate per round
            out[r["round"]] = [r.get("candidate_val_accuracy", r.get("val_accuracy"))]
    return out

(OUT / "candidates").mkdir(parents=True, exist_ok=True)
seen, rows = {}, []
for run in RUNS:
    method, start = run.name.split("_", 1)
    mode = "py_nolib" if "py_nolib" in start else "fullnx"
    vacc = val_accs(run)
    files = sorted(p for p in (run / "candidates").glob("*.json"))
    summ = next(iter(run.glob("*summary.json")))
    start_h = json.load(open(summ))["start_harness"]
    items = [("start", 0, 0, start_h)]
    for p in files:
        m = re.match(r"round_(\d+)(?:_(\d+))?\.json", p.name)
        if not m: continue
        items.append((p.stem, int(m.group(1)), int(m.group(2) or 0), json.load(open(p))))
    for stem, rnd, idx, h in items:
        k = key(h)
        va = (vacc.get(rnd) or [None])
        va = va[idx] if idx < len(va) else None
        if k in seen:
            seen[k]["also_in"] += f";{run.name}:{stem}"; continue
        cid = f"{run.name}__{stem}"
        h = dict(h); h["name"] = cid
        (OUT / "candidates" / f"{cid}.json").write_text(json.dumps(h, indent=2))
        row = dict(cid=cid, run=run.name, method=method, start=start, mode=mode, round=rnd, idx=idx,
                   opt_val_split="val_medium" if "valmed" in start else "val", opt_val_acc=va,
                   n_rules=len(h.get("rules", [])), prompt_chars=len(h.get("system_prompt", "")) + sum(len(r) for r in h.get("rules", [])),
                   graph_view=h.get("graph_view"), hash=k, also_in="")
        seen[k] = row; rows.append(row)
with open(OUT / "pool.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(f"{len(rows)} unique candidates from {len(RUNS)} runs;",
      {m: sum(r['mode'] == m for r in rows) for m in ('fullnx', 'py_nolib')})
