"""Problem records for the scaling splits (ids + graph characteristics).

The split files (``data/test_*.jsonl``) are git-ignored.  If they are missing
from ``--data-dir`` they are regenerated deterministically with
``graphharness.build_data`` into a cache directory (about 10 s); the generator
is seeded from ``configs/`` so the ids and graphs match the frozen runs (this
was checked against the stored failure ids / node counts of the 4B runs).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from graphharness.characteristics import density_bin

from layout import SPLITS


def size_bin(n: int) -> str:
    """Same bins as scripts/final/e8_regression.py."""
    if n <= 50:
        return "4-50"
    if n <= 300:
        return "100-300"
    if n <= 1000:
        return "500-1000"
    return "2000"


SIZE_ORDER = ["4-50", "100-300", "500-1000", "2000"]


def ensure_splits(data_dir: Path, cache_dir: Path, notes: list[str]) -> Path | None:
    if all((data_dir / f"{s}.jsonl").exists() for s in SPLITS):
        return data_dir
    if all((cache_dir / f"{s}.jsonl").exists() for s in SPLITS):
        notes.append(f"split files missing from {data_dir}; using regenerated copies in {cache_dir}")
        return cache_dir
    cache_dir.mkdir(parents=True, exist_ok=True)
    root = Path(__file__).resolve().parents[3]
    cmd = [sys.executable, "-m", "graphharness.build_data", "--out", str(cache_dir), "--splits", *SPLITS]
    env = dict(__import__("os").environ)
    env["PYTHONPATH"] = str(root / "src") + ((":" + env["PYTHONPATH"]) if env.get("PYTHONPATH") else "")
    try:
        subprocess.run(cmd, check=True, cwd=root, env=env, capture_output=True, text=True, timeout=600)
    except Exception as exc:  # noqa: BLE001
        notes.append(f"could not regenerate split files ({exc}); per-problem analyses limited to runs with scores.jsonl")
        return None
    notes.append(f"split files missing from {data_dir}; regenerated with graphharness.build_data into {cache_dir}")
    return cache_dir


def load_records(data_dir: Path | None) -> tuple[dict[str, list[str]], dict[str, dict]]:
    """Return (split -> ordered ids, id -> characteristics)."""
    split_ids: dict[str, list[str]] = {}
    feats: dict[str, dict] = {}
    if data_dir is None:
        return split_ids, feats
    for split in SPLITS:
        p = data_dir / f"{split}.jsonl"
        if not p.exists():
            continue
        ids = []
        for line in p.read_text().splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            ids.append(rec["id"])
            g = rec.get("graph") or {}
            meta = rec.get("meta") or {}
            n = int(meta.get("n_nodes") or len(g.get("nodes") or []))
            m = int(meta.get("n_edges") if meta.get("n_edges") is not None else len(g.get("edges") or []))
            dens = (2.0 * m / (n * (n - 1))) if n > 1 else 0.0
            feats[rec["id"]] = {"task": rec.get("task"), "split": split, "n_nodes": n,
                                "density": dens, "density_bin": density_bin(dens),
                                "family": meta.get("family", "unknown"), "size_bin": size_bin(n)}
        split_ids[split] = ids
    return split_ids, feats
