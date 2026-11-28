#!/usr/bin/env python3
"""C6/E20: zero-shot and SkillLift-style evolved rubrics for ranking candidate harnesses.

Inputs
  results/qwen3-14b/harness_study/E20_proxy/pool.csv          (from e20_build_pool.py)
  results/qwen3-14b/harness_study/E20_proxy/labels.csv        (oracle: accuracy on proxy_large,
                                                               from e20_analyze.py --labels-only)
Outputs (same dir)
  rubric_zeroshot.jsonl   one judge score per candidate with the fixed 7-dimension rubric
  rubric_evolved.jsonl    per fold: the evolved rubric, train rho per round, test scores
  rubric_cost.json        judge/proposer calls and tokens

Evolved rubric (after SkillLift, arXiv:2609.15396: learn a dense rubric from a sparse oracle
by aligning its *ranking*): group k-fold over optimizer runs, so a test candidate never comes
from a run used to fit the rubric. In each outer round the rubric is scored on a small sample
of training candidates whose oracle accuracy is known (the sparse oracle); the proposer sees
the rubric, the sample and where the rubric's ranking disagrees with the oracle, and rewrites
the rubric. The rewrite is kept only if its Spearman rho on the same sample is higher. The
final rubric then scores the held-out fold with no oracle information.
"""
import argparse, csv, json, random, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from graphharness.models import OpenAIModel           # noqa: E402
from graphharness.rubric_proxy import RUBRIC, spearman  # noqa: E402

D = ROOT / "results/qwen3-14b/harness_study/E20_proxy"
COST = {"judge_calls": 0, "proposer_calls": 0, "prompt_tokens": 0, "completion_tokens": 0}


def harness_text(h, limit=2500):
    keep = {k: h.get(k) for k in ("system_prompt", "rules", "graph_view", "max_steps", "allow_tools",
                                  "tool_backend", "block_networkx", "answer_file", "size_aware",
                                  "never_empty", "verify_helpers", "context_guard") if k in h}
    s = json.dumps(keep, indent=1)
    return s if len(s) <= limit else s[:limit] + "\n...(truncated)"


def _usage(r):
    COST["prompt_tokens"] += int(r.prompt_tokens or 0)
    COST["completion_tokens"] += int(r.completion_tokens or 0)


def judge(model, rubric, h):
    COST["judge_calls"] += 1
    r = model.chat([{"role": "system", "content": rubric},
                    {"role": "user", "content": "## Candidate harness\n```json\n" + harness_text(h)
                     + "\n```\nReturn only the JSON."}], temperature=0.0, max_tokens=600)
    _usage(r)
    m = re.search(r'"overall"\s*:\s*([0-9]+(?:\.[0-9]+)?)', r.text)
    return float(m.group(1)) if m else None


def score_all(model, rubric, items, workers=16):
    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(lambda it: judge(model, rubric, it["h"]), items))


PROPOSE = """You maintain a rubric that an LLM judge uses to score graph-reasoning harnesses
(system prompt + rules + flags for an agent with a Python sandbox) BEFORE running them.
The goal: the judge's "overall" score must RANK harnesses the same way as their measured
accuracy on unseen LARGE graphs (500-1000 nodes). You get the current rubric, a sample of
harnesses with their measured large-graph accuracy (the oracle) and the judge's current scores,
and the pairs the rubric ranks wrongly.

Rewrite the rubric so the ranking improves. Rules:
- Describe general properties of harnesses (algorithms, scalability, output handling, verification,
  graph view, tool use, failure modes on big graphs). Never quote or name a specific candidate.
- Keep it under 450 words. Keep the output contract: the judge must return only JSON
  {"scores": {...}, "overall": 0-100, "reason": "..."}.
Return the new rubric text only, between <rubric> and </rubric>."""


