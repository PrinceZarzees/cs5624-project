"""Probe how a served model spends its output budget (finish_reason, tokens).

Replays conversation prefixes taken from saved Qwen3-14B trajectories (same
harness prompts any model would see) against an OpenAI-compatible server, for
several max_tokens / extra-body settings, and prints per-setting counts of
finish_reason=length, empty content and mean completion tokens.

  python scripts/xmodel/probe_reasoning.py --base-url http://127.0.0.1:PORT/v1 \
     --model gpt-oss-20b --max-tokens 768 2048 --efforts low medium
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import random
import statistics
import urllib.request
from concurrent.futures import ThreadPoolExecutor


def prefixes(n: int, seed: int = 0) -> list[list[dict]]:
    files = sorted(glob.glob("results/qwen3-14b/harness_study/E16c_verify_fix2/rep1/"
                             "baseline_c_scale/*/trajectories/*.json"))
    random.Random(seed).shuffle(files)
    out = []
    for f in files:
        msgs = json.load(open(f)).get("messages") or []
        if len(msgs) < 2:
            continue
        out.append(msgs[:2])                      # first turn
        users = [i for i, m in enumerate(msgs) if m["role"] == "user" and i >= 3]
        if users:
            out.append(msgs[: users[0] + 1])      # turn after a tool observation
        if len(out) >= n:
            break
    return out[:n]


def call(base: str, body: dict) -> dict:
    req = urllib.request.Request(base.rstrip("/") + "/chat/completions",
                                 data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer EMPTY"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--max-tokens", type=int, nargs="+", default=[768])
    ap.add_argument("--efforts", nargs="*", default=[""])
    ap.add_argument("--n", type=int, default=16)
    a = ap.parse_args()
    ps = prefixes(a.n)
    for eff in a.efforts:
        for mt in a.max_tokens:
            body0 = {"model": a.model, "temperature": 0.0, "max_tokens": mt}
            extra = os.environ.get("GRAPH_HARNESS_EXTRA_BODY", "").strip()
            if extra:
                body0.update(json.loads(extra))
            if eff:
                body0["reasoning_effort"] = eff

            def one(m):
                try:
                    return call(a.base_url, {**body0, "messages": m})
                except Exception as e:  # noqa: BLE001
                    return {"error": str(e)[:200]}
            with ThreadPoolExecutor(16) as ex:
                rs = list(ex.map(one, ps))
            errs = [r for r in rs if "error" in r]
            ok = [r for r in rs if "error" not in r]
            fin = [r["choices"][0].get("finish_reason") for r in ok]
            msg = [r["choices"][0]["message"] for r in ok]
            empty = sum(1 for m in msg if not (m.get("content") or "").strip() and not m.get("tool_calls"))
            reason_chars = [len(m.get("reasoning_content") or m.get("reasoning") or "") for m in msg]
            ctoks = [r.get("usage", {}).get("completion_tokens", 0) for r in ok]
            code = sum(1 for m in msg if "```" in (m.get("content") or "") or "<answer>" in (m.get("content") or "") or m.get("tool_calls"))
            print(json.dumps({"effort": eff or None, "max_tokens": mt, "n": len(rs), "errors": len(errs),
                              "finish_length": fin.count("length"), "empty_content": empty,
                              "has_code_or_answer": code,
                              "mean_completion_tokens": round(statistics.mean(ctoks), 1) if ctoks else None,
                              "max_completion_tokens": max(ctoks) if ctoks else None,
                              "mean_reasoning_chars": round(statistics.mean(reason_chars), 1) if reason_chars else None,
                              **({"first_error": errs[0]["error"]} if errs else {})}), flush=True)
    if ok:
        print("SAMPLE CONTENT:", (msg[0].get("content") or "")[:600].replace("\n", "\\n"))
        for m in msg[:3]:
            print("RAW MESSAGE:", json.dumps(m)[:1500])


if __name__ == "__main__":
    main()
