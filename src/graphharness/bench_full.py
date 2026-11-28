"""Build runner-ready FULL GraphArena / GraphQA test files (no sampling).

Input: the Phase-1 converted files (old schema: ``task_id``, ``graph_id``,
``task_type``, prompt text in ``question``, graphs in a separate
``graphs_*.jsonl``):

    data/tasks_grapharena_easy.jsonl, data/tasks_grapharena_hard.jsonl,
    data/graphs_grapharena.jsonl,
    data/tasks_graphqa_test.jsonl  (graphs are parsed from the prompt text)

Output (the schema ``data_loader.load_split`` / ``evaluate_answer.score_response``
expect), one file per benchmark so the runner can use ``--data-dir data/bench
--split <name>``:

    data/bench/grapharena_easy.jsonl, grapharena_hard.jsonl, graphqa_test.jsonl,
    data/bench/manifest.json  (counts per task, excluded rows with reasons, sha256)

Conversion reuses the existing adapters, so the records are identical in form
to ``grapharena_adapter`` / ``graphqa_adapter`` output:

* GraphArena: the graph is rebuilt with the original entity/person names
  (``metadata.node_names``) and passed to ``grapharena_adapter.convert_problem``
  (nodes are names, exact ground truth recomputed with NetworkX). The query
  endpoints of Distance problems are read from the original prompt and checked
  against the stored GraphArena path. No pickle is loaded.
* GraphQA: each original prompt goes through ``graphqa_adapter.convert_item``
  (edge list and query parsed from the text, ground truth recomputed).

Every converted row is cross-checked against the benchmark's own answer
(GraphArena ``exact_answer``; GraphQA's yes/no or length). A row is EXCLUDED,
and listed with its reason in the manifest, if it cannot be scored
unambiguously: GraphArena graphs where two nodes share a name (adapter rule),
unparseable prompts, or a recomputed answer that disagrees with the source.

    python -m graphharness.bench_full [--data-dir data] [--out data/bench]
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import networkx as nx

from .data_loader import DEFAULT_DATA_DIR, load_jsonl, save_jsonl
from .grapharena_adapter import convert_problem
from .graphqa_adapter import convert_item

BENCHES = {
    "grapharena_easy": ("grapharena", "tasks_grapharena_easy.jsonl"),
    "grapharena_hard": ("grapharena", "tasks_grapharena_hard.jsonl"),
    "graphqa_test": ("graphqa", "tasks_graphqa_test.jsonl"),
}
GA_TASK = {"shortest_path": "Distance", "connected_components": "Connected"}
GQA_TASK = {"shortest_path": "shortest_path", "cycle_detection": "cycle_check",
            "reachability": "reachability"}
_GA_SP_QUERY = re.compile(r"shortest path between ([^\n]+) in this network")


def _meta(row: dict) -> dict:
    m = row.get("metadata") or {}
    return ast.literal_eval(m) if isinstance(m, str) else m


def convert_grapharena_row(row: dict, graphs: dict, index: int) -> tuple[dict | None, str]:
    """Return (record, "") or (None, reason)."""
    meta = _meta(row)
    task_type = row["task_type"]
    if task_type not in GA_TASK:
        return None, f"task type {task_type} not supported"
    g = graphs[row["graph_id"]]
    names = {int(k): v for k, v in meta["node_names"].items()}
    G0 = nx.Graph()
    G0.add_nodes_from((v, {"name": names[v]}) for v in g["nodes"])
    G0.add_edges_from(tuple(e) for e in g["edges"])
    problem = {"graph": G0, "id": row["task_id"], "exact_answer": row["answer"],
               "problem_text": row["question"]}
    if task_type == "shortest_path":
        m = _GA_SP_QUERY.findall(row["question"])
        if not m:
            return None, "could not find the query endpoints in the prompt"
        by_name = defaultdict(list)
        for v, name in names.items():
            by_name[name].append(v)
        # "<A> and <B>": names may contain " and " themselves, so try every split
        parts = m[-1].split(" and ")
        splits = [(" and ".join(parts[:k]), " and ".join(parts[k:])) for k in range(1, len(parts))]
        splits = [(a, b) for a, b in splits
                  if len(by_name.get(a, [])) == 1 and len(by_name.get(b, [])) == 1]
        if len(splits) != 1:
            return None, "query endpoint names missing, not unique or ambiguous"
        src, tgt = splits[0]
        problem["source"], problem["target"] = by_name[src][0], by_name[tgt][0]
        path = meta.get("path") or []
        if path and (path[0], path[-1]) != (problem["source"], problem["target"]):
            return None, "prompt endpoints disagree with the stored GraphArena path"
    difficulty = meta.get("difficulty", "")
    rec = convert_problem(problem, GA_TASK[task_type], difficulty, index)
    if rec is None:
        return None, "two nodes share a name (answers would be ambiguous)"
    truth = rec["answer"]["length"] if task_type == "shortest_path" else rec["answer"]["count"]
    if truth != int(row["answer"]):
        return None, f"recomputed answer {truth} != GraphArena exact_answer {row['answer']}"
    rec["meta"]["phase1_task_id"] = row["task_id"]
    rec["meta"]["grapharena_difficulty"] = difficulty
    return rec, ""


def _gqa_bool(raw: str) -> bool | None:
    low = str(raw).strip().lower()
    if low.startswith("yes") or low.startswith("true"):
        return True
    if low.startswith("no") or low.startswith("false"):
        return False
    return None


def convert_graphqa_row(row: dict, index: int) -> tuple[dict | None, str]:
    meta = _meta(row)
    task_type = row["task_type"]
    if task_type not in GQA_TASK:
        return None, f"task type {task_type} not supported"
    raw = meta.get("raw_answer", row["answer"])
    item = {"question": row["question"], "answer": raw, "algorithm": meta.get("algorithm")}
    try:
        rec = convert_item(item, GQA_TASK[task_type], "test", index)
    except (ValueError, AttributeError, KeyError) as exc:
        return None, f"could not parse prompt: {exc}"
    a = rec["answer"]
    if task_type == "shortest_path":
        if "no path" in str(raw).lower():
            want = -1
        else:
            nums = re.findall(r"-?\d+", str(raw))
            want = int(nums[0]) if nums else None
        if want is None or a["length"] != want:
            return None, f"recomputed length {a['length']} != GraphQA answer {raw!r}"
        # GraphQA asks some pairs with no path (truth: empty list). Say how to
        # answer that for EVERY GraphQA shortest-path row, so the prompt does not
        # leak which rows have no path.
        rec["question"] += " If there is no path between them, answer with an empty list: []."
    else:
        want = _gqa_bool(raw)
        got = a["reachable"] if task_type == "reachability" else a["has_cycle"]
        if want is None or got != want:
            return None, f"recomputed {got} != GraphQA answer {raw!r}"
    rec["meta"]["phase1_task_id"] = row["task_id"]
    return rec, ""


def _reason_key(e: dict) -> str:
    """Group exclusion reasons: numbers and quoted answers replaced by #."""
    return f"{e['task']}: " + re.sub(r"-?[0-9]+|'[^']*'", "#", e["reason"])


