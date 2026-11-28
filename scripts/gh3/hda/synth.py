"""HDA loop for gh3 (track T5): per task, the LLM writes ONE Python program
from the task statement, gets feedback, revises for a few rounds.

Modes
  labelled        feedback = results on a fixed sample of TRAIN problems
                  (gh3_train_big + gh3_train_medium): pass rate, error/timeout
                  categories, up to 2 small failing cases with the reference answer.
  statement_only  no labelled data at all. The model also writes
                  make_params(...) and a brute-force check(...); the harness runs
                  solve+check on small random graphs it builds itself (generic
                  families, not task data) and reports disagreements.
Both modes also get runtimes on 4 large unlabelled graphs built by the harness
(300-2000 nodes). Dev splits are never shown to the model (see freeze.py).

    python scripts/gh3/hda/synth.py --mode labelled --tasks shortest_path ... \
        --out results/qwen3-14b/gh3/t5_hda/runs/qwen_lab --base-url $BASE_URL --model qwen3-14b
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hda_common as hc  # noqa: E402
from graphharness.tasks import TASKS  # noqa: E402

SYSTEM = """You are an expert Python programmer. You write one self-contained, fast and correct
solver program for a graph problem. The program is frozen after a few revisions and then
run, with no human or model help, on many hidden graphs.

""" + hc.CONTRACT

SELFTEST = """\
There are NO example answers for this task. You must test your own program. In the same
```python block, also define these two helpers (they are used only for testing):

    def make_params(rng, adj, nodes, edge_list):
        # random valid task inputs for this graph, as described in the statement
        # (rng is a random.Random); return None if this graph is not a valid input
    def check(adj, nodes, edge_list, params, answer):
        # return (ok, reason): ok is True iff `answer` is a correct answer
        # (valid, and optimal/exact if the statement asks for it). Decide this
        # independently by brute force / exhaustive search; it is only called on
        # graphs with at most 9 nodes. It must NOT call solve.

The harness runs solve and check on 60 small random graphs (2-9 nodes: random, trees,
paths, cycles, stars, complete, empty, two-component graphs) and reports every case
where check rejects solve's answer, then times solve on large graphs (300-2000 nodes).
"""

FORMAT = """Reply format: at most 5 short sentences of plan, then the COMPLETE program in ONE
```python block. Nothing after the code block."""


# --------------------------------------------------------------------------
# LLM client
# --------------------------------------------------------------------------

class Client:
    def __init__(self, model, base_url, thinking, max_tokens, temperature, timeout=3600):
        from openai import OpenAI
        self.c = OpenAI(base_url=base_url, api_key=os.environ.get("GRAPH_HARNESS_API_KEY", "EMPTY"),
                        timeout=timeout, max_retries=2)
        self.model, self.thinking, self.max_tokens, self.temperature = model, thinking, max_tokens, temperature

    def chat(self, messages, seed=0):
        extra = {"chat_template_kwargs": {"enable_thinking": bool(self.thinking)}}
        if self.thinking:
            extra.update(top_k=20)
        r = self.c.chat.completions.create(
            model=self.model, messages=messages, temperature=self.temperature,
            top_p=0.95 if self.thinking else 1.0, max_tokens=self.max_tokens,
            seed=seed, extra_body=extra)
        m = r.choices[0].message
        text = m.content or ""
        thought = getattr(m, "reasoning_content", None) or getattr(m, "reasoning", None) or ""
        if "<channel|>" in text:  # Gemma-4 thought channel
            thought2, text = text.rsplit("<channel|>", 1)
            thought = thought or thought2.replace("<|channel>", "")
        if "</think>" in text:
            thought2, text = text.split("</think>", 1)
            thought = thought or thought2.replace("<think>", "")
        elif "<think>" in text:  # cut off while thinking
            thought, text = text.replace("<think>", ""), ""
        u = r.usage
        return dict(text=text.strip(), thinking=thought.strip(), finish=r.choices[0].finish_reason,
                    prompt_tokens=getattr(u, "prompt_tokens", 0) or 0,
                    completion_tokens=getattr(u, "completion_tokens", 0) or 0)


def extract_program(text: str) -> str | None:
    blocks = re.findall(r"```(?:python|py)?[ \t]*\n(.*?)```", text, flags=re.S)
    blocks = [b for b in blocks if "def solve" in b]
    return blocks[-1].strip() + "\n" if blocks else None


# --------------------------------------------------------------------------
# evaluation pieces
# --------------------------------------------------------------------------

def train_sample(task: str, n_small: int, n_medium: int, seed: int) -> list[dict]:
    rng = random.Random(f"t5:{task}:{seed}")
    small = hc.load_records("gh3_train_big", [task])
    med = hc.load_records("gh3_train_medium", [task])
    return rng.sample(small, min(n_small, len(small))) + rng.sample(med, min(n_medium, len(med)))


def _fmt_answer_ok(kind: str, text: str) -> bool:
    t = (text or "").strip()
    if kind == "nodes":
        return t.startswith("[") and t.endswith("]")
    if kind == "number":
        return re.fullmatch(r"-?\d+", t) is not None
    if kind == "boolean":
        return t in ("yes", "no")
    return bool(t)


PROBE_BODY_SO = """
import random as _hr
_hphase = "make_params"
_hp = _hns["make_params"](_hr.Random(_HSEED), *_hcopy()[:3])
if _hp is None:
    _hout = {"skip": True}
