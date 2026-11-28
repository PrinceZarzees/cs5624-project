"""Discover and load run outputs for one model from one or more result roots.

A *model source* is a label (e.g. ``4B``) plus a list of root directories.  Each
root is searched with the path patterns below; a pattern that does not match
simply yields nothing, so the same pattern list serves the legacy 4B layout
(rep1 outside ``experiments/final``) and the 14B layout (everything under
``results/qwen3-14b/harness_study`` mirroring ``experiments/final``).

Placeholders: ``{rep}`` matches digits, every other ``{name}`` one path segment.
Fixed fields (e.g. ``rep=1`` for the legacy rep1 trees) are given per pattern.

Per-problem correctness (needed for McNemar and the characteristics analysis)
comes from ``scores.jsonl`` when present.  These files are git-ignored, so for
the frozen 4B results it is reconstructed from ``summary.json``: the runner
stores up to 25 failure ids, and when the number of stored failures equals the
number of incorrect problems and the run covered the whole split, every other
problem id of the split is correct.  Runs where this is not possible are marked
``per_problem=None`` and skipped (with a note) by the paired analyses.
"""
from __future__ import annotations

import glob
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

SPLITS = ["test_small", "test_medium", "test_large", "test_stress"]
HARNESSES = ["baseline_a", "baseline_b", "baseline_b_v2"]

# experiment -> list of (relative pattern, fixed fields)
RUN_PATTERNS: dict[str, list[tuple[str, dict]]] = {
    "scaling": [
        ("E2_repeats/{harness}/rep{rep}/{split}/summary.json", {}),
        ("E2_scaling/{harness}/rep{rep}/{split}/summary.json", {}),
        ("scaling/{harness}/rep{rep}/{split}/summary.json", {}),
        # legacy 4B rep1: experiments/qwen3_4b_scaling_full/scaling/<h>/<split>
        ("scaling/{harness}/{split}/summary.json", {"rep": 1}),
    ],
    "heldout": [
        ("E1_heldout/{harness}/rep{rep}/summary.json", {}),
    ],
    "tools": [
        ("E2_tool_access/rep{rep}/{condition}/{split}/summary.json", {}),
        ("E2_tool_access/{condition}/rep{rep}/{split}/summary.json", {}),
        # legacy 4B rep1: experiments/review_tool_access/runs/<cond>/<split>
        ("runs/{condition}/{split}/summary.json", {"rep": 1}),
    ],
    # 32k-context no-tools runs on the full split (E11)
    "notools_32k": [
        ("E11_notools_longctx/{condition}/{split}/summary.json", {"rep": 1}),
        ("E11_notools_longctx/{condition}/rep{rep}/{split}/summary.json", {}),
    ],
    "opt_eval": [
        ("E3_optimizers/eval_{run}/rep{rep}/{split}/summary.json", {}),
        ("E3_optimizers/eval_{run}/{split}/summary.json", {"rep": 1}),
        ("E4_evoskill/eval_{run}/rep{rep}/{split}/summary.json", {}),
        ("E4_evoskill/eval_{run}/{split}/summary.json", {"rep": 1}),
    ],
}

OPT_SUMMARY_NAMES = ("optimization_summary.json", "gepa_summary.json",
                     "meta_summary.json", "evoskill_summary.json")


def _pattern_to_glob_and_regex(pattern: str):
    names = re.findall(r"\{(\w+)\}", pattern)
    g = re.sub(r"\{\w+\}", "*", pattern)
    rx = re.escape(pattern)
    for name in names:
        piece = r"(?P<%s>\d+)" % name if name == "rep" else r"(?P<%s>[^/]+)" % name
        rx = rx.replace(re.escape("{%s}" % name), piece, 1)
    return g, re.compile("^" + rx + "$")


