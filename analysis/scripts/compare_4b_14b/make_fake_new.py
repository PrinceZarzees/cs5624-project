#!/usr/bin/env python3
"""Build a symlink tree that arranges the frozen 4B results in the 14B layout.

Used to test run_all.py end to end before any 14B result exists:

    python analysis/scripts/compare_4b_14b/make_fake_new.py --out /tmp/fake14b [--rotate-harnesses]
    PYTHONPATH=src python analysis/scripts/compare_4b_14b/run_all.py --new /tmp/fake14b --out /tmp/cmp

Target layout (experiments/final layout with rep1 inside):
  E1_heldout/<h>/rep<r>/
  E2_repeats/<h>/rep<r>/<split>/
  E2_tool_access/rep<r>/<cond>/<split>/
  E3_optimizers/<opt>_<start>/ and E3_optimizers/eval_<opt>_<start>/<split>/
  E4_evoskill/<start>/
  E12_ablation/baseline_b_v2/<split>/{ablation_summary.json,full/,no_rule_XX/}
  E11_notools_longctx/<cond>/test_large/

``--rotate-harnesses`` maps fake baseline_a <- real baseline_b_v2, baseline_b <-
baseline_a, baseline_b_v2 <- baseline_b (scaling and held-out only) so the
comparison has non-zero, paired differences to exercise every table/figure.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
H = ["baseline_a", "baseline_b", "baseline_b_v2"]
SPLITS = ["test_small", "test_medium", "test_large", "test_stress"]
ROT = {"baseline_a": "baseline_b_v2", "baseline_b": "baseline_a", "baseline_b_v2": "baseline_b"}


def link(src: Path, dst: Path):
    if not src.exists():
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_symlink() or dst.exists():
        dst.unlink()
    os.symlink(src.resolve(), dst)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--rotate-harnesses", action="store_true")
    a = ap.parse_args(argv)
    out = Path(a.out)
    F = ROOT / "experiments/final"
    for h in H:
        srch = ROT[h] if a.rotate_harnesses else h
        for split in SPLITS:
            link(ROOT / f"experiments/qwen3_4b_scaling_full/scaling/{srch}/{split}", out / f"E2_repeats/{h}/rep1/{split}")
            for rep in (2, 3):
                link(F / f"E2_repeats/{srch}/rep{rep}/{split}", out / f"E2_repeats/{h}/rep{rep}/{split}")
        for rep in (1, 2, 3):
            link(F / f"E1_heldout/{srch}/rep{rep}", out / f"E1_heldout/{h}/rep{rep}")
    for cond in ["baseline_a_tools", "baseline_a_text", "baseline_b_v2_tools", "baseline_b_v2_text"]:
        for split in SPLITS[:3]:
            link(ROOT / f"experiments/review_tool_access/runs/{cond}/{split}", out / f"E2_tool_access/rep1/{cond}/{split}")
            for rep in (2, 3):
                link(F / f"E2_tool_access/rep{rep}/{cond}/{split}", out / f"E2_tool_access/rep{rep}/{cond}/{split}")
    for cond in ["baseline_a_text", "baseline_b_v2_text"]:
        link(F / f"E11_notools_longctx/{cond}/test_large", out / f"E11_notools_longctx/{cond}/test_large")
    for d in (F / "E3_optimizers").iterdir():
        if d.is_dir() and not d.name.endswith("_run1"):
            link(d, out / "E3_optimizers" / d.name)
    link(F / "E4_evoskill/baseline_b", out / "E4_evoskill/baseline_b")
    for split, src in [("val", "qwen3_4b_ablation_val"), ("test_large", "qwen3_4b_ablation_full"),
                       ("test_stress", "qwen3_4b_ablation_stress")]:
        if split != "val":  # LAYOUT.md: E12_ablation/<label>/<split>/ (large, stress only)
            link(ROOT / f"experiments/{src}/ablation", out / f"E12_ablation/baseline_b_v2/{split}")
    print(f"fake new-model tree at {out}")


if __name__ == "__main__":
    main()
