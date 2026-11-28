#!/usr/bin/env python3
"""Pick the optimized harness to ablate (E12 best_optimized), using VALIDATION only.

Candidates: every main-profile optimizer output dir, E3_optimizers/<method>_<start>
and E4_evoskill/<start> (no _4bcfg/_valmed variants), that has a finished
summary, accepted >= 1 edit (history rows with round > 0 and accepted: true)
and whose best harness has >= 1 rule.
Ranking: best_val_accuracy, then gain over the initial val accuracy, then fewer
rules. Test splits are never read.

Writes <out>/SELECTED.json (always) and <out>/harness.json (if one is picked).
Exit code 0 if a harness was picked, 3 if none qualifies.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

SUMMARIES = ("optimization_summary.json", "gepa_summary.json",
             "meta_summary.json", "evoskill_summary.json")


def candidates(root: Path):
    # main-profile runs only: their val numbers are on the same 150-problem val split
    # (variants *_4bcfg use 50 val problems, *_valmed a different split)
    main = re.compile(r"^(skillopt|gepa|rrsi|meta)_baseline_(a|b)$")
    dirs = [d for d in sorted((root / "E3_optimizers").iterdir())
            if d.is_dir() and main.match(d.name)] if (root / "E3_optimizers").is_dir() else []
    dirs += [d for d in sorted((root / "E4_evoskill").glob("baseline_?")) if d.is_dir()]
    for d in dirs:
        summ = next((d / s for s in SUMMARIES if (d / s).exists()), None)
        row = {"run": str(d.relative_to(root)), "status": "ok"}
        if summ is None or not (d / "best_harness.json").exists():
            row["status"] = "no finished summary"
            yield row
            continue
        s = json.loads(summ.read_text())
        hist = [json.loads(line) for line in (d / "history.jsonl").read_text().splitlines()
                if line.strip()] if (d / "history.jsonl").exists() else []
        accepted = sum(1 for h in hist if h.get("round", 0) > 0 and h.get("accepted"))
        best = json.loads((d / "best_harness.json").read_text())
        row.update(
            harness_path=str(d / "best_harness.json"),
            initial_val_accuracy=s.get("initial_val_accuracy"),
            best_val_accuracy=s.get("best_val_accuracy"),
            accepted_edits=accepted,
            n_rules=len(best.get("rules") or []),
        )
        row["gain"] = (row["best_val_accuracy"] or 0) - (row["initial_val_accuracy"] or 0)
        if accepted == 0:
            row["status"] = "no accepted edit"
        elif row["n_rules"] == 0:
            row["status"] = "no rules to ablate"
        yield row


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default="results/qwen3-14b/harness_study")
    ap.add_argument("--out", default="results/qwen3-14b/harness_study/E12_ablation/best_optimized")
    args = ap.parse_args(argv)
    root, out = Path(args.root), Path(args.out)
    rows = list(candidates(root))
    ok = [r for r in rows if r["status"] == "ok"]
    ok.sort(key=lambda r: (-(r["best_val_accuracy"] or 0), -r["gain"], r["n_rules"]))
    out.mkdir(parents=True, exist_ok=True)
    payload = {
        "rule": "max best_val_accuracy, then max val gain, then fewer rules; "
                "only runs with >=1 accepted edit and >=1 rule; validation only",
        "selected": ok[0] if ok else None,
        "candidates": rows,
    }
    (out / "SELECTED.json").write_text(json.dumps(payload, indent=2) + "\n")
    if not ok:
        print("no optimized harness qualifies; see", out / "SELECTED.json")
        return 3
    shutil.copyfile(ok[0]["harness_path"], out / "harness.json")
    print(f"selected {ok[0]['run']} (val {ok[0]['best_val_accuracy']}, "
          f"gain {ok[0]['gain']:+.3f}, {ok[0]['n_rules']} rules) -> {out / 'harness.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
