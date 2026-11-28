"""Pick and freeze one program per task from a synth.py run.

  labelled runs:        every round's program is scored on the 3 dev splits
                        (val, val_medium, gh3_dev_large); the best mean dev
                        accuracy wins (ties: better train score, then later round).
  statement_only runs:  the round with the best self-test score wins (no labels
                        used). For SEEN tasks the dev accuracy of every round is
                        also computed, for analysis only (never for unseen tasks).

    python scripts/gh3/hda/freeze.py <synth run dir> <frozen programs dir>

Writes <frozen dir>/<task>.py (exact copies of model output, not edited) and
<frozen dir>/selection.json, plus <run dir>/dev_rounds.json.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hda_common as hc  # noqa: E402
from score_programs import score_split  # noqa: E402


def main():
    run, frozen = Path(sys.argv[1]), Path(sys.argv[2])
    cfg = json.loads((run / "config.json").read_text())
    mode = cfg["mode"]
    frozen.mkdir(parents=True, exist_ok=True)
    sel, dev_rounds = {}, {}
    for tdir in sorted(p for p in run.iterdir() if p.is_dir()):
        task = tdir.name
        sp = tdir / "summary.json"
        if not sp.exists():
            continue
        summ = json.loads(sp.read_text())
        rounds = {h["round"]: h for h in summ["rounds"] if h.get("ok")}
        progs = {r: (tdir / f"r{r}.py").read_text() for r in rounds if (tdir / f"r{r}.py").exists()}
        if not progs:
            sel[task] = dict(round=None, reason="no program produced")
            continue
        dev = {}
        if task in hc.SEEN:  # dev data exists only for seen tasks
            for r, src in progs.items():
                dev[r] = {}
                for split in hc.DEV_SPLITS:
                    s, _ = score_split({task: src}, split)
                    bt = s["by_task"][task]
                    dev[r][split] = dict(acc=bt["acc"], n=bt["n"], status=bt["status"],
                                         mean_t=bt["mean_t"], max_t=bt["max_t"])
                dev[r]["mean"] = sum(dev[r][s]["acc"] for s in hc.DEV_SPLITS) / 3
            dev_rounds[task] = dev
        if mode == "labelled":
            best = max(progs, key=lambda r: (round(dev[r]["mean"], 6), rounds[r]["score"], r))
            why = "best mean dev accuracy"
        else:
            best = max(progs, key=lambda r: (rounds[r]["score"], r))
            why = "best self-test score (no labels)"
        shutil.copyfile(tdir / f"r{best}.py", frozen / f"{task}.py")
        sel[task] = dict(round=best, reason=why, synth_score=rounds[best]["score"],
                         dev=dev.get(best), oracle_dev_best_round=(max(dev, key=lambda r: (dev[r]["mean"], r))
                                                                   if dev else None))
        print(task, "->", best, why, {k: round(v["acc"], 3) for k, v in (dev.get(best) or {}).items()
                                       if isinstance(v, dict)})
    (frozen / "selection.json").write_text(json.dumps(dict(run=str(run), mode=mode, model=cfg["model"],
                                                           thinking=cfg["thinking"], tasks=sel), indent=2))
    (run / "dev_rounds.json").write_text(json.dumps(dev_rounds, indent=2))


if __name__ == "__main__":
    main()