def propose(model, rubric, sample, scores):
    COST["proposer_calls"] += 1
    rows = sorted(zip(sample, scores), key=lambda t: -t[0]["y"])
    lines = [f"- [{i}] oracle={it['y']:.2f} judge={s}  harness={harness_text(it['h'], 700)}"
             for i, (it, s) in enumerate(rows)]
    wrong = []
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            (a, sa), (b, sb) = rows[i], rows[j]
            if a["y"] - b["y"] >= 0.04 and sa is not None and sb is not None and sa <= sb:
                wrong.append(f"[{i}] (oracle {a['y']:.2f}) should outrank [{j}] (oracle {b['y']:.2f}) but judge {sa} <= {sb}")
    msg = ("## Current rubric\n" + rubric + "\n\n## Sample (sorted by oracle accuracy)\n" + "\n".join(lines)
           + "\n\n## Wrongly ranked pairs\n" + ("\n".join(wrong[:25]) or "(none)"))
    r = model.chat([{"role": "system", "content": PROPOSE}, {"role": "user", "content": msg}],
                   temperature=0.7, max_tokens=1500)
    _usage(r)
    m = re.search(r"<rubric>(.*?)</rubric>", r.text, re.DOTALL)
    return m.group(1).strip() if m else None


def rho(scores, items):
    pairs = [(s, it["y"]) for s, it in zip(scores, items) if s is not None]
    return spearman([p[0] for p in pairs], [p[1] for p in pairs]) if len(pairs) >= 3 else float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True); ap.add_argument("--base-url", required=True)
    ap.add_argument("--folds", type=int, default=4); ap.add_argument("--rounds", type=int, default=5)
    ap.add_argument("--sample", type=int, default=16, help="oracle-labelled candidates per outer round")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    model = OpenAIModel(a.model, a.base_url, max_tokens=1500, timeout_s=300)
    labels = {r["cid"]: float(r["proxy_large_acc"]) for r in csv.DictReader(open(D / "labels.csv"))}
    pool = [r for r in csv.DictReader(open(D / "pool.csv")) if r["cid"] in labels]
    items = [dict(cid=r["cid"], run=r["run"], mode=r["mode"], y=labels[r["cid"]],
                  h=json.load(open(D / "candidates" / f"{r['cid']}.json"))) for r in pool]
    t0 = time.time()
    # zero-shot rubric on every candidate
    zs = score_all(model, RUBRIC, items)
    with open(D / "rubric_zeroshot.jsonl", "w") as f:
        for it, s in zip(items, zs):
            f.write(json.dumps({"cid": it["cid"], "score": s}) + "\n")
    print(f"zero-shot rho (all) = {rho(zs, items):.3f}", flush=True)
    # group k-fold over runs
    runs = sorted({it["run"] for it in items})
    rng = random.Random(a.seed); rng.shuffle(runs)
    fold_of = {r: i % a.folds for i, r in enumerate(runs)}
    out = open(D / "rubric_evolved.jsonl", "w")
    for k in range(a.folds):
        train = [it for it in items if fold_of[it["run"]] != k]
        test = [it for it in items if fold_of[it["run"]] == k]
        rubric, hist, used = RUBRIC, [], set()
        for rd in range(a.rounds):
            sample = rng.sample(train, min(a.sample, len(train)))
            used |= {it["cid"] for it in sample}
            cur = score_all(model, rubric, sample); r_cur = rho(cur, sample)
            new = propose(model, rubric, sample, cur)
            if not new:
                hist.append({"round": rd, "rho_cur": r_cur, "accepted": False, "note": "no rubric"}); continue
            nxt = score_all(model, new, sample); r_new = rho(nxt, sample)
            acc = (r_new == r_new) and (r_cur != r_cur or r_new > r_cur)
            hist.append({"round": rd, "rho_cur": r_cur, "rho_new": r_new, "accepted": bool(acc)})
            if acc: rubric = new
            print(f"fold {k} round {rd}: rho {r_cur:.3f} -> {r_new:.3f} {'ACCEPT' if acc else 'reject'}", flush=True)
        ts = score_all(model, rubric, test)
        out.write(json.dumps({"fold": k, "test_runs": sorted({it['run'] for it in test}),
                              "oracle_labels_used": len(used), "history": hist, "rubric": rubric,
                              "test": [{"cid": it["cid"], "score": s} for it, s in zip(test, ts)],
                              "test_rho_evolved": rho(ts, test),
                              "test_rho_zeroshot": rho([zs[items.index(it)] for it in test], test)}) + "\n")
        out.flush()
        print(f"fold {k}: test rho evolved={rho(ts, test):.3f}", flush=True)
    COST["wall_s"] = round(time.time() - t0, 1)
    (D / "rubric_cost.json").write_text(json.dumps(COST, indent=2))


if __name__ == "__main__":
    main()
