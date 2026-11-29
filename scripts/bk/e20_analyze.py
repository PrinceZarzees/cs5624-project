#!/usr/bin/env python3
"""C6/E20 analysis: how well do cheap proxies rank candidate harnesses by large-graph accuracy?

    python scripts/bk/e20_analyze.py --labels-only   # writes labels.csv (needed by e20_rubric.py)
    python scripts/bk/e20_analyze.py                 # full table -> results.md / results.csv

Oracle (ground truth) = accuracy of each candidate on `proxy_large` (50 problems, 500-994 nodes).
Proxies, each computed without large-graph rollouts:
  opt_val        validation accuracy the optimizer itself measured (small graphs; medium for valmed runs)
  cheap_small    accuracy on 10 small problems (2/task of val)
  cheap_medium   accuracy on 10 medium problems (2/task of val_medium)
  rubric_zs      zero-shot 7-dimension rubric, LLM judge (Qwen3-14B)
  rubric_evo     SkillLift-style evolved rubric (scored only on held-out folds)
  features       ridge regression on static harness features, grouped CV over optimizer runs
  medium+rubric  mean of the ranks of cheap_medium and rubric_evo
Metrics: Spearman rho (95% bootstrap CI over candidates), pairwise accuracy on pairs whose oracle
accuracies differ by >= 0.04, and top-1 regret = best oracle accuracy minus the oracle accuracy of
the proxy's top pick.
"""
import argparse, csv, json, random, re, sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
D = ROOT / "results/qwen3-14b/harness_study/E20_proxy"


def acc_of(run_dir):
    p = run_dir / "scores.jsonl"
    if not p.exists():
        return None, 0, 0
    rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
    if not rows:
        return None, 0, 0
    tok = 0
    sp = run_dir / "summary.json"
    if sp.exists():
        s = json.load(open(sp)); t = s.get("tokens") or {}
        tok = t.get("total", 0) if isinstance(t, dict) else (t or 0)
    return sum(bool(r.get("correct")) for r in rows) / len(rows), len(rows), tok


def rank(v):
    v = np.asarray(v, float); o = np.argsort(v, kind="mergesort"); r = np.empty(len(v)); r[o] = np.arange(len(v))
    for x in np.unique(v):           # average ties
        m = v == x; r[m] = r[m].mean()
    return r


def spearman(x, y):
    if len(x) < 3: return float("nan")
    a, b = rank(x), rank(y)
    if a.std() == 0 or b.std() == 0: return float("nan")
    return float(np.corrcoef(a, b)[0, 1])


def boot(x, y, B=2000, seed=0):
    rng = np.random.default_rng(seed); n = len(x); x = np.asarray(x); y = np.asarray(y); out = []
    for _ in range(B):
        i = rng.integers(0, n, n); r = spearman(x[i], y[i])
        if r == r: out.append(r)
    return (float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))) if out else (float("nan"),) * 2


def pairwise(x, y, gap=0.04):
    c = t = 0
    for i in range(len(x)):
        for j in range(i + 1, len(x)):
            if abs(y[i] - y[j]) < gap: continue
            t += 1; d = (x[i] - x[j]) * (y[i] - y[j]); c += 1.0 if d > 0 else (0.5 if x[i] == x[j] else 0.0)
    return c / t if t else float("nan")


KEYWORDS = ["heuristic", "exact", "verify", "check", "print", "file", "large", "small", "timeout",
            "max_weight_clique", "bfs", "never", "stop", "edge_list", "adjacen"]


def feats(h):
    txt = (h.get("system_prompt", "") + "\n" + "\n".join(h.get("rules", []))).lower()
    f = [len(h.get("rules", [])), len(txt) / 1000.0, float(h.get("graph_view") == "edge_list"),
         float(h.get("graph_view") in ("adjacency", "adjacency_list")), float(bool(h.get("block_networkx")))]
    f += [txt.count(k) for k in KEYWORDS]
    return f