@dataclass
class Run:
    model: str
    experiment: str
    path: Path
    harness: str
    split: str
    rep: int
    n: int
    accuracy: float
    parsed: float | None = None
    feasible: float | None = None
    errors: int = 0
    tokens_total: float | None = None
    tokens_per_problem: float | None = None
    agent_s_per_problem: float | None = None
    duration_s: float | None = None
    mean_nodes: float | None = None
    condition: str | None = None
    run_name: str | None = None
    by_task: list = field(default_factory=list)
    per_problem: dict | None = None  # id -> bool
    per_problem_source: str = "none"
    summary_model: str | None = None
    attempts: int = 1  # number of job attempts (attempts.log); >1 = resumed, cost numbers partial

    @property
    def agent_error_rate(self) -> float:
        return self.errors / self.n if self.n else 0.0


def _read_scores(path: Path) -> dict[str, bool]:
    out = {}
    for line in path.read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            out[r["id"]] = bool(r.get("correct"))
    return out


def per_problem_from_summary(d: dict, split_ids: dict[str, list[str]] | None):
    """Reconstruct id->correct from the stored failure list, or None."""
    if not split_ids:
        return None
    ids = split_ids.get(d.get("split"))
    n = int(d.get("n") or 0)
    if not ids or n != len(ids):
        return None
    tasks = d.get("tasks")
    if tasks:
        return None
    acc = float(d["overall"]["accuracy"])
    n_wrong = round(n * (1 - acc))
    fails = [f["id"] for f in d.get("failures") or []]
    if len(fails) != n_wrong or len(set(fails)) != len(fails):
        return None
    if not set(fails) <= set(ids):
        return None
    fs = set(fails)
    return {i: (i not in fs) for i in ids}


def load_run(path: Path, model: str, experiment: str, fields: dict,
             split_ids=None) -> Run | None:
    try:
        d = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return None
    o = d.get("overall") or {}
    if "accuracy" not in o:
        return None
    n = int(d.get("n") or o.get("n") or 0)
    tok = d.get("tokens") or {}
    split = fields.get("split") or d.get("split") or "unknown"
    harness = d.get("harness") or fields.get("harness") or "unknown"
    cond = fields.get("condition")
    run = Run(
        model=model, experiment=experiment, path=path.parent,
        harness=harness, split=split, rep=int(fields.get("rep") or 1), n=n,
        accuracy=float(o["accuracy"]), parsed=o.get("parsed"), feasible=o.get("feasible"),
        errors=int(d.get("errors") or 0),
        tokens_total=tok.get("total"),
        tokens_per_problem=tok.get("mean_total_per_problem")
        if tok.get("mean_total_per_problem") is not None
        else (tok["total"] / n if tok.get("total") is not None and n else None),
        agent_s_per_problem=d.get("mean_agent_duration_s"),
        duration_s=d.get("duration_s"), mean_nodes=o.get("mean_nodes"),
        condition=cond, run_name=fields.get("run"), by_task=d.get("by_task") or [],
        summary_model=d.get("model"),
    )
    if experiment == "scaling" and fields.get("harness"):
        run.harness = fields["harness"]
    att = path.parent / "attempts.log"
    if att.exists():
        try:
            run.attempts = max(1, sum(1 for l in att.read_text().splitlines() if re.search(r"\bstart\b", l)))
        except OSError:
            pass
    scores = path.parent / "scores.jsonl"
    if scores.exists():
        try:
            run.per_problem = _read_scores(scores)
            run.per_problem_source = "scores.jsonl"
        except (OSError, json.JSONDecodeError, KeyError):
            run.per_problem = None
    if run.per_problem is None:
        pp = per_problem_from_summary(d, split_ids)
        if pp is not None:
            run.per_problem = pp
            run.per_problem_source = "summary.failures"
    return run


@dataclass
class ModelSource:
    label: str
    roots: list[Path]
    critic: str = ""
    runs: list[Run] = field(default_factory=list)
    optimizers: list[dict] = field(default_factory=list)
    ablations: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    summary_models: list[str] = field(default_factory=list)

    def select(self, experiment: str) -> list[Run]:
        return [r for r in self.runs if r.experiment == experiment]