else:
    params = _hp
    _hphase = "solve"
    _ht0 = _ht.perf_counter()
    _hres = _hns["solve"](*_hcopy())
    _hout = {"text": _hda_answer_text(_hres), "t": _ht.perf_counter() - _ht0}
"""


def run_probes(program: str, task: str, mode: str) -> list[dict]:
    kind = TASKS[task].answer_kind
    graphs = hc.probe_graphs()
    jobs = []
    for i, g in enumerate(graphs):
        graph = {k: g[k] for k in ("directed", "nodes", "edges")}
        params = (hc.task_params_for(task, graph, seed=i) or {}) if mode == "labelled" else {}
        jobs.append({"graph": graph, "params": params, "seed": i})
    body = hc.SOLVE_BODY if mode == "labelled" else PROBE_BODY_SO
    res = hc.run_batch(program, jobs, body, hc.TIME_LIMIT_S)
    out = []
    for g, d in zip(graphs, res):
        if d["status"] == "ok" and d.get("skip"):
            d["status"] = "skipped"
        elif d["status"] == "ok" and not _fmt_answer_ok(kind, d.get("text", "")):
            d["status"] = "bad_format"
            d["error"] = f"returned {d.get('text', '')[:80]!r}"
        elif d["status"] != "ok" and d.get("phase") == "make_params":
            d["error"] = "in make_params: " + d.get("error", "")
        out.append({"family": g["family"], "n": len(g["nodes"]), "m": len(g["edges"]),
                    "status": d["status"], "t": d.get("t"), "error": d.get("error", ""),
                    "trace": d.get("trace", "")})
    return out


SELFTEST_BODY = """
import random as _hr
_hphase = "make_params"
_hp = _hns["make_params"](_hr.Random(_HSEED), *_hcopy()[:3])
if _hp is None:
    _hout = {"phase": "skip"}
else:
    params = _hp
    _hpr = repr(_hp)[:300]
    _hphase = "solve"
    try:
        _hres = _hns["solve"](*_hcopy())
    except Exception as _he:
        _hout = {"phase": "solve_error", "params": _hpr, "error": (type(_he).__name__ + ": " + str(_he))[:300],
                 "trace": _htb.format_exc()[-900:]}
    else:
        _htxt = _hda_answer_text(_hres)
        _hphase = "check"
        try:
            _hok = _hns["check"](*_hcopy(), _hres)
            if isinstance(_hok, tuple):
                _hok, _hwhy = bool(_hok[0]), (str(_hok[1]) if len(_hok) > 1 else "")
            else:
                _hok, _hwhy = bool(_hok), ""
            _hout = {"phase": "checked", "ok": _hok, "reason": _hwhy[:300], "params": _hpr, "text": _htxt[:300]}
        except Exception as _he:
            _hout = {"phase": "check_error", "params": _hpr, "text": _htxt[:300],
                     "error": (type(_he).__name__ + ": " + str(_he))[:300], "trace": _htb.format_exc()[-900:]}
