"""Textual harness optimization on small graphs (Phase 3).

The loop is deliberately close to SkillOpt/GEPA:

1. Run the current harness on a small batch from ``train``.
2. Collect failure trajectories and a few successes.
3. Ask a critic model for a revised system prompt / rule list.
4. Evaluate the candidate on a held-out ``val`` sample.
5. Keep it if validation accuracy improves (or ties with a shorter prompt).

Only the harness changes; model weights and the task data do not.  Every round
is logged and every candidate is checkpointed, so a run can be inspected or
stopped and resumed from ``best_harness.json``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .agent import Harness
from .cli_common import add_model_arguments, build_model, harness_from_arg
from .data_loader import DEFAULT_DATA_DIR, load_jsonl, load_split
from .jsonutil import loads_relaxed
from .models import Model
from .runner import ProblemResult, evaluate_records


@dataclass
class OptimizerConfig:
    rounds: int = 15
    train_per_task: int = 6
    val_per_task: int = 5
    max_steps: int | None = None
    workers: int = 1
    seed: int = 5624
    min_gain: float = 0.0
    max_rules: int = 16
    max_rule_chars: int = 500
    max_prompt_chars: int = 4000
    max_examples: int = 12
    critic_temperature: float = 0.7
    rrs: bool = False
    rrs_views: int = 2
    rrs_view_tolerance: float = 0.05
    rrs_max_rule_edits: int = 1
    rrs_max_prompt_growth: float = 0.25
    # --- gh3/T3 options (all default off = the original behaviour) ---
    # critic_style "nolib": critic text that matches the no-NetworkX setting,
    #   shows the full rendered prompt, and rejects edits that use NetworkX.
    critic_style: str = "default"
    # example_select "balanced": round-robin failures (then successes) over
    #   (task, source split) instead of the first max_examples by id.
    example_select: str = "first"
    # balance_sources: when a pool mixes splits (e.g. train + train_medium),
    #   split each task's per-round quota evenly over the source splits.
    balance_sources: bool = False
    # freeze_graph_view: ignore graph_view edits from the critic.
    freeze_graph_view: bool = False


def sample_records(records: list[dict], per_task: int, rng: random.Random,
                   balance_sources: bool = False) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for record in records:
        groups.setdefault(record["task"], []).append(record)
    kept = []
    for task in sorted(groups):
        pool = groups[task]
        if balance_sources:
            kept.extend(_balanced_take(pool, per_task, rng))
            continue
        k = min(per_task, len(pool))
        kept.extend(rng.sample(pool, k))
    return sorted(kept, key=lambda r: r["id"])


def _balanced_take(pool: list[dict], k: int, rng: random.Random) -> list[dict]:
    """Take k records, round-robin over the records' source ``split`` values.

    A source that runs out leaves its share to the others, so asking for more
    than a task has returns the whole pool.
    """
    by_source: dict[str, list[dict]] = {}
    for record in pool:
        by_source.setdefault(str(record.get("split", "")), []).append(record)
    queues = [rng.sample(by_source[s], len(by_source[s])) for s in sorted(by_source)]
    taken: list[dict] = []
    while len(taken) < k and any(queues):
        for queue in queues:
            if queue and len(taken) < k:
                taken.append(queue.pop(0))
    return taken


def load_pool(spec: str, data_dir: str | Path | None = None,
              tasks=None) -> list[dict]:
    """Load one split or a comma-separated union of splits.

    Each item is a split name (looked up in ``data_dir``) or a path to a JSONL
    file (any item containing "/"; ".jsonl" is optional), e.g.
    ``"data/gh3/gh3_train_big,data/gh3/gh3_train_medium"``. A single plain split
    name behaves exactly like ``load_split``.
    """
    items = [item.strip() for item in str(spec).split(",") if item.strip()]
    if len(items) == 1 and "/" not in items[0] and not items[0].endswith(".jsonl"):
        return load_split(items[0], data_dir, tasks=tasks)
    records: list[dict] = []
    for item in items:
        if "/" in item or item.endswith(".jsonl"):
            path = Path(item if item.endswith(".jsonl") else item + ".jsonl")
            part = load_jsonl(path)
            if tasks is not None:
                wanted = set(tasks)
                part = [r for r in part if r["task"] in wanted]
        else:
            part = load_split(item, data_dir, tasks=tasks)
        records.extend(part)
    ids = [r["id"] for r in records]
    if len(ids) != len(set(ids)):
        raise ValueError(f"duplicate record ids in pool {spec!r}")
    return records


def accuracy(results: list[ProblemResult]) -> float:
    return sum(bool(r.score.get("correct")) for r in results) / len(results) if results else 0.0


def _evaluate(harness: Harness, model: Model, records: list[dict],
              config: OptimizerConfig) -> list[ProblemResult]:
    if config.workers <= 1:
        return evaluate_records(harness, model, records, max_steps=config.max_steps)
    with ThreadPoolExecutor(max_workers=config.workers) as pool:
        futures = [
            pool.submit(evaluate_records, harness, model, [record], config.max_steps, None)
            for record in records
        ]
        return [result for future in futures for result in future.result()]


def _short(value, limit: int = 500) -> str:
    text = value if isinstance(value, str) else json.dumps(value, default=str)
    return text if len(text) <= limit else text[:limit] + "..."


def _last_tool_output(result: ProblemResult) -> str:
    if result.agent is None:
        return result.error or "(no trajectory)"
    for step in reversed(result.agent.steps):
        if step.get("action") == "code":
            out = []
            if step.get("stdout"):
                out.append("stdout: " + _short(step["stdout"], 700))
            if step.get("stderr"):
                out.append("stderr: " + _short(step["stderr"], 700))
            if step.get("timed_out"):
                out.append("timed out")
            return "\n".join(out) or "(no output)"
    return "(no code was run)"


def format_example(result: ProblemResult) -> str:
    record = result.record or {}
    expected = record.get("answer")
    if isinstance(expected, dict):
        expected = {k: v for k, v in expected.items() if k in {"path", "cycle", "clique",
                                                                "representatives", "length",
                                                                "size", "count", "diameter",
                                                                "reachable", "nodes", "degree",
                                                                "exists"}}
    question = _short(record.get("question", ""), 700)
    return (
        f"TASK: {result.task}  (n={result.n_nodes})\n"
        f"QUESTION: {question}\n"
        f"EXPECTED: {_short(expected, 700)}\n"
        f"MODEL FINAL ANSWER: {_short(result.response or '(none)', 700)}\n"
        f"SCORE: correct={result.score.get('correct')} feasible={result.score.get('feasible')} "
        f"note={result.score.get('note') or '(none)'}\n"
        f"LAST TOOL OUTPUT: {_last_tool_output(result)}"
    )


CRITIC_SYSTEM = """\
You are optimizing the harness of an LLM graph-reasoning agent. The harness is
a system prompt plus a short list of rules; the model can run NetworkX code in a
sandbox and must finish with a bracketed node list.