def build(data_dir: Path, out_dir: Path) -> dict:
    data_dir, out_dir = Path(data_dir), Path(out_dir)
    graphs = None
    manifest = {"source_files": {}, "files": {}}
    for bench, (kind, fname) in BENCHES.items():
        rows = load_jsonl(data_dir / fname)
        manifest["source_files"][bench] = fname
        if kind == "grapharena" and graphs is None:
            graphs = {g["graph_id"]: g for g in load_jsonl(data_dir / "graphs_grapharena.jsonl")}
        records, excluded = [], []
        idx = Counter()
        for row in rows:
            i = idx[row["task_type"]]
            idx[row["task_type"]] += 1
            if kind == "grapharena":
                rec, why = convert_grapharena_row(row, graphs, i)
            else:
                rec, why = convert_graphqa_row(row, i)
            if rec is None:
                excluded.append({"task_id": row["task_id"], "task": row["task_type"], "reason": why})
                continue
            rec["split"] = bench
            rec["id"] = f"{rec['task']}/{bench}/{i:05d}"
            records.append(rec)
        path = out_dir / f"{bench}.jsonl"
        save_jsonl(records, path)
        sizes = [r["meta"]["n_nodes"] for r in records]
        manifest["files"][path.name] = {
            "source_rows": len(rows),
            "source_per_task": dict(Counter(r["task_type"] for r in rows)),
            "count": len(records),
            "per_task": dict(Counter(r["task"] for r in records)),
            "excluded": len(excluded),
            "excluded_per_reason": dict(Counter(_reason_key(e) for e in excluded)),
            "excluded_rows": excluded,
            "min_nodes": min(sizes), "max_nodes": max(sizes),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        print(f"{bench:<16} {len(records):>5}/{len(rows)} kept, {len(excluded)} excluded, "
              f"per task {dict(Counter(r['task'] for r in records))} -> {path}")
        for reason, c in manifest["files"][path.name]["excluded_per_reason"].items():
            print(f"    excluded {c:>4}  {reason}")
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-dir", default=str(DEFAULT_DATA_DIR), help="folder with the Phase-1 files")
    ap.add_argument("--out", default=str(DEFAULT_DATA_DIR / "bench"))
    args = ap.parse_args(argv)
    build(Path(args.data_dir), Path(args.out))


if __name__ == "__main__":
    main()
