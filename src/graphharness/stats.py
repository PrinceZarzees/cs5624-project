"""Small statistics helpers used by the final report."""
from __future__ import annotations
import math
import random
from collections import Counter
from typing import Iterable


def wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n <= 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def bootstrap_ci(values: Iterable[float], B: int = 10000, seed: int = 0) -> tuple[float, float]:
    vals = list(values)
    if not vals:
        return (0.0, 0.0)
    rng = random.Random(seed)
    means = []
    for _ in range(B):
        sample = [vals[rng.randrange(len(vals))] for _ in range(len(vals))]
        means.append(sum(sample) / len(sample))
    means.sort()
    return (means[int(0.025 * B)], means[int(0.975 * B) - 1])


def mcnemar(paired_a: list[bool], paired_b: list[bool]) -> dict:
    if len(paired_a) != len(paired_b):
        raise ValueError("paired vectors must have equal length")
    b = sum(a and not c for a, c in zip(paired_a, paired_b))
    c = sum(not a and c for a, c in zip(paired_a, paired_b))
    n = b + c
    if n == 0:
        p = 1.0
    else:
        # exact two-sided binomial test
        k = min(b, c)
        p = min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n))
    return {"a_only": b, "b_only": c, "p_value": p}


def aggregate_repeats(rows: list[dict]) -> list[dict]:
    """Aggregate long rows by (harness, split) with mean/std/min/max."""
    groups = {}
    for r in rows:
        groups.setdefault((r["harness"], r["split"]), []).append(float(r["accuracy"]))
    out = []
    for (harness, split), vals in sorted(groups.items()):
        mean = sum(vals) / len(vals)
        var = sum((v - mean) ** 2 for v in vals) / len(vals) if len(vals) > 1 else 0.0
        out.append({"harness": harness, "split": split, "repeats": len(vals),
                    "mean": mean, "std": math.sqrt(var), "min": min(vals), "max": max(vals)})
    return out


def holm(pvalues: list[float]) -> list[float]:
    """Holm-Bonferroni adjusted p-values (same order as the input)."""
    m = len(pvalues)
    order = sorted(range(m), key=lambda i: pvalues[i])
    adj = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvalues[i]))
        adj[i] = running
    return adj


def paired_permutation(diffs, n_perm: int = 10000, seed: int = 0) -> float:
    """Two-sided sign-flip permutation test that the mean paired difference is 0.

    diffs: per-problem differences (e.g. mean over repeats of condition A minus condition B).
    Returns (count(|mean*| >= |mean|) + 1) / (n_perm + 1).
    """
    import numpy as np

    d = np.asarray(list(diffs), dtype=float)
    d = d[d != 0]  # zero differences do not change under a sign flip
    if d.size == 0:
        return 1.0
    obs = abs(d.mean())
    rng = np.random.default_rng(seed)
    hits = 0
    done = 0
    while done < n_perm:  # chunks keep memory small
        k = min(2000, n_perm - done)
        signs = rng.choice((-1.0, 1.0), size=(k, d.size))
        hits += int((np.abs((signs * d).mean(axis=1)) >= obs - 1e-12).sum())
        done += k
    return (hits + 1) / (n_perm + 1)