def discover_runs(src: ModelSource, split_ids=None) -> None:
    seen: dict[tuple, Run] = {}
    for experiment, patterns in RUN_PATTERNS.items():
        for root in src.roots:
            for pattern, fixed in patterns:
                g, rx = _pattern_to_glob_and_regex(pattern)
                for p in sorted(glob.glob(str(root / g))):
                    rel = Path(p).relative_to(root).as_posix()
                    m = rx.match(rel)
                    if not m:
                        continue
                    fields = {**m.groupdict(), **fixed}
                    if experiment in ("tools", "notools_32k") and not re.search(r"_(tools|text)$", fields.get("condition", "")):
                        continue
                    run = load_run(Path(p), src.label, experiment, fields, split_ids)
                    if run is None:
                        continue
                    key = (experiment, run.condition or run.harness, run.run_name, run.split, run.rep)
                    if key in seen:
                        if seen[key].path.resolve() != run.path.resolve():
                            src.notes.append(f"duplicate {experiment} run {key}: kept {seen[key].path}, ignored {run.path}")
                        continue
                    seen[key] = run
                    src.runs.append(run)


# ---------------------------------------------------------------- optimizers

def _opt_label(summary: dict, dirname: str) -> str:
    kind = (summary.get("optimizer") or "").lower()
    if kind == "gepa" or dirname.startswith("gepa"):
        return "GEPA"
    if kind == "meta_harness" or dirname.startswith("meta"):
        return "Meta-Harness"
    if kind == "evoskill" or "evoskill" in dirname.lower():
        return "EvoSkill"
    if summary.get("rrs") or (summary.get("config") or {}).get("rrs") or dirname.startswith("rrsi"):
        return "RRSI-lite"
    return "SkillOpt"


def _history(d: Path, summary: dict) -> list[dict]:
    p = d / "history.jsonl"
    hist = []
    if p.exists():
        hist = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
    if len(summary.get("history") or []) > len(hist):
        hist = summary["history"]
    return hist


def discover_optimizers(src: ModelSource) -> None:
    evals = {}
    for r in src.select("opt_eval"):
        evals.setdefault(r.run_name, []).append(r)
    seen = set()
    for root in src.roots:
        cands = []
        for depth in ("*", "*/*", "*/*/*"):
            for name in OPT_SUMMARY_NAMES:
                cands += glob.glob(str(root / depth / name))
        for sp in sorted(set(cands)):
            d = Path(sp).parent
            if d.resolve() in seen:
                continue
            seen.add(d.resolve())
            try:
                s = json.loads(Path(sp).read_text())
            except (OSError, json.JSONDecodeError):
                continue
            hist = _history(d, s)
            rnds = [h for h in hist if (h.get("round") or 0) >= 1]
            parsed = sum(1 for h in rnds if h.get("proposal") is not None or
                         (h.get("reason") and "no valid candidate" not in h["reason"].lower()
                          and "parse" not in h["reason"].lower()))
            tokens = int(s.get("total_tokens") or sum(int(h.get("tokens") or 0) for h in hist))
            label = _opt_label(s, d.name)
            keys = [d.name] + ([f"evoskill_{d.name}"] if label == "EvoSkill" and not d.name.startswith("evoskill") else [])
            eval_runs = next((evals[k] for k in keys if k in evals), [])
            unchanged = any((r / f"{sub}_{k}" / "UNCHANGED.json").exists()
                            for r in src.roots for sub in ("E3_optimizers/eval", "E4_evoskill/eval") for k in keys)
            src.optimizers.append({
                "model": src.label, "run": d.name, "group": d.parent.name, "path": str(d),
                "optimizer": label, "eval_unchanged": unchanged,
                "start": (s.get("start_harness") or {}).get("name") or "",
                "critic": s.get("critic_model") or (s.get("config") or {}).get("critic_model") or src.critic,
                "rounds": len(rnds), "parsed_proposals": parsed,
                "accepted": sum(1 for h in rnds if h.get("accepted")),
                "init_val": s.get("initial_val_accuracy"),
                "best_val": s.get("best_val_accuracy"),
                "tokens": tokens, "wall_s": float(s.get("duration_s") or 0.0),
                "eval_runs": eval_runs,
            })