The harness is optimized ONLY on small graphs (4-50 nodes) but will later be
frozen and evaluated on graphs with 100-2000 nodes. Your edits must therefore
teach transferable strategy, not dataset-specific facts.

Hard constraints:
- Never mention specific node ids, specific answers, or details of the examples.
- Never add task-specific lookup tables, memorized answers, or code.
- Prefer a small number of general rules about graph algorithms and verification.
- Preserve what already works; change only what the evidence supports.
- Rules must remain useful when the graph is much larger than the training graphs.

Return ONLY a JSON object of this form:
{
  "system_prompt": "revised system prompt",
  "rules": ["rule 1", "rule 2"],
  "graph_view": "summary" | "edge_list" | "adjacency_list",
  "reason": "one or two sentences explaining the edit"
}

Keep the full prompt under 4000 characters and use at most 12 rules.
"""


CRITIC_SYSTEM_NOLIB = """\
You are optimizing the harness of an LLM graph-reasoning agent. The harness is
a system prompt plus a short list of rules. The agent solves each problem by
writing Python in a sandbox. NetworkX and every other graph library are NOT
available (imports fail), so the agent must write its own BFS, DFS, union-find,
branch and bound, etc. over the predefined `adj`, `edge_list`, `nodes` and
`params`. It finishes with a bracketed node list in <answer></answer> tags.

Depending on the harness flags, some text is appended automatically and you
cannot change it (the tool protocol, and possibly extra rules or helpers such as
save_answer or check_* functions). Everything the agent sees is shown under
"Full prompt the agent sees". Do not repeat the appended text in your rules,
and do not refer to helpers that are not described there.

The harness will be frozen and evaluated on graphs with 4 to 2000 nodes, often
much larger than the training examples (each example shows n). Your edits must
therefore teach transferable strategy, not dataset-specific facts.