"""


def selftest_graphs(task: str, n: int = 60) -> list[dict]:
    rng = random.Random(f"t5-selftest:{task}")
    return [hc.small_graph(rng) for _ in range(n)]


def run_selftest(program: str, task: str) -> list[dict]:
    graphs = selftest_graphs(task)
    kind = TASKS[task].answer_kind
    jobs = [{"graph": {k: g[k] for k in ("directed", "nodes", "edges")}, "params": {}, "seed": i}
            for i, g in enumerate(graphs)]
    res = hc.run_jobs_parallel(program, jobs, SELFTEST_BODY, 10.0, workers=3, chunk=20)
    rows = []
    for i, (g, d) in enumerate(zip(graphs, res)):
        row = {"i": i, "family": g["family"], "nodes": g["nodes"], "edges": g["edges"]}
        if d["status"] != "ok":
            ph = d.get("phase", "")
            row.update(phase=d["status"], error=(f"in {ph}: " if ph else "") + d.get("error", ""),
                       trace=d.get("trace", ""))
        else:
            row.update({k: d.get(k) for k in ("phase", "ok", "reason", "params", "text", "error", "trace")})
            if row["phase"] == "checked" and row["ok"] and not _fmt_answer_ok(kind, row.get("text") or ""):
                row.update(ok=False, phase="bad_format",
                           reason=f"solve returned {row.get('text')!r}, wrong answer type")
        rows.append(row)
    return rows


# --------------------------------------------------------------------------
# feedback text
# --------------------------------------------------------------------------

def _probe_text(probes):
    parts = []
    for p in probes:
        if p["status"] == "ok":
            parts.append(f"{p['family']} (n={p['n']}, m={p['m']}): {p['t']:.2f} s")
        else:
            parts.append(f"{p['family']} (n={p['n']}, m={p['m']}): {p['status'].upper()} {p['error'][:160]}")
    return "Large-graph runs (no answer check): " + "; ".join(parts) + "."


def _category(note: str) -> str:
    note = re.sub(r"-?\d+", "N", note or "")
    return note[:90]


def labelled_feedback(rows, probes) -> str:
    n = len(rows)
    c = sum(r["correct"] for r in rows)
    small = [r for r in rows if r["n_nodes"] <= 50]
    med = [r for r in rows if r["n_nodes"] > 50]
    cats: dict[str, int] = {}
    for r in rows:
        if not r["correct"]:
            k = r["status"] if r["status"] in ("timeout", "memory") else _category(r["note"])
            cats[k] = cats.get(k, 0) + 1
    ts = [r["t"] for r in rows if r.get("t") is not None]
    lines = [f"Training-graph results: {c}/{n} correct "
             f"(4-50 nodes: {sum(r['correct'] for r in small)}/{len(small)}, "
             f"100-300 nodes: {sum(r['correct'] for r in med)}/{len(med)}); "
             f"max solve time {max(ts) if ts else 0:.2f} s."]
    if cats:
        lines.append("Failure categories (count): " + "; ".join(f"{k} ({v})" for k, v in
                                                              sorted(cats.items(), key=lambda x: -x[1])))
    fails = sorted([r for r in rows if not r["correct"]], key=lambda r: r["n_edges"])[:2]
    for j, r in enumerate(fails, 1):
        rec = r["_record"]
        g = rec["graph"]
        lines.append(f"Failing case {j}: n={len(g['nodes'])}, m={len(g['edges'])}, params={rec.get('params')}")
        if len(g["edges"]) <= 80:
            lines.append(f"  edge_list={[tuple(e) for e in g['edges']]}")
            lines.append(f"  nodes={g['nodes']}")
        if r["status"] == "ok":
            lines.append(f"  your answer: {r['text'][:300]}")
        lines.append(f"  verdict: {r['note'][:300]}")
        if r.get("trace"):
            lines.append("  traceback (end): " + r["trace"][-500:].replace("\n", "\n    "))
        lines.append(f"  a reference answer: {json.dumps(rec['answer'])[:300]}")
    lines.append(_probe_text(probes))
    return "\n".join(lines)


def selftest_feedback(st, probes) -> str:
    valid = [r for r in st if r["phase"] not in ("skip",)]
    passed = [r for r in valid if r["phase"] == "checked" and r.get("ok")]
    skipped = len(st) - len(valid)
    cats: dict[str, int] = {}
    for r in valid:
        if r in passed:
            continue
        if r["phase"] == "checked":
            k = "check rejected: " + _category(r.get("reason") or "")
        else:
            k = f"{r['phase']}: " + _category(r.get("error") or r.get("reason") or "")
        cats[k] = cats.get(k, 0) + 1
    lines = [f"Self-test results: check accepted solve's answer on {len(passed)}/{len(valid)} small graphs "
             f"({skipped} graphs skipped because make_params returned None)."]
    if cats:
        lines.append("Failure categories (count): " + "; ".join(f"{k} ({v})" for k, v in
                                                              sorted(cats.items(), key=lambda x: -x[1])))
    fails = sorted([r for r in valid if r not in passed], key=lambda r: len(r["edges"]))[:2]
    for j, r in enumerate(fails, 1):
        lines.append(f"Failing case {j} ({r['phase']}): nodes={r['nodes']}, "
                     f"edge_list={[tuple(e) for e in r['edges']]}, params={r.get('params')}")
        if r.get("text") is not None:
            lines.append(f"  solve returned: {str(r.get('text'))[:300]}")
        if r.get("reason"):
            lines.append(f"  check says: {r['reason'][:300]}")
        if r.get("error"):
            lines.append(f"  error: {r['error'][:300]}")
        if r.get("trace"):
            lines.append("  traceback (end): " + r["trace"][-500:].replace("\n", "\n    "))
    if skipped > len(st) // 2:
        lines.append("Note: make_params skipped most graphs; only skip graphs that are truly invalid inputs.")
    lines.append("If check itself is wrong, fix check; if solve is wrong, fix solve.")
    lines.append(_probe_text(probes))
    return "\n".join(lines)


# --------------------------------------------------------------------------
# the loop
# --------------------------------------------------------------------------

def run_task(task, mode, client, out: Path, rounds: int, train_n: tuple, seed: int, log_lock):
    tdir = out / task
    tdir.mkdir(parents=True, exist_ok=True)
    logf = open(tdir / "log.jsonl", "a", encoding="utf-8")

    def log(kind, **kw):
        with log_lock:
            logf.write(json.dumps(dict(t=round(time.time(), 1), kind=kind, **kw)) + "\n")
            logf.flush()

    stmt = hc.statement(task)
    train = train_sample(task, *train_n, seed) if mode == "labelled" else []
    log("start", task=task, mode=mode, statement=stmt, train_ids=[r["id"] for r in train])
    best = None      # dict(round, program, score, feedback)
    last = None
    hist = []
    tokens = dict(prompt=0, completion=0, thinking_chars=0, calls=0)
    for rnd in range(1, rounds + 1):
        user = f"Task statement:\n{stmt}\n\n"
        if mode == "statement_only":
            user += SELFTEST + "\n"
        if best is None:
            if last is not None:
                user += f"Your previous attempt failed: {last['feedback']}\n\n"
            user += "Write the program.\n"
        else:
            user += (f"Your current best program (round {best['round']}):\n```python\n{best['program']}```\n"
                     f"Feedback on it:\n{best['feedback']}\n\n")
            if last is not None and last["round"] != best["round"]:
                user += (f"Your latest revision (round {last['round']}) was worse and was discarded: "
                         f"{last['feedback'].splitlines()[0]}\n\n")
            user += ("Revise the program: fix the failures and make it faster if a run was slow or timed out. "
                     "Keep what already works.\n")
        user += FORMAT
        msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]
        t0 = time.time()
        try:
            r = client.chat(msgs, seed=seed * 100 + rnd)
        except Exception as exc:  # infrastructure error: record and continue
            log("llm_error", round=rnd, error=repr(exc)[:500])
            continue
        dt = time.time() - t0
        tokens["prompt"] += r["prompt_tokens"]; tokens["completion"] += r["completion_tokens"]
        tokens["thinking_chars"] += len(r["thinking"]); tokens["calls"] += 1
        program = extract_program(r["text"])
        log("reply", round=rnd, user=user, text=r["text"], thinking=r["thinking"], finish=r["finish"],
            prompt_tokens=r["prompt_tokens"], completion_tokens=r["completion_tokens"], llm_s=round(dt, 1))
        if program is None:
            why = ("your reply was cut off before the code (too long); think less and write the code"
                   if r["finish"] == "length" else "your reply had no ```python block defining solve")
            last = dict(round=rnd, program=None, score=-1, feedback=why)
            hist.append(dict(round=rnd, ok=False, score=None, reason=why))
            log("round", round=rnd, ok=False, reason=why)
            continue
        (tdir / f"r{rnd}.py").write_text(program, encoding="utf-8")
        probes = run_probes(program, task, mode)
        probe_ok = sum(p["status"] in ("ok", "skipped") for p in probes)
        if mode == "labelled":
            rows = hc.score_program(program, train)
            for row, rec in zip(rows, train):
                row["_record"] = rec
            fb = labelled_feedback(rows, probes)
            n_ok, n_all = sum(x["correct"] for x in rows), len(rows)
            detail = [{k: v for k, v in x.items() if k != "_record"} for x in rows]
        else:
            st = run_selftest(program, task)
            fb = selftest_feedback(st, probes)
            valid = [x for x in st if x["phase"] != "skip"]
            n_ok = sum(1 for x in valid if x["phase"] == "checked" and x.get("ok"))
            n_all = max(len(valid), 1)
            if len(valid) < 20:   # make_params skipped nearly everything: not a real test
                n_all = len(st)
            detail = st
        score = (n_ok + probe_ok) / (n_all + len(probes))
        log("round", round=rnd, ok=True, train_correct=n_ok, train_n=n_all, probes=probes,
            probe_ok=probe_ok, score=score, feedback=fb, detail=detail)
        hist.append(dict(round=rnd, ok=True, train_correct=n_ok, train_n=n_all, probe_ok=probe_ok,
                         score=round(score, 4)))
        last = dict(round=rnd, program=program, score=score, feedback=fb)
        if best is None or score >= best["score"]:
            best = last
        if n_ok == n_all and probe_ok == len(probes) and (mode == "labelled" or n_all >= 30):
            log("early_stop", round=rnd)
            break
    res = dict(task=task, mode=mode, rounds=hist, best_round=best["round"] if best else None,
               best_score=best["score"] if best else None, tokens=tokens, statement=stmt)
    (tdir / "summary.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    logf.close()
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["labelled", "statement_only"], required=True)
    ap.add_argument("--tasks", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--rounds", type=int, default=5)
    ap.add_argument("--train-small", type=int, default=40)
    ap.add_argument("--train-medium", type=int, default=12)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--model", default=os.environ.get("SERVED_NAME", "qwen3-14b"))
    ap.add_argument("--base-url", default=os.environ.get("BASE_URL", "http://127.0.0.1:8000/v1"))
    ap.add_argument("--thinking", type=int, default=1)
    ap.add_argument("--max-tokens", type=int, default=28000)
    ap.add_argument("--temperature", type=float, default=None)
    a = ap.parse_args()
    for t in a.tasks:
        if t not in TASKS:
            raise SystemExit(f"unknown task {t}")
    temp = a.temperature if a.temperature is not None else (0.6 if a.thinking else 0.2)
    client = Client(a.model, a.base_url, a.thinking, a.max_tokens, temp)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "config.json").write_text(json.dumps(dict(vars(a), temperature=temp, system=SYSTEM,
                                                     selftest=SELFTEST, format=FORMAT), indent=2))
    lock = threading.Lock()
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=len(a.tasks)) as ex:
        futs = {t: ex.submit(run_task, t, a.mode, client, out, a.rounds,
                             (a.train_small, a.train_medium), a.seed, lock) for t in a.tasks}
        results = {}
        for t, f in futs.items():
            try:
                results[t] = f.result()
            except Exception as exc:
                import traceback
                traceback.print_exc()
                results[t] = dict(task=t, error=repr(exc))
    tot = dict(prompt=0, completion=0, calls=0)
    for r in results.values():
        for k in tot:
            tot[k] += r.get("tokens", {}).get(k, 0)
    summ = dict(mode=a.mode, model=a.model, thinking=a.thinking, wall_s=round(time.time() - t0),
                tokens=tot, tasks=results)
    (out / "synth_summary.json").write_text(json.dumps(summ, indent=2))
    for t, r in results.items():
        print(t, "best round", r.get("best_round"), "score", r.get("best_score"),
              [h.get("score") for h in r.get("rounds", [])], r.get("tokens"))
    print("total tokens", tot, "wall", summ["wall_s"], "s")


if __name__ == "__main__":
    main()
