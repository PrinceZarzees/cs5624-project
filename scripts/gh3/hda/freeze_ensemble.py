"""Label-free pick across several statement-only runs: for every task take the
program with the best self-test score (self-test cases + large-graph probes,
identical graphs in every run); ties go to the first run listed (within a run, the later round, as in freeze.py).

    python scripts/gh3/hda/freeze_ensemble.py <out programs dir> <run dir> [<run dir> ...]
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path


def main():
    out = Path(sys.argv[1])
    runs = [Path(p) for p in sys.argv[2:]]
    out.mkdir(parents=True, exist_ok=True)
    picks = {}
    tasks = sorted({p.name for r in runs for p in r.iterdir() if (p / "summary.json").exists()})
    for t in tasks:
        best = None
        for r in runs:
            sp = r / t / "summary.json"
            if not sp.exists():
                continue
            s = json.loads(sp.read_text())
            ok = [h for h in s["rounds"] if h.get("ok")]
            if not ok:
                continue
            h = max(ok, key=lambda h: (h["score"], h["round"]))  # same rule as freeze.py
            if best is None or h["score"] > best[0]:
                best = (h["score"], r, h["round"])
        if best:
            shutil.copyfile(best[1] / t / f"r{best[2]}.py", out / f"{t}.py")
            picks[t] = dict(run=str(best[1]), round=best[2], synth_score=best[0])
            print(t, "->", best[1].name, "r%d" % best[2], best[0])
    (out / "selection.json").write_text(json.dumps(dict(mode="statement_only_ensemble",
                                                        runs=[str(r) for r in runs], tasks=picks), indent=2))


if __name__ == "__main__":
    main()