Hard constraints:
- Never mention specific node ids, specific answers, or details of the examples.
- Never add task-specific lookup tables, memorized answers, or code.
- Never tell the agent to use NetworkX or any other graph library.
- Prefer a small number of general rules about graph algorithms and verification.
- Preserve what already works; change only what the evidence supports.
- Rules must stay correct and fast when the graph has thousands of nodes.

Return ONLY a JSON object of this form:
{
  "system_prompt": "revised system prompt",
  "rules": ["rule 1", "rule 2"],
  "reason": "one or two sentences explaining the edit"
}

Keep the system prompt under 4000 characters, use at most 16 rules, and keep
each rule under 500 characters.
"""


CRITIC_SYSTEM_HYPERGRAPH = """\
You are optimizing the harness of an LLM hypergraph-reasoning agent. The harness
is a system prompt plus a short list of rules. The agent solves each problem by
writing Python in a sandbox where `hyperedges`, `hyperedge_names`, `hyperedge_map`,
`nodes`, `params`, and clique-expansion `G` (and for two-hypergraph tasks:
`hyperedges1`, `hyperedges2`, `hyperedge_names1`, `hyperedge_names2`,
`hyperedge_map1`, `hyperedge_map2`, `G1`, `G2`) are already defined.

Important: `G` / `G1` / `G2` are ONLY pairwise clique expansions and lose
high-order hyperedge structure. Answers may be numbers, yes/no, or sorted node
lists inside <answer>...</answer>.

The harness is optimized ONLY on small hypergraphs (6-25 vertices) but will
later be frozen and evaluated on hypergraphs with 30-300 vertices. Your edits
must therefore teach transferable strategy, not dataset-specific facts.

Hard constraints:
- Never mention specific vertex or hyperedge ids, specific answers, or example details.
- Never add task-specific lookup tables, memorized answers, or code in rules.
- Keep `graph_view` as "summary" (so large hypergraphs stay compact and exact
  data is read from `hyperedges` / `hyperedge_map` in the sandbox).
- Prefer a small number of general rules about hypergraph algorithms (bipartite
  incidence isomorphism, hyperedge-hop BFS, set containment/intersection) and
  verification.
- Preserve what already works; change only what the evidence supports.

Return ONLY a JSON object of this form:
{
  "system_prompt": "revised system prompt",
  "rules": ["rule 1", "rule 2"],
  "graph_view": "summary",
  "reason": "one or two sentences explaining the edit"
}