# ---------------------------------------------------------------- ablation

def discover_ablations(src: ModelSource, split_ids=None) -> None:
    found = []
    for root in src.roots:
        for depth in ("", "*/", "*/*/", "*/*/*/", "*/*/*/*/"):
            found += glob.glob(str(root / f"{depth}ablation_summary.json"))
    best: dict[str, dict] = {}
    for sp in sorted(set(found)):
        try:
            s = json.loads(Path(sp).read_text())
        except (OSError, json.JSONDecodeError):
            continue
        rows = s.get("rows") or []
        full = next((r for r in rows if r.get("variant") == "full"), None)
        if full is None:
            continue
        n = sum(int(t.get("n") or 0) for t in full.get("by_task") or []) or None
        h = s.get("harness")
        hname = h.get("name") if isinstance(h, dict) else (json.loads(h).get("name") if isinstance(h, str) and h.startswith("{") else h)
        d = Path(sp).parent
        variants = []
        full_pp = _ablation_pp(d / "full", split_ids)
        for r in rows:
            if r.get("variant") == "full":
                continue
            idx = r.get("rule_index")
            vdir = d / (f"no_rule_{int(idx):02d}" if idx is not None else str(r.get("variant")))
            variants.append({"rule_index": idx, "rule": r.get("rule", ""), "accuracy": r.get("accuracy"),
                             "tokens": r.get("tokens"), "per_problem": _ablation_pp(vdir, split_ids)})
        parts = d.as_posix().split("/")
        label = parts[parts.index("E12_ablation") + 1] if "E12_ablation" in parts[:-1] else (hname or "harness")
        entry = {"model": src.label, "path": str(d), "split": s.get("split"), "harness": hname, "label": label,
                 "full_accuracy": s.get("full_accuracy", full.get("accuracy")), "n": n,
                 "full_per_problem": full_pp, "variants": variants}
        key = (label, s.get("split"))
        if key in best:
            if (n or 0) <= (best[key]["n"] or 0):
                src.notes.append(f"ablation on {key}: ignored {d} (n={n}) in favour of {best[key]['path']} (n={best[key]['n']})")
                continue
            src.notes.append(f"ablation on {key}: ignored {best[key]['path']} (n={best[key]['n']}) in favour of {d} (n={n})")
        best[key] = entry
    src.ablations = list(best.values())


def _ablation_pp(d: Path, split_ids):
    p = d / "summary.json"
    if (d / "scores.jsonl").exists():
        try:
            return _read_scores(d / "scores.jsonl")
        except Exception:
            return None
    if not p.exists():
        return None
    try:
        return per_problem_from_summary(json.loads(p.read_text()), split_ids)
    except Exception:
        return None


def load_source(label: str, roots: list[str | Path], critic: str = "", split_ids=None) -> ModelSource:
    src = ModelSource(label=label, roots=[Path(r) for r in roots], critic=critic)
    for r in src.roots:
        if not r.exists():
            src.notes.append(f"root {r} does not exist (skipped)")
    src.roots = [r for r in src.roots if r.exists()]
    discover_runs(src, split_ids)
    discover_optimizers(src)
    discover_ablations(src, split_ids)
    models = sorted({r.summary_model for r in src.runs if r.summary_model})
    src.summary_models = models
    if models:
        src.notes.append(f"model names recorded in summaries: {', '.join(models)}")
    npp = sum(1 for r in src.runs if r.per_problem is not None)
    src.notes.append(f"{len(src.runs)} eval runs found; per-problem correctness available for {npp} "
                     f"({sum(1 for r in src.runs if r.per_problem_source == 'scores.jsonl')} from scores.jsonl, "
                     f"{sum(1 for r in src.runs if r.per_problem_source == 'summary.failures')} reconstructed from summary failures)")
    return src
