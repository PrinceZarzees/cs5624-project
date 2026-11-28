#!/usr/bin/env python3
"""C7/E21b: per-component decomposition on disconnected large graphs, without any oracle.

For each problem of an additive task on a disconnected graph, the graph is split into
connected components, each component is solved by one model call with the chosen harness,
and the answers are combined by a fixed rule that never looks at the ground truth:
  max_clique            -> the largest returned node set that is a clique in G
  max_independent_set   -> union of returned sets (each restricted to its component)
  min_vertex_cover      -> union of returned sets (each restricted to its component)
  connected_components  -> one node per component (decomposition itself gives this away;
                           reported separately, not counted as a decomposition gain)
If a component call fails or returns nothing, the combiner uses what it has (an empty piece);
there is no fallback chosen by checking correctness. The combined answer is then scored once
by the unchanged scorer. The earlier `router.run_decomposed` used exact solutions to repair
wrong components (`--repair-components`) or checked `correct` before combining; both read the
ground truth and are not used here.

    python scripts/bk/e21_decomp.py --harness <json|name> --split disconnected120 \
        --data-dir data_final --out <dir> --workers 32 --model ... --base-url ...
"""
import argparse, json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import networkx as nx

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from graphharness.cli_common import harness_from_arg            # noqa: E402
from graphharness.data_loader import load_split, to_graph       # noqa: E402
from graphharness.evaluate_answer import score_response         # noqa: E402
from graphharness.models import OpenAIModel                     # noqa: E402
from graphharness.router import _subrecord, _run_one            # noqa: E402

ADDITIVE = {"max_clique", "max_independent_set", "min_vertex_cover", "connected_components"}


def combine(task, G, comps, pieces):
    if task == "max_clique":
        best = []
        for nodes in pieces:
            nodes = [v for v in nodes if v in G]
            if all(G.has_edge(a, b) for i, a in enumerate(nodes) for b in nodes[i + 1:]) and len(nodes) > len(best):
                best = nodes
        return best
    if task in {"max_independent_set", "min_vertex_cover"}:
        out = []
        for comp, nodes in zip(comps, pieces):
            out.extend(v for v in nodes if v in comp)
        return out
    return [next(iter(c)) for c in comps]       # connected_components


def solve(record, harness, model, max_steps):
    G = to_graph(record)
    comps = [set(c) for c in nx.connected_components(G)]
    pieces, calls, tokens = [], 0, 0
    for i, comp in enumerate(comps):
        sub = _subrecord(record, G.subgraph(comp).copy(), f"c{i}")
        agent, sc = _run_one(harness, model, sub, max_steps)
        calls += 1
        tokens += getattr(agent, "total_tokens", 0) if agent else 0
        pieces.append(list(sc.get("answer_nodes") or []))
    final = combine(record["task"], G, comps, pieces)
    resp = "<answer>[" + ", ".join(str(v) for v in final) + "]</answer>"
    s = score_response(record, resp)
    s.update(id=record["id"], task=record["task"], n_components=len(comps), component_calls=calls,
             tokens=tokens, mode="decomposed", reveals="answer" if record["task"] == "connected_components" else "none")
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--harness", required=True); ap.add_argument("--split", default="disconnected120")
    ap.add_argument("--data-dir", default="data_final"); ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=32); ap.add_argument("--max-steps", type=int)
    ap.add_argument("--model", required=True); ap.add_argument("--base-url", required=True)
    ap.add_argument("--max-tokens", type=int, default=768); ap.add_argument("--request-timeout", type=float, default=300)
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    harness = harness_from_arg(a.harness)
    model = OpenAIModel(a.model, a.base_url, max_tokens=a.max_tokens, timeout_s=a.request_timeout)
    recs = [r for r in load_split(a.split, data_dir=a.data_dir) if r["task"] in ADDITIVE]
    done = set()
    sp = out / "scores.jsonl"
    if sp.exists():
        done = {json.loads(l)["id"] for l in sp.read_text().splitlines() if l.strip()}
    todo = [r for r in recs if r["id"] not in done]
    with ThreadPoolExecutor(a.workers) as ex, open(sp, "a") as f:
        for s in ex.map(lambda r: solve(r, harness, model, a.max_steps or harness.max_steps), todo):
            f.write(json.dumps(s, default=str) + "\n"); f.flush()
    rows = [json.loads(l) for l in sp.read_text().splitlines() if l.strip()]
    by = {}
    for r in rows:
        by.setdefault(r["task"], []).append(bool(r.get("correct")))
    summ = {"n": len(rows), "accuracy": sum(bool(r.get("correct")) for r in rows) / max(1, len(rows)),
            "by_task": {t: sum(v) / len(v) for t, v in by.items()}, "harness": a.harness, "split": a.split}
    (out / "summary.json").write_text(json.dumps(summ, indent=2))
    print(json.dumps(summ))


if __name__ == "__main__":
    main()