def ridge_cv(X, y, groups, lam=3.0):
    X = np.asarray(X, float); y = np.asarray(y, float); pred = np.zeros(len(y))
    for g in sorted(set(groups)):
        te = np.array([gg == g for gg in groups]); tr = ~te
        mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-9
        A = np.c_[np.ones(tr.sum()), (X[tr] - mu) / sd]
        w = np.linalg.solve(A.T @ A + lam * np.eye(A.shape[1]), A.T @ y[tr])
        pred[te] = np.c_[np.ones(te.sum()), (X[te] - mu) / sd] @ w
    return pred


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--labels-only", action="store_true"); a = ap.parse_args()
    pool = list(csv.DictReader(open(D / "pool.csv")))
    lab = []
    for r in pool:
        acc, n, tok = acc_of(D / "runs" / r["cid"] / "proxy_large" / "rep1")
        if acc is not None and n >= 45:
            lab.append(dict(cid=r["cid"], proxy_large_acc=acc, n=n, tokens=tok))
    with open(D / "labels.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["cid", "proxy_large_acc", "n", "tokens"]); w.writeheader(); w.writerows(lab)
    print(f"labels: {len(lab)}/{len(pool)} candidates")
    if a.labels_only:
        return
    L = {r["cid"]: r for r in lab}
    zs = {}
    if (D / "rubric_zeroshot.jsonl").exists():
        for l in open(D / "rubric_zeroshot.jsonl"):
            r = json.loads(l); zs[r["cid"]] = r["score"]
    evo = {}
    if (D / "rubric_evolved.jsonl").exists():
        for l in open(D / "rubric_evolved.jsonl"):
            for t in json.loads(l)["test"]:
                evo[t["cid"]] = t["score"]
    items = []
    for r in pool:
        if r["cid"] not in L: continue
        h = json.load(open(D / "candidates" / f"{r['cid']}.json"))
        cs, _, tcs = acc_of(D / "cheap" / r["cid"] / "val" / "rep1")
        cm, _, tcm = acc_of(D / "cheap" / r["cid"] / "val_medium" / "rep1")
        items.append(dict(cid=r["cid"], run=r["run"], mode=r["mode"], y=float(L[r["cid"]]["proxy_large_acc"]),
                          y_tokens=float(L[r["cid"]]["tokens"] or 0),
                          opt_val=float(r["opt_val_acc"]) if r["opt_val_acc"] not in ("", "None") else None,
                          cheap_small=cs, cheap_medium=cm, cheap_tokens=(tcs or 0) + (tcm or 0),
                          rubric_zs=zs.get(r["cid"]), rubric_evo=evo.get(r["cid"]), f=feats(h)))
    for sub in ("all", "fullnx"):
        S = [it for it in items if sub == "all" or it["mode"] == sub]
        if len(S) >= 5:
            pr = ridge_cv([it["f"] for it in S], [it["y"] for it in S], [it["run"] for it in S])
            for it, p in zip(S, pr): it[f"features_{sub}"] = float(p)
    for it in items:
        it["features"] = it.get("features_fullnx" if it["mode"] == "fullnx" else "features_all", it.get("features_all"))
    proxies = ["opt_val", "cheap_small", "cheap_medium", "rubric_zs", "rubric_evo", "features"]
    rows = []
    for sub in ("all", "fullnx", "py_nolib"):
        S = [it for it in items if sub == "all" or it["mode"] == sub]
        for p in proxies + ["medium+rubric"]:
            if p == "medium+rubric":
                T = [it for it in S if it["cheap_medium"] is not None and it["rubric_evo"] is not None]
                if len(T) < 5: continue
                x = list((rank([t["cheap_medium"] for t in T]) + rank([t["rubric_evo"] for t in T])) / 2)
            else:
                T = [it for it in S if it.get(p) is not None]
                if len(T) < 5: continue
                x = [t[p] for t in T]
            y = [t["y"] for t in T]
            lo, hi = boot(x, y)
            top = int(np.argmax(x))
            rows.append(dict(subset=sub, proxy=p, n=len(T), spearman=round(spearman(x, y), 3),
                             ci_lo=round(lo, 3), ci_hi=round(hi, 3), pairwise=round(pairwise(x, y), 3),
                             top1_regret=round(max(y) - y[top], 3)))
    with open(D / "results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    full_tok = np.mean([it["y_tokens"] for it in items if it["y_tokens"]]) if items else 0
    cheap_tok = np.mean([it["cheap_tokens"] for it in items if it["cheap_tokens"]]) if items else 0
    cost = json.load(open(D / "rubric_cost.json")) if (D / "rubric_cost.json").exists() else {}
    md = ["# C6/E20: cheap proxies for large-graph accuracy (Qwen3-14B)", "",
          f"Candidates with an oracle label: {len(items)} (fullnx {sum(i['mode']=='fullnx' for i in items)}, "
          f"py_nolib {sum(i['mode']=='py_nolib' for i in items)}). Oracle = accuracy on proxy_large (50 problems).", "",
          "| subset | proxy | n | Spearman rho [95% CI] | pairwise acc | top-1 regret |", "|---|---|---:|---|---:|---:|"]
    for r in rows:
        md.append(f"| {r['subset']} | {r['proxy']} | {r['n']} | {r['spearman']} [{r['ci_lo']}, {r['ci_hi']}] | {r['pairwise']} | {r['top1_regret']} |")
    md += ["", "Cost per candidate (mean tokens): full large-graph rollout "
           f"{full_tok:,.0f}; 20-problem cheap rollouts {cheap_tok:,.0f}; rubric judging (all calls, all folds) "
           f"{cost.get('prompt_tokens', 0) + cost.get('completion_tokens', 0):,} tokens in total "
           f"({cost.get('judge_calls', 0)} judge + {cost.get('proposer_calls', 0)} proposer calls)."]
    (D / "results.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
