"""Summaries for T5 runs: per task round curves, tokens, frozen dev scores.

    python scripts/gh3/hda/report.py <run name> [<run name> ...]
(run names = dirs under results/qwen3-14b/gh3/t5_hda/runs; frozen programs and
scores are looked up under programs/<name> and scores/<name>.)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

T5 = Path(__file__).resolve().parents[3] / "results/qwen3-14b/gh3/t5_hda"
DEV = ["val", "val_medium", "gh3_dev_large"]


def main():
    for name in sys.argv[1:]:
        run = T5 / "runs" / name
        cfg = json.loads((run / "config.json").read_text())
        print(f"## {name}  (mode={cfg['mode']}, model={cfg['model']}, thinking={cfg['thinking']})")
        dev_rounds = json.loads((run / "dev_rounds.json").read_text()) if (run / "dev_rounds.json").exists() else {}
        sel = json.loads((T5 / "programs" / name / "selection.json").read_text()).get("tasks", {}) \
            if (T5 / "programs" / name / "selection.json").exists() else {}
        tot = dict(prompt=0, completion=0, calls=0, think=0)
        print("| task | rounds: synth score (dev mean) | chosen | tokens p/c | thinking chars |")
        print("|---|---|---|---|---|")
        for tdir in sorted(p for p in run.iterdir() if p.is_dir()):
            sp = tdir / "summary.json"
            if not sp.exists():
                print(f"| {tdir.name} | (not finished) | | | |")
                continue
            s = json.loads(sp.read_text())
            dr = dev_rounds.get(tdir.name, {})
            cells = []
            for h in s["rounds"]:
                if not h.get("ok"):
                    cells.append(f"r{h['round']}:none")
                    continue
                d = dr.get(str(h["round"]))
                cells.append(f"r{h['round']}:{h['score']:.2f}" + (f" ({100 * d['mean']:.0f})" if d else ""))
            tk = s["tokens"]
            for k in ("prompt", "completion", "calls"):
                tot[k] += tk[k]
            tot["think"] += tk["thinking_chars"]
            ch = sel.get(tdir.name, {}).get("round")
            print(f"| {tdir.name} | {' '.join(cells)} | r{ch} | {tk['prompt']}/{tk['completion']} | {tk['thinking_chars']} |")
        print(f"\ntotal: {tot['calls']} LLM calls, {tot['prompt']} prompt + {tot['completion']} completion tokens, "
              f"{tot['think']} thinking chars")
        rows = {}
        for split in DEV:
            p = T5 / "scores" / name / split / "summary.json"
            if p.exists():
                rows[split] = json.loads(p.read_text())
        if rows:
            tasks = sorted({t for r in rows.values() for t in r["by_task"]})
            print("\n| frozen programs | " + " | ".join(DEV) + " |")
            print("|---|" + "---|" * len(DEV))
            print("| overall | " + " | ".join(f"{100 * rows[s]['acc']:.1f}" if s in rows else "-" for s in DEV) + " |")
            for t in tasks:
                cells = []
                for s in DEV:
                    b = rows.get(s, {}).get("by_task", {}).get(t)
                    if not b or b.get("missing_program"):
                        cells.append("-")
                    else:
                        cells.append(f"{100 * b['acc']:.0f} ({b['mean_t']:.2f}s/{b['max_t']:.1f}s)"
                                     if b.get("mean_t") is not None else f"{100 * b['acc']:.0f}")
                print(f"| {t} | " + " | ".join(cells) + " |")
        print()


if __name__ == "__main__":
    main()
