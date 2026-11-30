#!/usr/bin/env python3
"""C7/E21 analysis: specialist harnesses + routers on large graphs, and decomposition.

Routing picks one library harness per problem from cheap features, so a routed run's accuracy
is computed from the per-problem results each library harness already has on the same split and
repeat (no extra model calls; same model, same problems). Routers are fitted on dev splits only
(val, val_medium, gh3_dev_large) and evaluated on test_large30 / test_stress30, 3 repeats:

  best_single   the library harness with the best dev accuracy (one harness for everything)
  rule          task == max_clique -> spec_clique; sparse/tree-like graph -> spec_sparse; else spec_dense
  rule+general  as `rule`, but the general best harness for classes whose specialist lost on dev
  learned       per (task, class) cell, the harness with the best dev accuracy in that cell
  oracle        per problem, any harness that got it right (upper bound, not a method)

Decomposition (E21b): global vs per-component, from E21_router/decomp.
"""
import json, sys
from collections import defaultdict
from pathlib import Path

import networkx as nx
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from graphharness.data_loader import to_graph  # noqa: E402

H = ROOT / "results/qwen3-14b/harness_study"
DEV = ["val", "val_medium", "gh3_dev_large"]
TEST = ["test_large30", "test_stress30"]
SPEC = {"spec_sparse", "spec_dense", "spec_clique", "spec_sparse_valmed", "spec_dense_valmed", "spec_clique_valmed"}


def dev_dir(h, s):
    if h.startswith("baseline_c_scale"):
        return H / "E19_scale_dev" / h / s / "rep1"
    name = "best_harness" if h == "rrsi_baseline_a_valmed" else h
    return H / "E21_router/dev" / name / s / "rep1"


def test_dir(h, s, r):
    if h == "baseline_c_scale":
        return H / f"E16_scale/rep{r}/{h}/{s}"
    if h in SPEC:
        return H / f"E21_router/test/{h}/{s}/rep{r}"
    return H / f"E18_big_splits/rep{r}/{h}/{s}"


LIB = ["baseline_a", "baseline_b", "baseline_b_v2", "baseline_c_scale", "rrsi_baseline_a_valmed",
       "spec_sparse", "spec_dense", "spec_clique", "spec_sparse_valmed", "spec_dense_valmed", "spec_clique_valmed"]


def load(d):
    p = d / "scores.jsonl"
    if not p.exists():
        return None
    return {r["id"]: bool(r.get("correct")) for r in map(json.loads, p.read_text().splitlines()) if r}


_cls = {}


def gclass(split, rid, rec_index):
    key = (split, rid)
    if key not in _cls:
        r = rec_index[key]; G = to_graph(r); n = G.number_of_nodes()
        _cls[key] = "sparse" if (nx.is_forest(G) or 2 * G.number_of_edges() / max(n, 1) < 2.5) else "dense"
    return _cls[key]


def records(split):
    d = "data/gh3" if split.startswith("gh3_") else "data"
    return [json.loads(l) for l in open(ROOT / d / f"{split}.jsonl")]


def main():
    idx = {}
    for s in DEV + TEST:
        for r in records(s):
            idx[(s, r["id"])] = r
    dev = {h: {} for h in LIB}
    for h in LIB:
        for s in DEV:
            x = load(dev_dir(h, s))
            if x: dev[h].update({(s, k): v for k, v in x.items()})
    lib = [h for h in LIB if dev[h]]
    print("library with dev results:", lib)
    cell = lambda s, rid: (idx[(s, rid)]["task"], gclass(s, rid, idx))
    # dev accuracy per harness overall and per (task, class) cell
    overall = {h: np.mean(list(dev[h].values())) for h in lib}
    best_single = max(overall, key=overall.get)
    per_cell = defaultdict(dict)
    for h in lib:
        acc = defaultdict(list)
        for (s, rid), v in dev[h].items():
            acc[cell(s, rid)].append(v)
        for c, v in acc.items():
            per_cell[c][h] = np.mean(v)
    learned = {c: max(v, key=v.get) for c, v in per_cell.items()}

    def rule(t, c, suf=""):
        if t == "max_clique": return "spec_clique" + suf
        if suf == "_valmed":
            # the sparse/dense valmed optimizers accepted 0 edits, so their best harness IS the
            # start harness baseline_a (checked: best_harness.json name == baseline_a)
            return "baseline_a"
        return ("spec_sparse" if c == "sparse" else "spec_dense") + suf

    def rule_gen(t, c):
        h = rule(t, c)
        return h if per_cell.get((t, c), {}).get(h, -1) >= per_cell.get((t, c), {}).get(best_single, 0) else best_single

    out = ["# C7/E21: specialists + routers (Qwen3-14B)", "",
           f"Dev accuracy (val + val_medium + gh3_dev_large): " +
           ", ".join(f"{h} {100*overall[h]:.1f}" for h in sorted(overall, key=overall.get, reverse=True)),
           f"Best single harness on dev: **{best_single}**", "",
           "Learned router (best dev harness per task x class): " +
           "; ".join(f"{t}/{c} -> {h}" for (t, c), h in sorted(learned.items())), "",
           "| split | router | rep1 | rep2 | rep3 | mean |", "|---|---|---:|---:|---:|---:|"]
    for s in TEST:
        res = defaultdict(list)
        for r in (1, 2, 3):
            T = {h: load(test_dir(h, s, r)) for h in lib}
            T = {h: v for h, v in T.items() if v}
            if not T: continue
            ids = sorted(set.intersection(*[set(v) for v in T.values()]))
            for name, pick in [("best_single", lambda t, c: best_single), ("rule", rule),
                               ("rule_valmed", lambda t, c: rule(t, c, "_valmed")),
                               ("rule+general", rule_gen), ("learned", lambda t, c: learned.get((t, c), best_single))]:
                ok = [T.get(pick(*cell(s, i)), T[best_single] if best_single in T else next(iter(T.values()))).get(i, False) for i in ids]
                res[name].append(100 * np.mean(ok))
            res["oracle"].append(100 * np.mean([any(T[h][i] for h in T) for i in ids]))
            for h in T:
                res[f"single:{h}"].append(100 * np.mean([T[h][i] for i in ids]))
        for name, v in res.items():
            cells = [f"{x:.1f}" for x in v] + [""] * (3 - len(v))
            out.append(f"| {s} | {name} | {' | '.join(cells)} | {np.mean(v):.1f} |")
    # decomposition
    D = H / "E21_router/decomp"
    if D.exists():
        out += ["", "## Decomposition on disconnected120 (no ground truth used)", "",
                "| harness | mode | task | rep accuracies | mean |", "|---|---|---|---|---:|"]
        for mode in ("global", "decomposed"):
            for hd in sorted((D / mode).glob("*")):
                by = defaultdict(list)
                for rd in sorted(hd.glob("rep*")):
                    x = [json.loads(l) for l in (rd / "scores.jsonl").read_text().splitlines() if l.strip()] if (rd / "scores.jsonl").exists() else []
                    if not x: continue
                    t_acc = defaultdict(list)
                    for row in x:
                        t = row.get("task") or row["id"].split("/")[0]
                        t_acc[t].append(bool(row.get("correct"))); t_acc["ALL (excl. components)"].append(bool(row.get("correct"))) if t != "connected_components" else None
                    for t, v in t_acc.items(): by[t].append(100 * np.mean(v))
                for t, v in sorted(by.items()):
                    out.append(f"| {hd.name} | {mode} | {t} | {', '.join(f'{a:.1f}' for a in v)} | {np.mean(v):.1f} |")
    (H / "E21_router/RESULTS.md").write_text("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
