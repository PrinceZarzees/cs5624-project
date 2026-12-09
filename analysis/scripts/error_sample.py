#!/usr/bin/env python3
"""Sample 100 failed problems for the manual error analysis and pre-label them.

Usage (from the repo root):
    python3 analysis/scripts/error_sample.py            # writes analysis/error_analysis/
    python3 analysis/scripts/error_sample.py --seed 7   # a different sample

What it does
1. Collects every failed problem (correct == false) from the run folders listed in
   POOLS below. Most pools are Qwen3-14B runs that saved full agent trajectories
   (results/**/trajectories/*.json; these folders are gitignored but on disk).
   Harness A and B (14B) and all Qwen3-32B runs saved no trajectories; for those we
   only have the final answer and the scorer's note, so they are "prediction-only"
   pools and failures with no answer at all are left out of them (nothing to read).
2. Draws a stratified sample with a fixed seed: a fixed number of rows per pool
   (harness group), spread over graph sizes with large and 2,000-node graphs
   oversampled, and round-robin over the 5 main tasks (reachability is excluded so
   the sample matches the 5-task tables in the report). At most one row per
   (pool, problem), so repeats of the same problem are not double counted.
3. Pre-labels every row with a heuristic error category (auto_category) and an
   evidence string, so the annotators can confirm or change it quickly.
4. Shuffles the rows and assigns annotators in blocks of 25:
   Zarzees, Samin, Noman, Bikash.

Outputs (analysis/error_analysis/):
    annotation_sheet.csv      the 100 rows to annotate
    population_auto.csv       auto-labels for ALL trajectory-backed failures in the
                              pools (context for the sample; not human-checked)
    pool_stats.json           pool sizes and how many failures each pool had
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import random
import re
from collections import Counter, defaultdict

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
HS = "results/qwen3-14b/harness_study"
OUT_DIR = "analysis/error_analysis"

MAIN_TASKS = ["shortest_path", "connected_components", "cycle_detection", "diameter", "max_clique"]
ANNOTATORS = ["Zarzees", "Samin", "Noman", "Bikash"]

CATEGORIES = {
    "a": "long-output handling: answer cut off while retyping, or copied wrongly / partly from long tool output",
    "b": "tool timeout / slow algorithm",
    "c": "valid but not optimal (heuristic or suboptimal answer)",
    "d": "invalid answer (broken path, open cycle, non-clique, ...)",
    "e": "wrong or nonexistent node ids",
    "f": "empty / no answer",
    "g": "wrong algorithm, buggy own code, or misread task",
    "h": "context overflow",
    "i": "format / parse error",
    "j": "other (incl. harness helper bug)",
}

# size class of each split
SIZE = {
    "test_small": "small", "test_small_fresh": "small",
    "test_medium": "medium",
    "test_large": "large", "test_large30": "large",
    "test_stress": "stress", "test_stress30": "stress",
}
SIZE_WEIGHTS = {"small": 0.15, "medium": 0.15, "large": 0.30, "stress": 0.40}

# ---------------------------------------------------------------------------
# Pools: (pool key, model, harness label, list of glob patterns for run dirs,
#         target rows, trajectory-backed?)
# A run dir is a folder that contains scores.jsonl.
# ---------------------------------------------------------------------------
E3 = f"{HS}/E3_optimizers"
POOLS = [
    # --- Qwen3-14B, trajectory-backed -------------------------------------
    ("bv2", "qwen3-14b", "B v2",
     [f"{HS}/E12_ablation/baseline_b_v2/test_large/full",
      f"{HS}/E12_ablation/baseline_b_v2/test_stress/full"], 12, True),
    ("s_fixed", "qwen3-14b", "S",
     [f"{HS}/E16c_verify_fix2/rep*/baseline_c_scale/test_*"], 0, True),  # no main-task failures
    ("s_prefix", "qwen3-14b", "S (pre-fix helpers)",
     [f"{HS}/E16_scale/rep*/baseline_c_scale/test_*",
      f"{HS}/E16b_verify_fix/rep*/baseline_c_scale/test_*"], 12, True),
    ("s_nosize", "qwen3-14b", "S without size-aware rules",
     [f"{HS}/E16c_verify_fix2/rep*/baseline_c_scale_no_size_aware/test_*"], 8, True),
    ("opt_med", "qwen3-14b", None,   # label from the folder name
     [f"{E3}/eval_skillopt_baseline_a_valmed/rep*/test_*",
      f"{E3}/eval_gepa_baseline_a_valmed/rep*/test_*",
      f"{E3}/eval_rrsi_baseline_a_valmed/rep*/test_*"], 18, True),
    ("opt_small", "qwen3-14b", None,
     [f"{E3}/eval_skillopt_baseline_a/rep*/test_*",
      f"{E3}/eval_skillopt_baseline_b/rep*/test_*",
      f"{E3}/eval_gepa_baseline_b/rep*/test_*",
      f"{E3}/eval_rrsi_baseline_b/rep*/test_*",
      f"{E3}/eval_meta_baseline_a/rep*/test_*",
      f"{E3}/eval_skillopt_baseline_a_py_nolib/rep*/test_*"], 20, True),
    # --- Qwen3-14B, prediction-only (no trajectories were saved) ----------
    ("ab_pred", "qwen3-14b", None,
     [f"{HS}/E18_big_splits/rep*/baseline_a/test_*",
      f"{HS}/E18_big_splits/rep*/baseline_b/test_*",
      f"{HS}/E2_repeats/baseline_a/rep*/test_small",
      f"{HS}/E2_repeats/baseline_a/rep*/test_medium",
      f"{HS}/E2_repeats/baseline_b/rep*/test_small",
      f"{HS}/E2_repeats/baseline_b/rep*/test_medium"], 10, False),
    # --- Qwen3-32B, prediction-only ---------------------------------------
    ("q32", "qwen3-32b", None,
     ["results/qwen3-32b/scaling/*/test_*/rep*"], 10, False),
    # --- Gemma-4-12B, trajectory-backed -----------------------------------
    ("gemma", "gemma-4-12b", None,
     ["results/gemma-4-12b/gh3_crossmodel/runs/baseline_a_py_nolib/test_*/rep*",
      "results/gemma-4-12b/gh3_crossmodel/runs/ref_fullnx_c_scale/test_*/rep*",
      "results/gemma-4-12b/gh3_crossmodel/runs/a_so_big6_val_r20_s1/test_*/rep*",
      "results/gemma-4-12b/gh3_crossmodel/runs/gemma_opt_so_big6_s2/test_*/rep*"], 10, True),
]

FOLDER_LABEL = {
    "eval_skillopt_baseline_a_valmed": "SkillOpt (A, medium val)",
    "eval_gepa_baseline_a_valmed": "GEPA (A, medium val)",
    "eval_rrsi_baseline_a_valmed": "RRSI (A, medium val)",
    "eval_skillopt_baseline_a": "SkillOpt (A, small val)",
    "eval_skillopt_baseline_b": "SkillOpt (B, small val)",
    "eval_gepa_baseline_b": "GEPA (B, small val)",
    "eval_rrsi_baseline_b": "RRSI (B, small val)",
    "eval_meta_baseline_a": "Meta-Harness (A, small val)",
    "eval_skillopt_baseline_a_py_nolib": "SkillOpt (A no-lib, small val; edge-list view)",
    "baseline_a": "A", "baseline_b": "B", "baseline_b_v2": "B v2",
    "baseline_c_scale": "S (pre-fix helpers)",
    "baseline_c_scale_no_verify": "S without check helpers",
    "rrsi_baseline_a_valmed": "RRSI (A, medium val)",
    "baseline_a_py_nolib": "A (no library)",
    "ref_fullnx_c_scale": "S",
    "a_so_big6_val_r20_s1": "SkillOpt (A no-lib), tuned on Qwen",
    "gemma_opt_so_big6_s2": "SkillOpt (A no-lib), tuned on Gemma",
}


def harness_label(pool_label, run_dir):
    if pool_label:
        return pool_label
    for part in run_dir.split("/"):
        if part in FOLDER_LABEL:
            return FOLDER_LABEL[part]
    return "?"


def split_of(run_dir):
    for part in run_dir.split("/"):
        if part in SIZE:
            return part
    return None


def rep_of(run_dir):
    m = re.search(r"/rep(\d)", run_dir)
    return int(m.group(1)) if m else 1


# ---------------------------------------------------------------------------
# Gold answers
# ---------------------------------------------------------------------------
_GOLD: dict[str, dict] = {}


def gold_file(split):
    if split == "test_small_fresh":
        return os.path.join(REPO, "data_final/test_small_fresh.jsonl")
    return os.path.join(REPO, f"data/{split}.jsonl")


def load_gold(split):
    if split in _GOLD:
        return _GOLD[split]
    out = {}
    with open(gold_file(split)) as f:
        for line in f:
            r = json.loads(line)
            out[r["id"]] = {"answer": r["answer"], "meta": r.get("meta", {}),
                            "params": r.get("params", {})}
    _GOLD[split] = out
    return out


def gold_summary(task, g):
    a, m = g["answer"], g["meta"]
    fam = m.get("family", "?")
    base = f"n={m.get('n_nodes')}, m={m.get('n_edges')}, {fam}"
    if task == "shortest_path":
        return f"shortest path length {a.get('length')} ({base})"
    if task == "connected_components":
        return f"{a.get('count')} components ({base})"
    if task == "cycle_detection":
        cyc = a.get("cycle") or []
        return (f"has cycle (example length {len(cyc)}) ({base})" if a.get("has_cycle")
                else f"no cycle ({base})")
    if task == "diameter":
        return f"diameter {a.get('diameter')} ({base})"
    if task == "max_clique":
        return f"max clique size {a.get('size')} ({base})"
    return f"{a} ({base})"


# ---------------------------------------------------------------------------
# Heuristic pre-labeling
# ---------------------------------------------------------------------------
SUBOPT = re.compile(r"clique of size \d+, maximum is \d+|distance \d+, diameter is \d+|"
                    r"path has \d+ edges, shortest is \d+|gave \d+ components, graph has \d+")
INVALID = re.compile(r"no edge between|not connected, not a clique|path repeats a node|"
                     r"same component|a cycle needs at least|no edge from the last node|"
                     r"end nodes are only|answer repeats a node|does not start/end")
HEURISTIC_CODE = re.compile(r"approximation|greedy|heuristic|large_clique|"
                            r"random\.shuffle|if all\(G\.has_edge", re.I)


def _one_line(s, n=160):
    s = re.sub(r"\s+", " ", s or "").strip()
    return s[:n] + ("..." if len(s) > n else "")


def traj_features(t):
    steps = t.get("steps", [])
    code_steps = [s for s in steps if s.get("action") == "code"]
    timeouts = sum(1 for s in steps if s.get("timed_out"))
    timeout_code = [s.get("code") or "" for s in steps if s.get("timed_out")]
    stdout_cut = any(s.get("truncated") for s in steps)
    cut_answer = any(
        s.get("action") == "none" and "<answer>" in (s.get("response") or "")
        and "</answer>" not in (s.get("response") or "")
        for s in steps)
    if "<answer>" in (t.get("response") or "") and "</answer>" not in (t.get("response") or ""):
        cut_answer = True
    native_call = any("call:run_python" in (s.get("response") or "") for s in steps)
    stderr_last = ""
    for s in reversed(code_steps):
        if (s.get("stderr") or "").strip():
            stderr_last = (s["stderr"].strip().splitlines() or [""])[-1]
            break
    all_code = "\n".join(s.get("code") or "" for s in code_steps)
    last_failed = bool(code_steps) and not code_steps[-1].get("ok")
    useless_output = bool(code_steps) and all(
        (s.get("stdout") or "").strip() in ("", "None", "[]") for s in code_steps)
    max_stdout = max([len(s.get("stdout") or "") for s in code_steps] or [0])
    last_code = code_steps[-1].get("code", "") if code_steps else ""
    meta = t.get("meta") or {}
    overflow = (t.get("stopped_reason") == "context_overflow" or meta.get("context_overflow")
                or meta.get("context_overflow_mid_run"))
    return dict(n_steps=len(steps), n_code=len(code_steps), timeouts=timeouts,
                timeout_code=timeout_code, max_stdout=max_stdout,
                last_failed=last_failed, useless_output=useless_output,
                native_call=native_call,
                stdout_cut=stdout_cut, cut_answer=cut_answer, stderr_last=stderr_last,
                all_code=all_code, last_code=last_code, overflow=bool(overflow),
                stopped=t.get("stopped_reason", ""))


SLOW_CODE = re.compile(r"all_pairs|find_cliques|approximation|clique\.max_clique|max_weight_clique|enumerate_all_cliques|"
                       r"combinations|permutations|simple_cycles|while |"
                       r"for [^\n]*:\n[ \t]+for |for [^\n]*:\n[ \t]+[^\n]*shortest_path")


def timeout_kind(feat, n_nodes):
    """'slow' if a timed-out step ran code that is plausibly too slow for this graph;
    'sandbox' if it was a fast call (e.g. one nx.shortest_path on a 50-node graph).
    Each sandbox step starts a fresh Python process and imports NetworkX inside the
    30 s wall clock, so under heavy parallel load a fast call can still time out."""
    n = int(n_nodes or 0)
    for code in feat.get("timeout_code", []):
        if n >= 500 and SLOW_CODE.search(code):
            return "slow"
    return "sandbox"


def categorize(task, score, feat, harness, has_traj, view, n_nodes=0):
    """Return (category letter, short reason)."""
    note = score.get("note") or ""
    nopred = note in ("no prediction", "context_overflow")
    empty = note == "empty answer"
    if note == "context_overflow":
        return "h", "context overflow (scorer note)"
    if not has_traj:
        if nopred and view not in ("summary", None):
            return "h", f"no answer and no trajectory; prompt used the full '{view}' graph view"
        if feat is None:
            feat = {}
    if feat.get("overflow"):
        return "h", "context overflow during the run"
    if has_traj and feat.get("n_code", 0) == 0 and not feat.get("cut_answer"):
        return "g", "never ran code (wrote it in the reply or guessed), then answered"
    if note.startswith("unknown node(s)"):
        toks = re.findall(r"'([^']*)'", note)
        if toks and [x.strip() for x in toks][:3] == ["1", "2", "3"]:
            if feat.get("timeouts"):
                return "b", (f"{feat['timeouts']} timeout(s) [{timeout_kind(feat, n_nodes)}], "
                             "then the placeholder answer [1, 2, 3]")
            return "e", "answered the placeholder [1, 2, 3] (not real node ids)"
        if toks and all(re.fullmatch(r"-?\d+", x.strip()) for x in toks):
            return "e", "answer names node ids that are not in the graph"
        if any(x.strip().startswith("(") for x in toks):
            return "i", "answer lists edges (tuples) instead of node ids"
        if feat.get("timeouts"):
            return "b", (f"{feat['timeouts']} timeout(s) [{timeout_kind(feat, n_nodes)}], "
                         "then a non-node answer (words / booleans)")
        return "i", "answer list holds words / booleans / letters instead of node ids"
    if note.startswith("no [ ... ] answer found"):
        return "i", "no list inside the answer tags"
    if feat.get("native_call"):
        return "i", "wrote a native tool-call (call:run_python{...}) instead of a code block; it never ran"
    if feat.get("cut_answer"):
        return "a", "a reply started <answer>[... and was cut before </answer>"
    code = feat.get("all_code", "")
    if "S (pre-fix" in harness and (
            re.search(r"==\s*['\"]VALID", code) or "unhashable" in feat.get("stderr_last", "")):
        return "j", "check-helper bug in the pre-fix S (VALID/ok mismatch or check_clique crash)"
    if nopred or empty:
        if feat.get("timeouts"):
            return "b", f"{feat['timeouts']} tool timeout(s) [{timeout_kind(feat, n_nodes)}], then no answer"
        if has_traj and feat.get("n_code", 0) == 0:
            return "f", "gave up without running code"
        if has_traj and (feat.get("last_failed") or feat.get("useless_output")):
            return "g", "own code kept failing (errors / printed nothing useful), then no answer"
        return "f", "no answer / empty answer"
    if note.startswith("said no cycle"):
        if feat.get("timeouts"):
            return "b", f"timed out [{timeout_kind(feat, n_nodes)}], then answered 'no cycle'"
        return "g", "answered 'no cycle' on a graph that has one"
    pred_len = len(score.get("answer_nodes") or [])
    preview = re.findall(r"\[:\s*(\d+)\s*\]", code)
    if (SUBOPT.search(note) or INVALID.search(note)) and pred_len and \
            str(pred_len) in preview:
        return "a", f"answered with a printed preview ([:{pred_len}]) instead of the full list"
    if SUBOPT.search(note):
        if task == "max_clique" and HEURISTIC_CODE.search(feat.get("last_code", "")):
            return "c", ("heuristic / greedy clique" +
                         (f" after {feat['timeouts']} timeout(s)" if feat.get("timeouts") else ""))
        if (not has_traj and task == "connected_components" and pred_len in (5, 10)):
            return "a", f"gave exactly {pred_len} of the components (likely a printed preview; no trajectory)"
        if task == "connected_components" and feat.get("max_stdout", 0) > 4000:
            return "a", "representatives mis-copied from a long printed component list"
        if feat.get("timeouts"):
            return "b", (f"{feat['timeouts']} timeout(s) [{timeout_kind(feat, n_nodes)}], "
                         "then a fallback answer that is not optimal")
        if task == "connected_components" and feat.get("stdout_cut"):
            return "a", "component list copied from cut tool output"
        if task == "connected_components":
            return "g", "wrong number of components"
        if task == "diameter":
            return "g", "path between the wrong end points (e.g. center->periphery or an arbitrary start)"
        if task == "shortest_path":
            return "g", "a longer path than the shortest (own search code)"
        if has_traj and feat.get("n_code", 0) == 0:
            return "g", "answered without running code"
        return "c", "valid but not optimal"
    if INVALID.search(note):
        if feat.get("timeouts"):
            return "b", (f"{feat['timeouts']} timeout(s) [{timeout_kind(feat, n_nodes)}], "
                         "then a made-up / invalid answer")
        if has_traj and feat.get("n_code", 0) == 0:
            return "g", "answered without running code (invalid answer)"
        return "d", "answer fails the validity check"
    return "j", "unclassified"


def evidence(score, feat, g_nodes_len):
    parts = [f"note: {score.get('note') or '-'}"]
    pred = score.get("answer_nodes")
    if pred is not None:
        parts.append(f"answer {len(pred)} nodes vs gold {g_nodes_len}")
    if feat:
        parts.append(f"steps {feat['n_steps']} ({feat['n_code']} code), stop={feat['stopped']}")
        if feat["timeouts"]:
            parts.append(f"timeouts {feat['timeouts']}")
        if feat["stdout_cut"]:
            parts.append("tool output cut at 16KB")
        if feat["stderr_last"]:
            parts.append(f"stderr: {_one_line(feat['stderr_last'], 100)}")
        if feat["last_code"]:
            parts.append(f"last code: {_one_line(feat['last_code'], 160)}")
    else:
        parts.append("no trajectory saved (prediction-only)")
    return " | ".join(parts)


def gold_nodes_len(task, g):
    a = g["answer"]
    for k in ("path", "cycle", "clique", "representatives"):
        if k in a and isinstance(a[k], list):
            return len(a[k])
    return "-"


def pred_summary(score, response):
    nodes = score.get("answer_nodes")
    if nodes is not None:
        head = ", ".join(str(x) for x in nodes[:6])
        return f"{len(nodes)} nodes: [{head}{', ...' if len(nodes) > 6 else ''}]"
    if response:
        return "raw: " + _one_line(response, 80)
    return "(no answer)"


# ---------------------------------------------------------------------------
# Collect failures
# ---------------------------------------------------------------------------
def run_dirs(patterns):
    out = []
    for p in patterns:
        for d in sorted(glob.glob(os.path.join(REPO, p))):
            if os.path.isfile(os.path.join(d, "scores.jsonl")) and split_of(d):
                out.append(d)
    return out


def view_of(run_dir):
    try:
        c = json.load(open(os.path.join(run_dir, "run_config.json")))
        return c.get("harness_config", {}).get("graph_view")
    except Exception:
        return None


def collect(pool):
    key, model, label, patterns, target, has_traj = pool
    fails = []
    for d in run_dirs(patterns):
        rel = os.path.relpath(d, REPO)
        split = split_of(rel)
        harness = harness_label(label, rel)
        view = view_of(d)
        preds = {}
        pf = os.path.join(d, "predictions.jsonl")
        if os.path.exists(pf):
            for line in open(pf):
                try:
                    r = json.loads(line)
                    preds[r["id"]] = r.get("response", "")
                except Exception:
                    pass
        gold = load_gold(split)
        for line in open(os.path.join(d, "scores.jsonl")):
            s = json.loads(line)
            if s.get("correct") or s.get("task") not in MAIN_TASKS:
                continue
            tpath = os.path.join(d, "trajectories", s["id"].replace("/", "__") + ".json")
            t = json.load(open(tpath)) if os.path.exists(tpath) else None
            note = s.get("note") or ""
            if not has_traj and note in ("no prediction",) and view in ("summary", None):
                continue   # nothing to read for these
            if has_traj and t is None and not (note == "no prediction" and view not in ("summary", None)):
                continue   # trajectory not saved for this rep
            feat = traj_features(t) if t else None
            g = gold.get(s["id"])
            if g is None:
                continue
            n_nodes = s.get("n_nodes") or g["meta"].get("n_nodes")
            cat, why = categorize(s["task"], s, feat or {}, harness, t is not None, view, n_nodes)
            fails.append(dict(
                pool=key, model=model, harness=harness, split=split, size=SIZE[split],
                n_nodes=s.get("n_nodes") or g["meta"].get("n_nodes"), task=s["task"],
                problem_id=s["id"], rep=rep_of(rel), run_dir=rel,
                gold_summary=gold_summary(s["task"], g),
                pred_summary=pred_summary(s, preds.get(s["id"]) or (t or {}).get("response")),
                auto_category=cat, auto_reason=why,
                evidence=f"[{why}] " + evidence(s, feat, gold_nodes_len(s["task"], g)),
                trajectory_path=os.path.relpath(tpath, REPO) if t else "",
            ))
    return fails


def stratified(fails, target, rng):
    """Pick `target` rows: sizes by SIZE_WEIGHTS (re-spread if short), tasks round-robin,
    one row per problem."""
    by_size = defaultdict(list)
    for f in fails:
        by_size[f["size"]].append(f)
    # allocate per size
    avail = {s: len({f["problem_id"] for f in by_size[s]}) for s in SIZE_WEIGHTS}
    alloc = {s: 0 for s in SIZE_WEIGHTS}
    left = target
    while left > 0:
        open_sizes = [s for s in SIZE_WEIGHTS if alloc[s] < avail[s]]
        if not open_sizes:
            break
        tot = sum(SIZE_WEIGHTS[s] for s in open_sizes)
        # give one row to the size furthest below its share
        s = max(open_sizes, key=lambda s: SIZE_WEIGHTS[s] / tot * target - alloc[s])
        alloc[s] += 1
        left -= 1
    # Within a size class: round-robin over harnesses (so one harness with many
    # failures does not fill the pool), and inside each harness round-robin over tasks.
    picked = []
    seen = set()
    task_turn = defaultdict(int)          # per harness: whose task is next
    for s, n in alloc.items():
        rows = by_size[s][:]
        rng.shuffle(rows)
        cells = defaultdict(list)          # (harness, task) -> rows
        for r in rows:
            cells[(r["harness"], r["task"])].append(r)
        harnesses = sorted({h for h, _ in cells})
        rng.shuffle(harnesses)
        got = 0
        while got < n and any(cells.values()):
            progressed = False
            for h in harnesses:
                if got >= n:
                    break
                tasks = [t for t in MAIN_TASKS if cells.get((h, t))]
                if not tasks:
                    continue
                t = tasks[task_turn[h] % len(tasks)]
                task_turn[h] += 1
                while cells[(h, t)]:
                    r = cells[(h, t)].pop()
                    if r["problem_id"] in seen:
                        continue
                    seen.add(r["problem_id"])
                    picked.append(r)
                    got += 1
                    progressed = True
                    break
            if not progressed and not any(cells.values()):
                break
    return picked


def timeout_stats(out):
    """Timeout rates over ALL problems (right and wrong) in the trajectory-backed
    Qwen3-14B pools: how often a tool call hits the 30 s limit, and how often the
    timed-out code was a fast call (sandbox start-up) rather than a slow algorithm."""
    agg = defaultdict(Counter)
    for pool in POOLS:
        key, model, label, patterns, target, has_traj = pool
        if model != "qwen3-14b" or not has_traj:
            continue
        for d in run_dirs(patterns):
            tdir = os.path.join(d, "trajectories")
            if not os.path.isdir(tdir):
                continue
            size = SIZE[split_of(os.path.relpath(d, REPO))]
            scores = {}
            for line in open(os.path.join(d, "scores.jsonl")):
                r = json.loads(line)
                scores[r["id"]] = r
            for fn in os.listdir(tdir):
                t = json.load(open(os.path.join(tdir, fn)))
                sc = scores.get(t["id"])
                if sc is None or sc.get("task") not in MAIN_TASKS:
                    continue
                f = traj_features(t)
                c = agg[size]
                c["problems"] += 1
                c["code_steps"] += f["n_code"]
                c["timed_out_steps"] += f["timeouts"]
                wrong = not sc.get("correct")
                c["wrong"] += wrong
                if f["timeouts"]:
                    kind = timeout_kind(f, sc.get("n_nodes") or 0)
                    c["problems_with_timeout"] += 1
                    c[f"problems_with_{kind}_timeout"] += 1
                    if wrong:
                        c["wrong_with_timeout"] += 1
                        c[f"wrong_with_{kind}_timeout"] += 1
                    if f["timeout_code"] and t["steps"] and t["steps"][0].get("timed_out"):
                        c["first_step_timeout"] += 1
    cols = ["size", "problems", "wrong", "code_steps", "timed_out_steps", "pct_steps_timed_out",
            "problems_with_timeout", "problems_with_sandbox_timeout", "problems_with_slow_timeout",
            "first_step_timeout", "wrong_with_timeout", "wrong_with_sandbox_timeout",
            "pct_wrong_with_sandbox_timeout"]
    with open(os.path.join(out, "timeout_stats.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for size in ["small", "medium", "large", "stress"]:
            c = agg[size]
            row = {k: c.get(k, 0) for k in cols if k not in ("size",)}
            row["size"] = size
            row["pct_steps_timed_out"] = round(100 * c["timed_out_steps"] / max(c["code_steps"], 1), 1)
            row["pct_wrong_with_sandbox_timeout"] = round(
                100 * c["wrong_with_sandbox_timeout"] / max(c["wrong"], 1), 1)
            w.writerow(row)
            print(row)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=5624)
    ap.add_argument("--out", default=OUT_DIR)
    ap.add_argument("--force", action="store_true",
                    help="overwrite an annotation sheet that already has team labels")
    ap.add_argument("--timeout-stats", action="store_true",
                    help="also write timeout_stats.csv (reads every trajectory; slower)")
    args = ap.parse_args()
    rng = random.Random(args.seed)
    out = os.path.join(REPO, args.out)
    os.makedirs(out, exist_ok=True)

    sample, population, stats = [], [], {}
    for pool in POOLS:
        fails = collect(pool)
        fails.sort(key=lambda r: (r["run_dir"], r["problem_id"]))
        pick = stratified(fails, pool[4], rng)
        sample += pick
        if pool[5]:
            population += fails
        stats[pool[0]] = dict(model=pool[1], target=pool[4], failures=len(fails),
                              picked=len(pick),
                              by_size=dict(Counter(f["size"] for f in pick)),
                              by_task=dict(Counter(f["task"] for f in pick)))

    rng.shuffle(sample)

    sheet = os.path.join(out, "annotation_sheet.csv")
    if os.path.exists(sheet) and not args.force:
        # do not overwrite labels the team has already entered
        done = [r for r in csv.DictReader(open(sheet))
                if r.get("human_category") and "claude-check" not in (r.get("notes") or "")]
        if done:
            raise SystemExit(f"{sheet} already has {len(done)} human labels; "
                             "rerun with --force to overwrite it")
    checks_path = os.path.join(out, "claude_checks.json")
    checks = json.load(open(checks_path)) if os.path.exists(checks_path) else {}
    cols = ["id", "annotator", "model", "harness", "split", "n_nodes", "task",
            "gold_summary", "pred_summary", "auto_category", "evidence", "trajectory_path",
            "human_category", "notes", "problem_id", "rep", "run_dir"]
    with open(sheet, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for i, r in enumerate(sample):
            rid = f"E{i + 1:03d}"
            hc, why = checks.get(rid, ["", ""])
            r = dict(r, id=rid, annotator=ANNOTATORS[min(i // 25, 3)],
                     human_category=hc, notes=f"claude-check: {why}" if hc else "")
            w.writerow(r)

    pcols = ["model", "harness", "split", "size", "task", "problem_id", "rep",
             "auto_category", "auto_reason", "run_dir"]
    with open(os.path.join(out, "population_auto.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=pcols, extrasaction="ignore")
        w.writeheader()
        for r in population:
            w.writerow(r)

    stats["_sample"] = dict(n=len(sample), seed=args.seed,
                            auto=dict(Counter(r["auto_category"] for r in sample)),
                            by_size=dict(Counter(r["size"] for r in sample)),
                            by_task=dict(Counter(r["task"] for r in sample)),
                            by_model=dict(Counter(r["model"] for r in sample)))
    json.dump(stats, open(os.path.join(out, "pool_stats.json"), "w"), indent=1)
    if args.timeout_stats:
        timeout_stats(out)
    print(json.dumps(stats["_sample"], indent=1))
    for k, v in stats.items():
        if not k.startswith("_"):
            print(f"{k:10s} failures={v['failures']:5d} picked={v['picked']:3d} {v['by_size']}")


if __name__ == "__main__":
    main()