Keep the system prompt under 4000 characters, use at most 16 rules, and keep
each rule under 500 characters.
"""


def critic_system(config: OptimizerConfig) -> str:
    if config.critic_style == "nolib":
        return CRITIC_SYSTEM_NOLIB
    if config.critic_style == "hypergraph":
        return CRITIC_SYSTEM_HYPERGRAPH
    return CRITIC_SYSTEM


def _round_robin(items: list[ProblemResult], k: int) -> list[ProblemResult]:
    groups: dict[tuple, list[ProblemResult]] = {}
    for r in items:
        split = str((r.record or {}).get("split", ""))
        groups.setdefault((r.task, split), []).append(r)
    queues = [list(groups[key]) for key in sorted(groups)]
    chosen: list[ProblemResult] = []
    while len(chosen) < k and any(queues):
        for queue in queues:
            if queue and len(chosen) < k:
                chosen.append(queue.pop(0))
    return chosen


def select_examples(train_results: list[ProblemResult],
                    config: OptimizerConfig) -> list[ProblemResult]:
    failures = [r for r in train_results if not r.score.get("correct")]
    successes = [r for r in train_results if r.score.get("correct")]
    if config.example_select == "balanced":
        chosen = _round_robin(failures, config.max_examples)
        if len(chosen) < config.max_examples:
            chosen += _round_robin(successes, config.max_examples - len(chosen))
        return chosen
    chosen = failures[:config.max_examples]
    if len(chosen) < config.max_examples:
        chosen += successes[:config.max_examples - len(chosen)]
    return chosen


def _task_accuracy_line(train_results: list[ProblemResult]) -> str:
    stats: dict[tuple, list[int]] = {}
    for r in train_results:
        split = str((r.record or {}).get("split", ""))
        cell = stats.setdefault((r.task, split), [0, 0])
        cell[0] += bool(r.score.get("correct"))
        cell[1] += 1
    multi = len({split for _, split in stats}) > 1
    return ", ".join(
        f"{task}{f' [{split}]' if multi else ''} {ok}/{n}"
        for (task, split), (ok, n) in sorted(stats.items())
    )


def critic_prompt(harness: Harness, train_results: list[ProblemResult],
                  config: OptimizerConfig) -> str:
    chosen = select_examples(train_results, config)
    examples = "\n\n---\n\n".join(format_example(r) for r in chosen)
    if config.critic_style == "nolib":
        n_fail = sum(not r.score.get("correct") for r in train_results)
        editable = {"system_prompt": harness.system_prompt, "rules": list(harness.rules)}
        return (
            "## Current harness (the parts you can edit)\n"
            f"{json.dumps(editable, indent=2)}\n\n"
            "## Full prompt the agent sees (your rules + text added automatically)\n"
            f"{harness.system_message()}\n\n"
            "## Training batch\n"
            f"Per task correct/total: {_task_accuracy_line(train_results)}. "
            f"{n_fail} of {len(train_results)} failed; {len(chosen)} cases shown "
            "(failures first).\n\n"
            f"{examples}\n\n"
            "## Your task\n"
            "Propose the next harness. Focus on why the failures happened and on "
            "rules that will still hold, and run fast, at 100-2000 nodes without "
            "any graph library. Do not repeat the same failed approach. Return "
            "only the JSON object."
        )
    if config.critic_style == "hypergraph":
        n_fail = sum(not r.score.get("correct") for r in train_results)
        return (
            "## Current harness\n"
            f"{json.dumps(harness.to_dict(), indent=2)}\n\n"
            "## Training batch\n"
            f"Per task correct/total: {_task_accuracy_line(train_results)}. "
            f"{n_fail} of {len(train_results)} failed; {len(chosen)} cases shown "
            "(failures first).\n\n"
            f"{examples}\n\n"
            "## Your task\n"
            "Propose the next harness. Focus on why the failures happened and on "
            "hypergraph strategy/verification rules that still hold on 30-300 "
            "vertex hypergraphs. Do not repeat the same failed approach. Return "
            "only the JSON object."
        )
    return (
        "## Current harness\n"
        f"{json.dumps(harness.to_dict(), indent=2)}\n\n"
        "## Observed cases on small training graphs\n"
        f"{examples}\n\n"
        "## Your task\n"
        "Propose the next harness. Focus on why the failures happened and on "
        "rules that will still hold at 100-2000 nodes. Do not repeat the same "
        "failed approach. Return only the JSON object."
    )


def extract_proposal(text: str) -> dict | None:
    """Find the last JSON object that looks like a harness proposal."""
    candidates: list[dict] = []
    # Fenced JSON first.
    for block in re.finditer(r"```(?:json)?\s*\n(.*?)```", text, re.DOTALL | re.IGNORECASE):
        try:
            value = loads_relaxed(block.group(1))
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            candidates.append(value)
    # Then balanced objects in the prose.
    i = 0
    while i < len(text):
        if text[i] != "{":
            i += 1
            continue
        depth, quote, escape = 0, False, False
        for j in range(i, len(text)):
            ch = text[j]
            if quote:
                if escape:
                    escape = False
                elif ch == "\\":
                    escape = True
                elif ch == '"':
                    quote = False
            else:
                if ch == '"':
                    quote = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        try:
                            value = loads_relaxed(text[i:j + 1])
                        except json.JSONDecodeError:
                            pass
                        else:
                            if isinstance(value, dict):
                                candidates.append(value)
                        i = j
                        break
        i += 1
    for value in reversed(candidates):
        if "rules" in value or "system_prompt" in value:
            return value
    return None


def validate_proposal(proposal: dict, current: Harness,
                      config: OptimizerConfig) -> tuple[Harness | None, str]:
    system_prompt = proposal.get("system_prompt", current.system_prompt)
    rules = proposal.get("rules", current.rules)
    if not isinstance(system_prompt, str) or not system_prompt.strip():
        return None, "system_prompt is missing or empty"
    if not isinstance(rules, list) or not all(isinstance(r, str) for r in rules):
        return None, "rules must be a list of strings"
    rules = [r.strip() for r in rules if r.strip()]
    if len(rules) > config.max_rules:
        return None, f"too many rules ({len(rules)} > {config.max_rules})"
    too_long = [i for i, r in enumerate(rules) if len(r) > config.max_rule_chars]
    if too_long:
        return None, f"rule(s) too long: {too_long[:5]}"
    if len(system_prompt) > config.max_prompt_chars:
        return None, "system prompt is too long"
    graph_view = proposal.get("graph_view", current.graph_view)
    if config.freeze_graph_view:
        graph_view = current.graph_view
    if config.critic_style == "nolib":
        text = system_prompt + "\n" + "\n".join(rules)
        if re.search(r"import\s+networkx|from\s+networkx|\bnx\.[a-z_]+\(", text):
            return None, "uses NetworkX, which is blocked in this setting"
    valid_views = (
        {"summary", "N-Set", "HO-Neigh", "N-Pair"}
        if config.critic_style == "hypergraph"
        else {"summary", "edge_list", "adjacency_list"}
    )
    if graph_view not in valid_views:
        return None, f"invalid graph_view {graph_view!r}"
    candidate = current.copy(
        system_prompt=system_prompt,
        rules=rules,
        graph_view=graph_view,
        name=f"{current.name}-candidate",
    )
    if len(candidate.system_message()) > config.max_prompt_chars + 4000:
        return None, "full harness prompt is too long"
    reason = str(proposal.get("reason", "")).strip()[:1000]
    return candidate.copy(notes=reason), reason


def make_val_views(records: list[dict], per_task: int, seed: int,
                   n_views: int = 2) -> list[list[dict]]:
    """Disjoint-ish validation views, one per view, stratified by task."""
    rng = random.Random(seed)
    groups: dict[str, list[dict]] = {}
    for record in records:
        groups.setdefault(record["task"], []).append(record)
    views: list[list[dict]] = [[] for _ in range(n_views)]
    for task in sorted(groups):
        pool = list(groups[task])
        rng.shuffle(pool)
        for i, record in enumerate(pool):
            view = i % n_views
            if len([r for r in views[view] if r["task"] == task]) < per_task:
                views[view].append(record)
    return [sorted(v, key=lambda r: r["id"]) for v in views]


def _rrs_filter(candidate: Harness, current: Harness, config: OptimizerConfig,
                seen: set[str]) -> tuple[Harness | None, str]:
    if candidate.system_prompt.strip() != current.system_prompt.strip():
        return None, "RRSI rejects full system-prompt rewrites"
    added = [r for r in candidate.rules if r not in current.rules]
    removed = [r for r in current.rules if r not in candidate.rules]
    edits = len(added) + len(removed)
    if edits == 0:
        return None, "RRSI pruner: no rule edit"
    if edits > config.rrs_max_rule_edits:
        return None, f"RRSI edit budget: {edits} rule edits > {config.rrs_max_rule_edits}"
    for rule in added:
        if re.search(r"\bnode\s+\d+\b", rule, re.IGNORECASE):
            return None, "RRSI critic: rule mentions a specific node id"
        if re.search(r"\b\d{1,4}\s*-\s*\d{1,4}\b", rule):
            return None, "RRSI critic: rule mentions a numeric node range"
    grew = len(candidate.system_message()) - len(current.system_message())
    if grew > config.rrs_max_prompt_growth * max(1, len(current.system_message())):
        return None, "RRSI pruner: prompt grew too much"
    digest = _harness_hash(candidate)
    if digest in seen:
        return None, "RRSI novelty: duplicate harness"
    seen.add(digest)
    return candidate, "RRSI accepted candidate"


def optimize_rrs(
    start: Harness,
    actor: Model,
    critic: Model,
    train: list[dict],
    val: list[dict],
    out_dir: str | Path,
    config: OptimizerConfig,
) -> OptimizationResult:
    """Regularized recursive self-improvement (RRSI-lite)."""
    out_dir = Path(out_dir)
    (out_dir / "checkpoints").mkdir(parents=True, exist_ok=True)
    (out_dir / "candidates").mkdir(parents=True, exist_ok=True)
    history_path = out_dir / "history.jsonl"
    if history_path.exists():
        history_path.unlink()
    views = make_val_views(val, config.val_per_task, config.seed + 7, config.rrs_views)
    seen: set[str] = {_harness_hash(start)}
    current = start
    total_tokens = 0
    history: list[dict] = []
    train_seen = 0
    started_at = datetime.now(timezone.utc).isoformat()
    started = time.perf_counter()

    initial_view_accs = [accuracy(_evaluate(current, actor, view, config)) for view in views]
    best_view_accs = initial_view_accs
    best_val = sum(initial_view_accs) / len(initial_view_accs)
    best = current
    best.save(out_dir / "best_harness.json")
    row = {"round": 0, "role": "initial", "accepted": True,
           "view_accuracies": initial_view_accs, "val_accuracy": best_val,
           "best_val_accuracy": best_val, "harness_hash": _harness_hash(current)}
    history.append(row); _append_history(out_dir, row)

    for round_index in range(1, config.rounds + 1):
        train_records = sample_records(
            train, config.train_per_task, random.Random(config.seed * 1000 + round_index),
            config.balance_sources,
        )
        train_results = _evaluate(current, actor, train_records, config)
        round_tokens = sum(r.agent.total_tokens for r in train_results if r.agent)
        rrs_prompt = critic_prompt(current, train_results, config) + (
            "\n\nRRSI constraints: do NOT rewrite the system prompt. "
            "Add or remove at most one rule. Do not mention specific node ids "
            "or numeric node ranges."
        )
        critique = critic.chat([
            {"role": "system", "content": critic_system(config)},
            {"role": "user", "content": rrs_prompt},
        ], temperature=config.critic_temperature)
        round_tokens += critique.prompt_tokens + critique.completion_tokens
        proposal = extract_proposal(critique.text)
        row = {"round": round_index, "train_accuracy": accuracy(train_results),
               "critic_response": critique.text[:4000]}
        if proposal is None:
            row.update(accepted=False, reason="could not parse proposal",
                       best_val_accuracy=best_val, view_accuracies=best_view_accs)
        else:
            candidate, validation_reason = validate_proposal(proposal, current, config)
            if candidate is not None:
                candidate, rrs_reason = _rrs_filter(candidate, current, config, seen)
            else:
                rrs_reason = validation_reason
            if candidate is None:
                row.update(accepted=False, reason=rrs_reason, proposal=proposal,
                           best_val_accuracy=best_val, view_accuracies=best_view_accs)
            else:
                candidate.save(out_dir / "candidates" / f"round_{round_index:02d}.json")
                candidate_views = [_evaluate(candidate, actor, view, config) for view in views]
                candidate_accs = [accuracy(r) for r in candidate_views]
                round_tokens += sum(r.agent.total_tokens for view in candidate_views
                                    for r in view if r.agent)
                candidate_val = sum(candidate_accs) / len(candidate_accs)
                consistent = all(
                    a >= b - config.rrs_view_tolerance
                    for a, b in zip(candidate_accs, best_view_accs)
                )
                accepted = candidate_val > best_val + config.min_gain and consistent
                row.update(accepted=accepted, reason=rrs_reason,
                           proposal=proposal, val_accuracy=candidate_val,
                           view_accuracies=candidate_accs,
                           best_val_accuracy=max(best_val, candidate_val))
                if accepted:
                    current, best, best_val, best_view_accs = (
                        candidate, candidate, candidate_val, candidate_accs
                    )
                    best.save(out_dir / "best_harness.json")
                    current.save(out_dir / "checkpoints" / f"round_{round_index:02d}.json")
        train_seen += len(train_records)
        row["n_train"] = len(train_records)
        row["train_problems_seen"] = train_seen
        total_tokens += round_tokens
        row["tokens"] = round_tokens
        row["total_tokens"] = total_tokens
        history.append(row); _append_history(out_dir, row)
        print(f"RRSI round {round_index:>2}/{config.rounds}: "
              f"val {row.get('val_accuracy', float('nan')):.3f} best {best_val:.3f} "
              f"[{'ACCEPT' if row.get('accepted') else 'reject'}] {row.get('reason','')[:80]}",
              flush=True)

    best.save(out_dir / "best_harness.json")
    summary = {
        "start_harness": start.to_dict(), "best_harness": best.to_dict(),
        "config": config.__dict__, "initial_val_accuracy": sum(initial_view_accs) / len(initial_view_accs),
        "best_val_accuracy": best_val, "rounds": config.rounds,
        "total_tokens": total_tokens, "duration_s": time.perf_counter() - started,
        "started_at": started_at, "finished_at": datetime.now(timezone.utc).isoformat(),
        "history": history, "rrs": True,
    }
    (out_dir / "optimization_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    return OptimizationResult(best, best_val, summary["initial_val_accuracy"], history,
                              total_tokens, str(out_dir))


def _harness_hash(harness: Harness) -> str:
    blob = json.dumps(harness.to_dict(), sort_keys=True).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()[:12]


@dataclass
class OptimizationResult:
    best_harness: Harness
    best_val_accuracy: float
    initial_val_accuracy: float
    history: list[dict] = field(default_factory=list)
    total_tokens: int = 0
    out_dir: str = ""


def optimize(
    start: Harness,
    actor: Model,
    critic: Model,
    train: list[dict],
    val: list[dict],
    out_dir: str | Path,
    config: OptimizerConfig | None = None,
) -> OptimizationResult:
    config = config or OptimizerConfig()
    if not train:
        raise ValueError("training split is empty")
    if not val:
        raise ValueError("validation split is empty")
    out_dir = Path(out_dir)
    (out_dir / "checkpoints").mkdir(parents=True, exist_ok=True)
    (out_dir / "candidates").mkdir(parents=True, exist_ok=True)
    history_path = out_dir / "history.jsonl"
    if history_path.exists():
        history_path.unlink()

    val_records = sample_records(val, config.val_per_task, random.Random(config.seed + 1),
                                 config.balance_sources)
    current = start
    started_at = datetime.now(timezone.utc).isoformat()
    started = time.perf_counter()
    total_tokens = 0
    train_seen = 0
    history: list[dict] = []

    initial_results = _evaluate(current, actor, val_records, config)
    best_val = accuracy(initial_results)
    total_tokens += sum(r.agent.total_tokens for r in initial_results if r.agent)
    best = current
    current.save(out_dir / "best_harness.json")
    initial_row = {
        "round": 0,
        "accepted": True,
        "role": "initial",
        "val_accuracy": best_val,
        "best_val_accuracy": best_val,
        "harness_hash": _harness_hash(current),
        "tokens": total_tokens,
    }
    history.append(initial_row)
    _append_history(out_dir, initial_row)

    for round_index in range(1, config.rounds + 1):
        train_records = sample_records(
            train, config.train_per_task, random.Random(config.seed * 1000 + round_index),
            config.balance_sources,
        )
        train_results = _evaluate(current, actor, train_records, config)
        train_accuracy = accuracy(train_results)
        round_tokens = sum(r.agent.total_tokens for r in train_results if r.agent)

        prompt = critic_prompt(current, train_results, config)
        critique = critic.chat([
            {"role": "system", "content": critic_system(config)},
            {"role": "user", "content": prompt},
        ], temperature=config.critic_temperature)
        round_tokens += critique.prompt_tokens + critique.completion_tokens
        proposal = extract_proposal(critique.text)
        row = {
            "round": round_index,
            "train_accuracy": train_accuracy,
            "critic_response": critique.text[:4000],
            "tokens": round_tokens,
        }
        if proposal is None:
            row.update(accepted=False, reason="could not parse a JSON proposal",
                       best_val_accuracy=best_val)
        else:
            candidate, reason = validate_proposal(proposal, current, config)
            if candidate is None:
                row.update(accepted=False, reason=f"rejected proposal: {reason}",
                           proposal=proposal, best_val_accuracy=best_val)
            else:
                candidate.save(out_dir / "candidates" / f"round_{round_index:02d}.json")
                val_results = _evaluate(candidate, actor, val_records, config)
                val_accuracy = accuracy(val_results)
                round_tokens += sum(r.agent.total_tokens for r in val_results if r.agent)
                shorter = len(candidate.system_message()) < len(current.system_message())
                accepted = (
                    val_accuracy > best_val + config.min_gain
                    or (val_accuracy == best_val and shorter)
                )
                row.update(
                    accepted=accepted,
                    reason=reason,
                    proposal=proposal,
                    val_accuracy=val_accuracy,
                    best_val_accuracy=max(best_val, val_accuracy),
                    candidate_hash=_harness_hash(candidate),
                    candidate_prompt_chars=len(candidate.system_message()),
                    tokens=round_tokens,
                )
                if accepted:
                    current = candidate
                    best = candidate
                    best_val = val_accuracy
                    best.save(out_dir / "best_harness.json")
                    current.save(out_dir / "checkpoints" / f"round_{round_index:02d}.json")
        train_seen += len(train_records)
        row["n_train"] = len(train_records)
        row["train_problems_seen"] = train_seen
        total_tokens += round_tokens
        row["total_tokens"] = total_tokens
        history.append(row)
        _append_history(out_dir, row)
        status = "ACCEPT" if row.get("accepted") else "reject"
        print(
            f"round {round_index:>2}/{config.rounds}: train {train_accuracy:.3f} "
            f"val {row.get('val_accuracy', float('nan')):.3f} best {best_val:.3f} "
            f"[{status}] {row.get('reason', '')[:90]}",
            flush=True,
        )

    finished_at = datetime.now(timezone.utc).isoformat()
    result = OptimizationResult(
        best_harness=best,
        best_val_accuracy=best_val,
        initial_val_accuracy=accuracy(initial_results),
        history=history,
        total_tokens=total_tokens,
        out_dir=str(out_dir),
    )
    summary = {
        "start_harness": start.to_dict(),
        "best_harness": best.to_dict(),
        "config": config.__dict__,
        "initial_val_accuracy": result.initial_val_accuracy,
        "best_val_accuracy": best_val,
        "rounds": config.rounds,
        "total_tokens": total_tokens,
        "duration_s": time.perf_counter() - started,
        "started_at": started_at,
        "finished_at": finished_at,
        "history": history,
    }
    (out_dir / "optimization_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    best.save(out_dir / "best_harness.json")
    return result


def _append_history(out_dir: Path, row: dict) -> None:
    with open(out_dir / "history.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(row, default=str) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", default="baseline_b",
                    help="starting harness name or JSON checkpoint")
    ap.add_argument("--train-split", default="train")
    ap.add_argument("--val-split", default="val")
    ap.add_argument("--data-dir", default=str(DEFAULT_DATA_DIR))
    ap.add_argument("--tasks", nargs="*", help="only optimize on these task names")
    ap.add_argument("--rounds", type=int, default=15)
    ap.add_argument("--train-per-task", type=int, default=6)
    ap.add_argument("--val-per-task", type=int, default=5)
    ap.add_argument("--max-steps", type=int)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--seed", type=int, default=5624)
    ap.add_argument("--min-gain", type=float, default=0.0)
    ap.add_argument("--out", default="experiments/optimizer")
    ap.add_argument("--critic-model", help="separate critic model (default: actor model)")
    ap.add_argument("--critic-base-url")
    ap.add_argument("--critic-temperature", type=float, default=0.7)
    ap.add_argument("--rrs", action="store_true",
                    help="use RRSI-style edit budget, shortcut filter and multi-view validation")
    ap.add_argument("--critic-max-tokens", type=int, default=1500)
    ap.add_argument("--critic-style", choices=["default", "nolib", "hypergraph"], default="default",
                    help="nolib: no-NetworkX critic; hypergraph: LLM4Hypergraph sandbox critic")
    ap.add_argument("--example-select", choices=["first", "balanced"], default="first",
                    help="balanced: round-robin critic examples over (task, source split)")
    ap.add_argument("--max-examples", type=int, default=12,
                    help="training cases shown to the critic per round")
    ap.add_argument("--balance-sources", action="store_true",
                    help="split each task's per-round quota evenly over the source splits "
                         "of a mixed pool (e.g. --train-split train,data/gh3/gh3_train_medium)")
    ap.add_argument("--freeze-graph-view", action="store_true",
                    help="ignore graph_view edits proposed by the critic")
    add_model_arguments(ap)
    args = ap.parse_args(argv)

    start = harness_from_arg(args.start)
    actor = build_model(args)
    critic_args = argparse.Namespace(**vars(args))
    critic_args.model = args.critic_model or args.model
    critic_args.base_url = args.critic_base_url or args.base_url
    critic_args.temperature = args.critic_temperature
    critic_args.max_tokens = args.critic_max_tokens
    critic_args.extra_body_env = "GRAPH_HARNESS_CRITIC_EXTRA_BODY"
    critic = build_model(critic_args)
    # A plain split name loads exactly as before; a comma-separated list or a
    # path (with "/") loads a union of splits (see load_pool).
    train = load_pool(args.train_split, args.data_dir, tasks=args.tasks)
    val = load_pool(args.val_split, args.data_dir, tasks=args.tasks)
    config = OptimizerConfig(
        rounds=args.rounds,
        train_per_task=args.train_per_task,
        val_per_task=args.val_per_task,
        max_steps=args.max_steps,
        workers=args.workers,
        seed=args.seed,
        min_gain=args.min_gain,
        critic_temperature=args.critic_temperature,
        rrs=args.rrs,
        max_examples=args.max_examples,
        critic_style=args.critic_style,
        example_select=args.example_select,
        balance_sources=args.balance_sources,
        freeze_graph_view=args.freeze_graph_view,
    )
    try:
        if config.rrs:
            result = optimize_rrs(start, actor, critic, train, val, args.out, config)
        else:
            result = optimize(start, actor, critic, train, val, args.out, config)
    except KeyboardInterrupt:
        print("\ninterrupted; inspect the latest files under " + args.out, file=sys.stderr)
        raise SystemExit(130) from None
    print()
    print(f"best validation accuracy: {result.best_val_accuracy:.3f}")
    print(f"initial validation accuracy: {result.initial_val_accuracy:.3f}")
    print(f"total tokens: {result.total_tokens}")
    print(f"best harness: {Path(result.out_dir) / 'best_harness.json'}")


if __name__ == "__main__":
    main()
