"""The agent harness: prompts, tool protocol, baselines and the interaction loop.

A harness is intentionally just data (system prompt, rules, graph rendering and
limits).  That makes it cheap to save, edit by an optimizer and ablate rule by
rule.  The model talks to the sandbox through either JSON tool calls or
fenced Python blocks, and finishes with ``<answer>[...]</answer>``.
"""

from __future__ import annotations

import json
import re
import statistics
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import networkx as nx

from .context_guard import context_budget, get_token_counter
from .encoding import STYLES
from .evaluate_answer import _answer_text, _parse_scalar, extract_list, to_nodes
from .hypergraph_encoding import HYPERGRAPH_ENCODERS, encode_hypergraph_record
from .jsonutil import loads_relaxed
from .models import ChatResult, Model
from .paper_baselines import PAPER_PROMPT_MODES, apply_paper_prompt_mode
from .csandbox import CSandbox
from .reduction import render_reduced
from .sandbox import PythonSandbox, SandboxLimits, harness_helper_code
from .tasks import get_task

_ANSWER_RE = re.compile(r"<answer>(.*?)</answer>", re.IGNORECASE | re.DOTALL)
_FENCE_RE = re.compile(
    r"```[ \t]*(?P<lang>[A-Za-z0-9_+.-]+)?[ \t]*\r?\n(?P<code>.*?)```",
    re.DOTALL,
)
_BRACKET_RE = re.compile(r"\[([^\[\]]*)\]", re.DOTALL)

TOOL_PROTOCOL_C = """\
## C tool and answer format

You may write C code and compile it with `gcc`. NetworkX is not available. The
working directory contains `graph_io.h`, `graph_io.c`, `graph.txt` and
`params.txt`.

`graph.txt` format: first line `n m`, then `m` lines `u v weight`. Node ids are
integers; `Graph` from `graph_io.h` exposes `n`, `m`, `max_id`, `eu`, `ev`,
`ew`, plus `load_graph()` and `get_param("source")`.

Reply with a ```c fenced block or a JSON call. Minimal example:

```c
#include "graph_io.h"
int main() {
    Graph g = load_graph();
    printf("nodes=%d edges=%d\n", g.n, g.m);
    free_graph(&g);
    return 0;
}
```

{"tool": "run_c", "code": "#include \"graph_io.h\"\nint main(){...}"}

When ready, give the final answer in the task-requested format, e.g.
<answer>[1, 2, 3]</answer>.
"""

TOOL_PROTOCOL = """\
## Tools and answer format

You can run Python in a sandbox. NetworkX is installed. Every code run is a
fresh process in a working directory with these names already defined:

- `G`: a `networkx.Graph` containing the problem graph
- `params`: a dict with task-specific inputs such as `source` and `target`
- `nodes`: the list of node ids

Files you write in the working directory persist between runs. Print a small
amount of output; large outputs are truncated. A bare final expression is
echoed automatically, but calling `print(...)` is safer.

Use a tool by replying with a fenced Python block, for example:

```python
print(G.number_of_nodes())
```

A JSON tool call is also accepted, but it must be valid JSON:

{"tool": "run_python", "code": "print(G.number_of_nodes())"}

When you are ready, finish with the answer in the format the task asks for.
For node-list tasks the default is:

<answer>[1, 2, 3]</answer>

or, equivalently:

{"tool": "answer", "answer": [1, 2, 3]}

For a number, yes/no, label, mapping, or two lists, put that value inside the
tags instead, for example <answer>42</answer> or <answer>yes</answer>.
Use `[]` for a negative node-list answer. Do not invent node ids.
"""


TOOL_PROTOCOL_GRAPH_ONLY = """\
## Tools and answer format (NetworkX graph only, no algorithms)

You can run Python in a sandbox. Every code run is a fresh process with these
names already defined:

- `G`: a `networkx.Graph` containing the problem graph. You may use its data
  structure methods (`G.neighbors(v)`, `G[v]`, `G.adj`, `G.degree`, `G.nodes`,
  `G.edges`, `G.has_edge(u, v)`, `G.subgraph(...)`, `G.number_of_nodes()`).
- `params`: a dict with task-specific inputs such as `source` and `target`
- `nodes`: the list of node ids

**NetworkX algorithm functions are disabled** (for example `nx.shortest_path`,
`nx.connected_components`, `nx.find_cliques`, `nx.diameter`, `nx.find_cycle`);
calling them raises an error. Write your own BFS/DFS/union-find/search using the
graph methods above and the Python standard library. Print a small amount of
output. Use a tool by replying with a fenced Python block:

```python
print(G.number_of_nodes(), list(G.neighbors(nodes[0]))[:5])
```

When ready, give the answer in the task-requested format, for example
<answer>[1, 2, 3]</answer>. Use `[]` for a negative node-list answer.
"""


TOOL_PROTOCOL_NOLIB = """\
## Tools and answer format (no NetworkX)

You can run Python in a sandbox, but **NetworkX is not installed**. A code run
is a fresh process with these names already defined:

- `adj`: a dict mapping each node to the list of its neighbours
- `edge_list`: a list of `(u, v)` pairs
- `params`: a dict with task-specific inputs such as `source` and `target`
- `nodes`: the list of node ids

Write your own BFS/DFS/union-find if needed. Print a small amount of output.
Use a tool by replying with a fenced Python block:

```python
print(len(adj), nodes[:5])
```

When ready, give the answer in the task-requested format, for example
<answer>[1, 2, 3]</answer>.
"""

C_LIBRARY_NOTE = """\
## C graph library

In addition to `graph_io.h`, the sandbox provides `graph_algos.h` with:

- `int ga_components(const Graph *g, int *comp)` -> number of components
- `int ga_has_cycle(const Graph *g)` -> 1 if the graph has a cycle
- `int ga_diameter(const Graph *g)` -> unweighted diameter
- `int ga_max_clique(const Graph *g, int *out, int cap)` -> clique size
- `int ga_max_independent_set(const Graph *g, int *out, int cap)` -> IS size
- `int ga_min_vertex_cover(const Graph *g, int *out, int cap)` -> cover size
- `int ga_find_cycle(const Graph *g, int *out, int cap)` -> nodes of one cycle
  in visiting order written to `out`; returns their count (0 = no cycle)
- `int ga_shortest_path(const Graph *g, int s, int t, int *out, int cap)` ->
  path s..t (fewest edges) written to `out`; returns its node count (-1 = unreachable)
- `int ga_diameter_path(const Graph *g, int *out, int cap)` -> one longest
  shortest path written to `out`; returns its node count (-1 = disconnected)

`out` arrays hold real node ids. Include both headers and compile with `#include "graph_algos.h"`.
"""

@dataclass
class Harness:
    """A frozen, serializable agent configuration."""

    name: str
    system_prompt: str
    rules: list[str] = field(default_factory=list)
    graph_view: str = "summary"
    max_steps: int = 8
    tool_timeout_s: float = 30.0
    memory_mb: int = 2048
    max_output_bytes: int = 16_000
    temperature: float = 0.0
    allow_tools: bool = True
    tool_backend: str = "python"
    tool_preamble: str = ""
    block_networkx: bool = False
    networkx_graph_only: bool = False
    c_library: bool = False
    notes: str = ""
    # --- scale components (all default off; omitted from to_dict() when off,
    # so the hashes of existing harnesses and run directories are unchanged) ---
    # context_guard: measure each request against the context window; text
    #   views fall back to `summary` (tools) or `reduced` (no tools), else a
    #   clean "context_overflow" result.  See context_guard.py.
    context_guard: bool = False
    context_budget_tokens: int = 0          # 0 = max_model_len - max_tokens - margin
    reduced_style: str = "adjacency_list"   # text style used by the `reduced` view
    # answer_file: sandbox save_answer(value) + <answer>file</answer>; answer.json
    #   is also used when the final typed answer is missing or unparseable.
    answer_file: bool = False
    # size_aware: n, m and the time/output budget in the prompt, scalable recipes,
    #   and v2's "use a heuristic on large graphs" style rules removed.
    size_aware: bool = False
    # never_empty: last-step warning, truncation/format re-prompts, a second
    #   final-answer turn, then fallback to the saved answer / last printed list.
    never_empty: bool = False
    # verify_helpers: check_path/check_cycle/check_clique/check_components/
    #   check_diameter_path in the sandbox (feasibility only) + a rule to use them.
    verify_helpers: bool = False
    # --- gh3 T4 component fields (all default off; omitted from to_dict() when
    # at their defaults, so existing harness hashes are unchanged) ---
    # max_tokens: per-reply token budget sent with every request (0 = the
    #   model client's --max-tokens).  The context-guard budget uses it too.
    max_tokens: int = 0
    # enable_thinking: Qwen3 reasoning mode (request-level
    #   chat_template_kwargs).  The <think> part is never parsed for code or
    #   answers and is not kept in later turns; it is logged per step.
    enable_thinking: bool = False
    # plan_first: the first reply must start with a short plan (problem type,
    #   size, algorithm, complexity) before any code.
    plan_first: bool = False
    # example_trajectory: one short solved example (on a training problem),
    #   shown at the end of the system prompt.
    example_trajectory: str = ""
    # text_view_max_nodes: with a text graph_view, the text is shown only for
    #   graphs with at most this many nodes (summary view above); 0 = always.
    text_view_max_nodes: int = 0
    # n_samples / vote / sample_temperature: self-consistency.  Attempt 1 uses
    #   `temperature`, attempts 2..n use `sample_temperature`.  vote:
    #   "majority"  most common readable answer (ties -> earliest attempt);
    #   "verified"  ground-truth-free feasibility check + task objective
    #               (see verify_candidate), then majority;
    #   "retry"     stop at the first attempt that passes the check, else
    #               pick the best of the n attempts as in "verified".
    n_samples: int = 1
    vote: str = "verified"
    sample_temperature: float = 0.7
    # nolib_hint: with block_networkx, the summary-view hint names the objects
    #   that really exist (`adj`, `edge_list`, `nodes`, `params`) instead of `G`.
    nolib_hint: bool = False
    # paper_prompt_mode: LLM4Hypergraph paper prompting strategy
    #   ("", "zero_hyper_cot", "few_shot", "cot", "cot_hyper_bag").
    paper_prompt_mode: str = ""

    def __post_init__(self):
        if self.graph_view not in {"summary", "reduced", *STYLES, *HYPERGRAPH_ENCODERS}:
            raise ValueError(f"unknown graph_view {self.graph_view!r}")
        if self.max_steps < 1:
            raise ValueError("max_steps must be positive")
        if not self.allow_tools and self.graph_view == "summary":
            raise ValueError("allow_tools=False needs a text graph view "
                             "(edge_list, adjacency_list, reduced, or LLM4Hypergraph encoding)")
        if self.paper_prompt_mode not in PAPER_PROMPT_MODES:
            raise ValueError(f"unknown paper_prompt_mode {self.paper_prompt_mode!r}; expected {sorted(PAPER_PROMPT_MODES)}")
        if self.tool_backend not in {"python", "c"}:
            raise ValueError(f"unknown tool_backend {self.tool_backend!r}")
        if self.block_networkx and self.networkx_graph_only:
            raise ValueError("block_networkx and networkx_graph_only are mutually exclusive")
        if self.reduced_style not in STYLES:
            raise ValueError(f"unknown reduced_style {self.reduced_style!r}")
        if (self.answer_file or self.verify_helpers) and (
                not self.allow_tools or self.tool_backend != "python"):
            raise ValueError("answer_file and verify_helpers need the Python tool")
        if self.context_budget_tokens < 0:
            raise ValueError("context_budget_tokens must be >= 0")
        if self.max_tokens < 0:
            raise ValueError("max_tokens must be >= 0 (0 = client default)")
        if self.text_view_max_nodes < 0:
            raise ValueError("text_view_max_nodes must be >= 0")
        if self.n_samples < 1:
            raise ValueError("n_samples must be >= 1")
        if self.vote not in VOTE_MODES:
            raise ValueError(f"unknown vote {self.vote!r}; use one of {sorted(VOTE_MODES)}")

    def chat_kwargs(self) -> dict:
        """Extra request fields for this harness ({} for older harnesses)."""
        kwargs: dict = {}
        if self.max_tokens:
            kwargs["max_tokens"] = int(self.max_tokens)
        if self.enable_thinking:
            kwargs["chat_template_kwargs"] = {"enable_thinking": True}
        return kwargs

    def view_for(self, record: dict) -> str:
        """The graph view requested for ``record`` (text_view_max_nodes applied)."""
        if (self.text_view_max_nodes and self.graph_view in {*STYLES, *HYPERGRAPH_ENCODERS}
                and self.allow_tools and not record.get("graphs")
                and len(record["graph"]["nodes"]) > self.text_view_max_nodes):
            return "summary"
        return self.graph_view

    def effective_rules(self) -> list[str]:
        """The rules shown to the model, after the scale components are applied."""
        rules = [r.strip() for r in self.rules if str(r).strip()]
        if self.size_aware:
            if self.block_networkx or self.networkx_graph_only:
                # The NetworkX recipes would be wrong without the library: keep
                # only the generic scaling rule (+ the per-problem scale hint).
                rules = rules + [SIZE_AWARE_RULES[0]]
            else:
                rules = [r for r in rules if r not in _SIZE_AWARE_DROPS] + list(SIZE_AWARE_RULES)
        if self.verify_helpers:
            rules.append(VERIFY_RULE)
        if self.never_empty:
            rules.append(NEVER_EMPTY_RULE)
        return rules

    def sandbox_helper_code(self) -> str:
        if not self.allow_tools or self.tool_backend != "python":
            return ""
        return harness_helper_code(save_answer=self.answer_file, verify=self.verify_helpers)

    def system_message(self) -> str:
        parts = [self.system_prompt.strip()]
        rules = self.effective_rules()
        if rules:
            parts.append("Rules:\n" + "\n".join(f"{i}. {rule}" for i, rule in enumerate(rules, 1)))
        if self.tool_preamble:
            parts.append("Helper code already loaded in the sandbox:\n```python\n"
                         + self.tool_preamble.strip() + "\n```")
        if self.allow_tools:
            if self.block_networkx:
                parts.append(TOOL_PROTOCOL_NOLIB.strip())
            elif self.networkx_graph_only:
                parts.append(TOOL_PROTOCOL_GRAPH_ONLY.strip())
            elif self.tool_backend == "c":
                parts.append(TOOL_PROTOCOL_C.strip())
                if self.c_library:
                    parts.append(C_LIBRARY_NOTE.strip())
            else:
                parts.append(TOOL_PROTOCOL.strip())
            if self.answer_file and self.tool_backend == "python":
                parts.append(ANSWER_FILE_PROTOCOL.strip())
            if self.verify_helpers and self.tool_backend == "python":
                parts.append(VERIFY_PROTOCOL.strip())
        else:
            parts.append(
                "## No tools\nYou cannot run code or call tools for this task. "
                "Read the graph text carefully and reason directly. Give the "
                "final answer in the requested format."
            )
        if self.example_trajectory.strip():
            parts.append(EXAMPLE_HEADER + "\n\n" + self.example_trajectory.strip())
        return "\n\n".join(p for p in parts if p)

    def render_view(self, record: dict, view: str | None = None,
                    style: str | None = None) -> tuple[str, dict | None]:
        """Graph text for ``view`` plus reduction statistics (``reduced`` only)."""
        view = view or self.graph_view
        if view == "reduced":
            style = style or self.reduced_style
            if record.get("graphs"):  # two-graph tasks: no reduction applies
                return render_graph(record, style), None
            return render_reduced(record, style)
        return render_graph(record, view), None

    def user_message(self, record: dict, view: str | None = None,
                     graph_text: str | None = None) -> str:
        view = view or self.graph_view
        if graph_text is None:
            graph_text, _ = self.render_view(record, view)
        question = record["question"].strip()
        is_hg = (
            "hyperedges" in record.get("graph", {})
            or bool(record.get("graphs") and "hyperedges" in record["graphs"][0])
        )
        if not self.allow_tools and is_hg:
            hint = ("Tools are disabled. Reason directly from the hypergraph description "
                    "above and give the final answer.")
        elif self.tool_backend == "c":
            hint = ("Use the C tool (`run_c`). The graph is in `graph.txt`; "
                    "include `graph_io.h` and compile with gcc.")
        elif record.get("graphs") and is_hg:
            hint = ("The two hypergraphs are available in the sandbox as `hyperedges1`, `hyperedges2` "
                    "(lists of vertex lists), `hyperedge_map1`, `hyperedge_map2` (dicts `{name: vertices}`), "
                    "and their pairwise clique-expansion NetworkX graphs `G1`, `G2` (with `G = G1`). "
                    "Use `run_python` to inspect or compute the answer.")
        elif record.get("graphs"):
            hint = ("The two graphs are available as `G1` and `G2` (and also `G` = G1) "
                    "in the sandbox. Use `run_python` to inspect or compute the answer.")
        elif is_hg and view == "summary":
            hint = ("The full hyperedge list is not shown. Use the `run_python` tool to inspect "
                    "`hyperedges` (list of vertex lists), `hyperedge_names`, `hyperedge_map` "
                    "(dict `{name: vertices}`), `nodes`, `params`, and clique-expansion `G`, "
                    "or compute the answer.")
        elif is_hg:
            hint = ("Use the `run_python` tool with `hyperedges`, `hyperedge_map`, `nodes`, "
                    "`params`, and `G` to check or compute the answer.")
        elif view == "summary" and self.nolib_hint and self.block_networkx:
            hint = ("The full edge list is not shown. Use the `run_python` tool to inspect "
                    "`adj`, `edge_list`, `nodes` and `params`, or to compute the answer.")
        elif view == "summary":
            hint = ("The full edge list is not shown. Use the `run_python` tool to inspect "
                    "`G` or compute the answer.")
        else:
            hint = "Use the `run_python` tool to check or compute the answer."
        if self.size_aware and self.allow_tools and not record.get("graphs"):
            g = record["graph"]
            scale_desc = (f"{len(g['nodes'])} vertices, {len(g['hyperedges'])} hyperedges"
                          if is_hg else f"{len(g['nodes'])} nodes, {len(g['edges'])} edges")
            hint += (f"\n\nScale: {scale_desc}. Each code "
                     f"run is killed after {self.tool_timeout_s:g} s and output beyond "
                     f"{self.max_output_bytes // 1000} KB is cut off, so use scalable "
                     "algorithms and print summaries, not full lists.")
        if self.plan_first:
            hint += "\n\n" + PLAN_FIRST_HINT
        if self.paper_prompt_mode:
            return apply_paper_prompt_mode(
                graph_text,
                question,
                hint,
                answer_instruction(record),
                record,
                view,
                self.paper_prompt_mode,
            )
        return (f"## Graph\n{graph_text}\n\n## Task\n{question}\n\n{hint}\n\n"
                f"{answer_instruction(record)}")

    def sandbox_limits(self) -> SandboxLimits:
        return SandboxLimits(
            timeout_s=self.tool_timeout_s,
            cpu_seconds=max(1, int(round(self.tool_timeout_s))),
            memory_mb=self.memory_mb,
            max_output_bytes=self.max_output_bytes,
        )

    def to_dict(self) -> dict:
        return {
            "version": 1,
            "name": self.name,
            "system_prompt": self.system_prompt,
            "rules": list(self.rules),
            "graph_view": self.graph_view,
            "max_steps": self.max_steps,
            "tool_timeout_s": self.tool_timeout_s,
            "memory_mb": self.memory_mb,
            "max_output_bytes": self.max_output_bytes,
            "temperature": self.temperature,
            "allow_tools": self.allow_tools,
            "tool_backend": self.tool_backend,
            "tool_preamble": self.tool_preamble,
            "block_networkx": self.block_networkx,
            "c_library": self.c_library,
            "notes": self.notes,
            # Only present when enabled, so existing harness hashes (and
            # resumable run directories) are unchanged.
            **({"networkx_graph_only": True} if self.networkx_graph_only else {}),
            **{k: getattr(self, k) for k, default in _OPTIONAL_FIELDS.items()
               if getattr(self, k) != default},
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Harness":
        allowed = {
            "name", "system_prompt", "rules", "graph_view", "max_steps",
            "tool_timeout_s", "memory_mb", "max_output_bytes", "temperature",
            "allow_tools", "tool_backend", "tool_preamble", "block_networkx",
            "networkx_graph_only", "c_library", "notes", *_OPTIONAL_FIELDS,
        }
        kwargs = {k: v for k, v in data.items() if k in allowed}
        kwargs.setdefault("name", "harness")
        kwargs.setdefault("system_prompt", "")
        kwargs["rules"] = [str(r) for r in kwargs.get("rules") or []]
        return cls(**kwargs)

    def copy(self, **changes: Any) -> "Harness":
        data = self.to_dict()
        data.pop("version", None)
        data.update(changes)
        return Harness.from_dict(data)

    def without_rule(self, index: int) -> "Harness":
        if not 0 <= index < len(self.rules):
            raise IndexError(index)
        rules = [r for i, r in enumerate(self.rules) if i != index]
        return self.copy(rules=rules, name=f"{self.name}-no-rule-{index}")

    def save(self, path: str | Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=2) + "\n", encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "Harness":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


# Fields added for the scale experiments (E16/E17).  They appear in to_dict()
# only when they differ from these defaults.
_OPTIONAL_FIELDS = {
    "context_guard": False,
    "context_budget_tokens": 0,
    "reduced_style": "adjacency_list",
    "answer_file": False,
    "size_aware": False,
    "never_empty": False,
    "verify_helpers": False,
    # gh3 T4 components
    "max_tokens": 0,
    "enable_thinking": False,
    "plan_first": False,
    "example_trajectory": "",
    "text_view_max_nodes": 0,
    "n_samples": 1,
    "vote": "verified",
    "sample_temperature": 0.7,
    "nolib_hint": False,
    "paper_prompt_mode": "",
}

VOTE_MODES = frozenset({"majority", "verified", "retry"})

EXAMPLE_HEADER = ("## Worked example\n\nA solved example on a different graph and task. "
                  "It shows the workflow only; your graph, task and numbers differ.")

PLAN_FIRST_HINT = (
    "Start your first reply with a short plan (at most four lines) before any code:\n"
    "Problem: <task type>. Size: <n nodes, m edges>. Algorithm: <method>. "
    "Complexity: <big-O, and why it fits the time limit>.\n"
    "Then write the code in the same reply."
)

BASELINE_A = Harness(
    name="baseline_a",
    system_prompt=(
        "You are a graph reasoning assistant. Solve the problem accurately. "
        "You may use Python with NetworkX in the sandbox. Use the tools when "
        "they help, then give the final answer in the required format."
    ),
    rules=[],
    graph_view="summary",
    notes="Minimal zero-shot harness: protocol plus raw tools, no strategy.",
)

_BASELINE_B_PROMPT = (
    "You are an expert graph algorithms engineer. You solve graph problems by "
    "writing and running code, never by guessing from a node's numeric label."
)

_BASELINE_B_RULES = [
    "Use the NetworkX `G` object directly; never infer edges or distances from node ids.",
    "Prefer exact library routines: nx.shortest_path, nx.connected_components, "
    "nx.find_cycle, nx.is_connected and nx.diameter.",
    "For maximum clique, run exact search only when the graph is small; on large "
    "graphs use a heuristic and verify that every returned pair is adjacent.",
    "Check feasibility before answering: path endpoints and edges, one representative "
    "per connected component, cycle closure, clique pairwise adjacency, or diameter distance.",
    "Keep sandbox output short: print only the result, its length/size, and a small check.",
    "If code times out or errors, change the algorithm instead of rerunning it unchanged.",
    "Put only the final node list inside <answer></answer>; use [] for a negative answer.",
]

BASELINE_B = Harness(
    name="baseline_b",
    system_prompt=_BASELINE_B_PROMPT,
    rules=_BASELINE_B_RULES,
    graph_view="summary",
    notes="Human expert harness with explicit graph-algorithm best practices.",
)

# Baseline B v2 was written after inspecting the first Qwen3-4B pilot failures.
# The original baseline_b is kept unchanged so those pilot results stay
# reproducible.  The additions are general task recipes, not dataset facts.
_BASELINE_B_V2_RULES = _BASELINE_B_RULES + [
    "For connected components, print `list(nx.connected_components(G))` and "
    "return one node from each component.",
    "For diameter, find a pair of nodes whose shortest-path distance equals the "
    "diameter (for example with nx.all_pairs_shortest_path_length), then return "
    "nx.shortest_path between that pair. Do not index the node list by distance.",
    "Always call print(...) on the value you need. The sandbox also echoes a "
    "bare final expression, but explicit output is safer.",
    "For maximum clique on small graphs, print `nx.max_weight_clique(G, weight=None)` "
    "and return the clique; on large graphs use a verified heuristic.",
    "Once a successful run prints a feasible result, stop and give that result in "
    "<answer> tags; do not rerun identical code.",
    "Never filter, sort, or index nodes by numeric value; node ids are arbitrary "
    "and may be larger than the graph size.",
    "Materialize NetworkX generators with list(...) or dict(...) before iterating "
    "them more than once; exhausted generators silently produce empty results.",
]

BASELINE_B_V2 = Harness(
    name="baseline_b_v2",
    system_prompt=_BASELINE_B_PROMPT,
    rules=_BASELINE_B_V2_RULES,
    graph_view="summary",
    notes="Baseline B plus explicit connected-components, diameter-witness and print rules.",
)

# --------------------------------------------------------------------------
# scale-aware components (baseline_c_scale, E16)
# --------------------------------------------------------------------------

# v2 rules that break on 500-2000 node graphs: "use a heuristic on large graphs"
# makes the model give up on max clique (exact search on the k-core is fast),
# all-pairs distances time out / run out of memory for diameter, and printing
# every component overflows the 16 KB output cap.  size_aware hides them.
_SIZE_AWARE_DROPS = frozenset({
    _BASELINE_B_RULES[2],        # max clique: heuristic on large graphs
    _BASELINE_B_V2_RULES[7],     # print list(nx.connected_components(G))
    _BASELINE_B_V2_RULES[8],     # diameter via all_pairs_shortest_path_length
    _BASELINE_B_V2_RULES[10],    # max clique: heuristic on large graphs
})
assert "heuristic" in _BASELINE_B_RULES[2] and "heuristic" in _BASELINE_B_V2_RULES[10]
assert "connected_components" in _BASELINE_B_V2_RULES[7]
assert "all_pairs" in _BASELINE_B_V2_RULES[8]

SIZE_AWARE_RULES = [
    "Graphs can have thousands of nodes. Each code run has a hard time limit and an "
    "output cap (stated in the task), so use algorithms that scale (BFS/DFS-style "
    "near-linear work) and print counts, lengths and short previews, never full "
    "node lists or full component lists.",
    "Shortest path: `nx.shortest_path(G, s, t)` is a fast BFS; catch "
    "`nx.NetworkXNoPath` and answer [] when no path exists.",
    "Connected components: `reps = [next(iter(c)) for c in nx.connected_components(G)]`; "
    "print only `len(reps)` and a few items, and return one node per component.",
    "Cycle detection: `edges = nx.find_cycle(G)` searches all components; answer the "
    "nodes `[u for u, v in edges]` (node ids, not edge pairs). `nx.NetworkXNoCycle` "
    "means the answer is []. Shrinking to `nx.k_core(G, 2)` first is safe.",
    "Diameter: never compute all-pairs distances. Use "
    "`u = nx.periphery(G, usebounds=True)[0]`, "
    "`dist = nx.single_source_shortest_path_length(G, u)`, `v = max(dist, key=dist.get)`, "
    "`path = nx.shortest_path(G, u, v)`; `len(path) - 1` equals "
    "`nx.diameter(G, usebounds=True)`.",
    "Maximum clique: never settle for a heuristic or a small clique; exact search is "
    "fast on sparse graphs after pruning. If `lb` is the size of a clique you already "
    "have, every clique of size >= lb lies in `C = nx.k_core(G, lb - 1)`; run the exact "
    "`nx.max_weight_clique(C, weight=None)` (or `max(nx.find_cliques(C), key=len)`) and "
    "answer that clique.",
]

VERIFY_RULE = (
    "Before answering, print the matching sandbox check for your candidate "
    "(check_path for shortest paths, check_diameter_path for diameter, check_cycle, "
    "check_clique, check_components) and fix the answer if it reports INVALID."
)

NEVER_EMPTY_RULE = (
    "Always finish with an answer. If code keeps timing out or you are running out "
    "of steps, give the best feasible answer you already have."
)

ANSWER_FILE_PROTOCOL = """\
## Submitting long answers

The sandbox also defines `save_answer(value)`. It stores `value` (a list of node
ids, a number, or yes/no) as your answer in `answer.json` and prints a short
confirmation. Your replies are limited to a few hundred tokens, so long node
lists get cut off. For any answer with more than about 20 nodes, compute it in
code, call `save_answer(answer)`, and then reply with exactly

<answer>file</answer>

to submit the saved value. It is scored exactly as if you had typed it.
"""

VERIFY_PROTOCOL = """\
## Answer checks

The sandbox defines feasibility checks that return a short string:
`check_path(nodes, source, target)`, `check_diameter_path(nodes)` (a shortest
path between its own end points), `check_cycle(nodes)`, `check_clique(nodes)`
(pairwise adjacency only, not maximality) and `check_components(reps)` (distinct
components only, not completeness). They do not tell you whether an answer is
optimal or complete.

Each check returns a string that starts with `"VALID: "` or `"INVALID: "`
followed by a short explanation, for example `"VALID: a cycle with 20 nodes"`.
Test the result with `.startswith("VALID")`, never with `==`.
"""

BASELINE_C_SCALE = Harness(
    name="baseline_c_scale",
    system_prompt=_BASELINE_B_PROMPT,
    rules=list(_BASELINE_B_V2_RULES),
    graph_view="summary",
    context_guard=True,
    answer_file=True,
    size_aware=True,
    never_empty=True,
    verify_helpers=True,
    notes=("baseline_b_v2 + scale components (answer_file, size_aware, never_empty, "
           "verify_helpers) + context guard; flip one flag to ablate a component."),
)

HG_BASELINE_A = Harness(
    name="hg_baseline_a",
    system_prompt=(
        "You are a hypergraph reasoning assistant. Solve the problem accurately "
        "from the hypergraph description and give the final answer in the required format."
    ),
    rules=[],
    graph_view="N-Set",
    allow_tools=False,
    max_steps=2,
    context_guard=True,
    notes="Hypergraph text-only baseline (LLM4Hypergraph N-Set encoding, no tools).",
)

_HG_BASELINE_B_PROMPT = (
    "You are an expert hypergraph algorithms engineer. You solve hypergraph problems "
    "by writing and running Python code in the sandbox, never by guessing from vertex or hyperedge labels."
)

_HG_BASELINE_B_V2_RULES = [
    "Use the sandbox hypergraph objects (`hyperedges`, `hyperedge_map`, `hyperedge_names`, `nodes`, `params`; "
    "for two-hypergraph tasks `hyperedges1`, `hyperedges2`, `hyperedge_map1`, `hyperedge_map2`) directly; "
    "never infer hyperedges or distances from vertex or hyperedge labels.",
    "Note that `G` (or `G1`, `G2`) is only the pairwise clique-expansion graph, which loses high-order "
    "hyperedge structure; always use `hyperedges` / `hyperedge_map` for hyperedge counts, vertex degrees, "
    "hyperedge degrees, containment, shared vertices, shortest hyperedge-hop paths, and isomorphism.",
    "For hypergraph shortest path or reachability, run BFS over hyperedge hops (one step traverses from "
    "vertex u to all vertices sharing at least one hyperedge with u), returning -1 when unreachable.",
    "For hyperedge containment, vertex-set membership, or shared vertices, convert hyperedges to Python `set`s "
    "and check exact subset or intersection relations.",
    "For hypergraph isomorphism between H and G, compare vertex/hyperedge counts, sorted hyperedge sizes, "
    "and sorted vertex degrees first; if they match, check isomorphism on the bipartite vertex-hyperedge "
    "incidence graph preserving node kind (vertex vs hyperedge).",
    "Check feasibility and output format before answering: verify node ids exist in `nodes`, sort node-list "
    "answers cleanly, and use [] for empty node-list answers.",
    "Keep sandbox output short: print only the result, its length/size, and a small check.",
    "Always call print(...) on the value you need. Once a successful run prints the result, stop and give "
    "that result in <answer>...</answer> tags; do not rerun identical code.",
    "If code times out or errors, change the algorithm instead of rerunning it unchanged.",
    "Never filter, sort, or index vertices or hyperedges by assuming contiguous numeric ids; always iterate "
    "over `nodes` and `hyperedges`.",
]

HG_BASELINE_B_V2 = Harness(
    name="hg_baseline_b_v2",
    system_prompt=_HG_BASELINE_B_PROMPT,
    rules=_HG_BASELINE_B_V2_RULES,
    graph_view="summary",
    notes="Hypergraph adaptation of baseline_b_v2 with Python sandbox hyperedge variables and hypergraph rules.",
)


def _paper_harness(name: str, graph_view: str, paper_prompt_mode: str, notes: str) -> Harness:
    return Harness(
        name=name,
        system_prompt=(
            "You are a hypergraph reasoning assistant. Solve the problem accurately "
            "from the hypergraph description and give the final answer in the required format."
        ),
        rules=[],
        graph_view=graph_view,
        allow_tools=False,
        max_steps=2,
        context_guard=True,
        paper_prompt_mode=paper_prompt_mode,
        notes=notes,
    )


HG_PAPER_ZERO_HYPER_COT_HO_INC = _paper_harness(
    "hg_paper_zero_hyper_cot_ho_inc",
    "HO-Inc",
    "zero_hyper_cot",
    "LLM4Hypergraph #1 best paper config (ZERO-HYPER-COT v3 + HO-Inc, 85.11% in Feng et al. 2025).",
)
HG_PAPER_ZERO_HYPER_COT_HO_NEIGH = _paper_harness(
    "hg_paper_zero_hyper_cot_ho_neigh",
    "HO-Neigh",
    "zero_hyper_cot",
    "LLM4Hypergraph #2 paper config (ZERO-HYPER-COT v3 + HO-Neigh, 80.64% in Feng et al. 2025).",
)
HG_PAPER_ZERO_HYPER_COT_N_SET = _paper_harness(
    "hg_paper_zero_hyper_cot_n_set",
    "N-Set",
    "zero_hyper_cot",
    "LLM4Hypergraph ZERO-HYPER-COT v3 + N-Set (75.34% in Feng et al. 2025).",
)
HG_PAPER_COT_HYPER_BAG_HO_INC = _paper_harness(
    "hg_paper_cot_hyper_bag_ho_inc",
    "HO-Inc",
    "cot_hyper_bag",
    "LLM4Hypergraph #3 14-task config (COT-HYPER-BAG + HO-Inc, 79.24% in Feng et al. 2025).",
)
HG_PAPER_COT_HYPER_BAG_N_SET = _paper_harness(
    "hg_paper_cot_hyper_bag_n_set",
    "N-Set",
    "cot_hyper_bag",
    "LLM4Hypergraph #1 15-task / #4 14-task config (COT-HYPER-BAG + N-Set, 79.36%/78.80% in Feng et al. 2025).",
)
HG_PAPER_ZERO_HYPER_COT_LO_INC = _paper_harness(
    "hg_paper_zero_hyper_cot_lo_inc",
    "LO-Inc",
    "zero_hyper_cot",
    "LLM4Hypergraph Low-Order language representative (ZERO-HYPER-COT v3 + LO-Inc, 66.27% in Feng et al. 2025).",
)

HARNESSES = {
    h.name: h
    for h in (
        BASELINE_A,
        BASELINE_B,
        BASELINE_B_V2,
        BASELINE_C_SCALE,
        HG_BASELINE_A,
        HG_BASELINE_B_V2,
        HG_PAPER_ZERO_HYPER_COT_HO_INC,
        HG_PAPER_ZERO_HYPER_COT_HO_NEIGH,
        HG_PAPER_ZERO_HYPER_COT_N_SET,
        HG_PAPER_COT_HYPER_BAG_HO_INC,
        HG_PAPER_COT_HYPER_BAG_N_SET,
        HG_PAPER_ZERO_HYPER_COT_LO_INC,
    )
}


def get_harness(name_or_path: str) -> Harness:
    """Look up a built-in harness or load a saved checkpoint from JSON."""
    path = Path(name_or_path)
    if path.exists():
        return Harness.load(path)
    try:
        return HARNESSES[name_or_path].copy()
    except KeyError:
        raise KeyError(
            f"unknown harness {name_or_path!r}; built-ins: {sorted(HARNESSES)} "
            "or pass a path to a harness JSON file"
        ) from None


def _summary_from_graph_json(g: dict) -> str:
    if "hyperedges" in g:
        nodes = g["nodes"]
        hes = g["hyperedges"]
        n = len(nodes)
        m_he = len(hes)
        if n == 0:
            return "The hypergraph is empty."
        arities = [len(e) for e in hes]
        v_deg = Counter(v for e in hes for v in e)
        degrees = [v_deg.get(v, 0) for v in nodes]
        names = g.get("hyperedge_names") or [f"e{i}" for i in range(m_he)]
        arity_str = (
            f"min {min(arities)}, median {statistics.median(arities):g}, "
            f"mean {statistics.fmean(arities):.2f}, max {max(arities)}"
            if arities else "none"
        )
        he_range = f" ({names[0]}..{names[-1]})" if names else ""
        return (
            f"Undirected hypergraph with {n} vertices ({nodes[0]}..{nodes[-1]}) "
            f"and {m_he} hyperedges{he_range}.\n"
            f"Hyperedge arity (size): {arity_str}.\n"
            f"Vertex hyperedge-degree: min {min(degrees)}, median {statistics.median(degrees):g}, "
            f"mean {statistics.fmean(degrees):.2f}, max {max(degrees)}; "
            f"isolated vertices: {sum(d == 0 for d in degrees)}.\n"
            f"Pairwise clique expansion has {len(g['edges'])} edges. "
            "Vertex and hyperedge ids are arbitrary labels."
        )
    G = nx.DiGraph() if g.get("directed") else nx.Graph()
    G.add_nodes_from(g["nodes"])
    G.add_edges_from(tuple(e) for e in g["edges"])
    for u, v, attrs in g.get("edge_attrs", []):
        G.edges[u, v].update(attrs)
    n = G.number_of_nodes()
    m = G.number_of_edges()
    if n == 0:
        return "The graph is empty."
    degrees = [d for _, d in G.degree()]
    density = (2.0 * m / (n * (n - 1))) if n > 1 else 0.0
    weighted = " weighted" if any("weight" in d for _, _, d in G.edges(data=True)) else ""
    directed = "directed" if G.is_directed() else "undirected"
    return (
        f"{directed.capitalize()}{weighted} graph with {n} nodes and {m} edges "
        f"(density {density:.4g}).\n"
        f"Degree: min {min(degrees)}, median {statistics.median(degrees):g}, "
        f"mean {statistics.fmean(degrees):.2f}, max {max(degrees)}; "
        f"isolated nodes: {sum(d == 0 for d in degrees)}.\n"
        "Node ids are arbitrary labels."
    )


def answer_instruction(record: dict) -> str:
    try:
        kind = get_task(record["task"]).answer_kind
    except KeyError:
        kind = "nodes"
    examples = {
        "nodes": "<answer>[a, b, c]</answer>",
        "number": "<answer>42</answer>",
        "boolean": "<answer>yes</answer> or <answer>no</answer>",
        "string": "<answer>label</answer>",
        "mapping": "<answer>[0, 1, 2]</answer>",
        "two_lists": "<answer>[0, 1, 2], [2, 3, 4]</answer>",
    }
    return ("Answer format for this task: " + examples.get(kind, examples["nodes"]))


def graph_summary(record: dict) -> str:
    """Structural statistics that do not reveal any task answer."""
    if record.get("graphs"):
        labels = record.get("graph_labels") or ["A", "B"]
        return "\n\n".join(
            f"Graph {label}:\n{_summary_from_graph_json(g)}"
            for label, g in zip(labels, record["graphs"])
        )
    return _summary_from_graph_json(record["graph"])


def render_graph(record: dict, view: str = "summary") -> str:
    if view == "summary":
        return graph_summary(record)
    if view in HYPERGRAPH_ENCODERS:
        return encode_hypergraph_record(record, view)
    if record.get("graphs"):
        labels = record.get("graph_labels") or ["A", "B"]
        parts = []
        for label, g in zip(labels, record["graphs"]):
            parts.append(f"Graph {label}:\n" + STYLES[view]({"graph": g}))
        return "\n\n".join(parts)
    try:
        return STYLES[view](record)
    except KeyError:
        raise ValueError(f"unknown graph view {view!r}") from None


# --------------------------------------------------------------------------
# response parsing
# --------------------------------------------------------------------------

@dataclass
class Action:
    kind: str  # "code", "answer", "none"
    code: str | None = None
    answer: str | None = None
    note: str = ""


def _balanced_json_objects(text: str) -> list[tuple[int, int, dict]]:
    """Find JSON objects outside fenced code blocks, left to right."""
    fenced = [(m.start(), m.end()) for m in _FENCE_RE.finditer(text)]

    def inside_fence(pos: int) -> bool:
        return any(start <= pos < end for start, end in fenced)

    found = []
    i = 0
    while i < len(text):
        if text[i] != "{" or inside_fence(i):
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
                        chunk = text[i:j + 1]
                        try:
                            value = loads_relaxed(chunk)
                        except json.JSONDecodeError:
                            pass
                        else:
                            if isinstance(value, dict) and "tool" in value:
                                found.append((i, j + 1, value))
                        i = j
                        break
        i += 1
    return found


def _format_answer(value: Any) -> str:
    if isinstance(value, str):
        text = value.strip()
        if text.startswith("[") and text.endswith("]"):
            return f"<answer>{text}</answer>"
        return f"<answer>[{text}]</answer>"
    if isinstance(value, bool):
        return "<answer>[]</answer>" if not value else "<answer>[true]</answer>"
    try:
        inner = ", ".join(str(v) for v in value)
    except TypeError:
        inner = str(value)
    return f"<answer>[{inner}]</answer>"


def parse_action(response: str) -> Action:
    """Pick the last meaningful action in a model response."""
    candidates: list[tuple[int, Action]] = []

    for match in _ANSWER_RE.finditer(response):
        candidates.append((match.start(), Action("answer", answer=match.group(0).strip())))

    for match in _FENCE_RE.finditer(response):
        lang = (match.group("lang") or "").lower()
        code = match.group("code")
        if lang in {"python", "py", "python3", "c", "cpp", "c11", ""}:
            candidates.append((match.start(), Action("code", code=code)))
        elif lang == "json":
            try:
                value = loads_relaxed(code)
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict) and "tool" in value:
                candidates.append((match.start(), _action_from_json(value)))

    for start, _, value in _balanced_json_objects(response):
        candidates.append((start, _action_from_json(value)))

    if candidates:
        # Code wins over an answer in the same message: the model may be
        # guessing the output before running it. Execute the code, return the
        # observation, and let the model answer on the next turn.
        code_candidates = [(pos, action) for pos, action in candidates
                           if action.kind == "code"]
        if code_candidates:
            code_candidates.sort(key=lambda item: item[0])
            return code_candidates[-1][1]
        candidates.sort(key=lambda item: item[0])
        action = candidates[-1][1]
        if action.kind != "none":
            return action

    # A model that ignores the protocol but still ends with a bracketed list is
    # usually giving a usable answer; let the scorer decide.
    matches = list(_BRACKET_RE.finditer(response))
    if matches:
        last = matches[-1]
        return Action("answer", answer=f"<answer>[{last.group(1)}]</answer>")
    return Action("none")


def _find_any_answer(text: str) -> str | None:
    """Find an answer in a final turn even if the model also included code."""
    matches = list(_ANSWER_RE.finditer(text))
    if matches:
        return matches[-1].group(0).strip()
    for _, _, value in _balanced_json_objects(text):
        action = _action_from_json(value)
        if action.kind == "answer" and action.answer:
            return action.answer
    matches = list(_BRACKET_RE.finditer(text))
    if matches:
        return f"<answer>[{matches[-1].group(1)}]</answer>"
    return None


def _action_from_json(value: dict) -> Action:
    tool = str(value.get("tool", "")).strip().lower()
    if tool in {"run_python", "python", "execute", "code", "run_c", "c", "compile"}:
        code = value.get("code")
        if not isinstance(code, str):
            return Action("none", note="run_python call has no string `code`")
        return Action("code", code=code)
    if tool in {"answer", "final", "submit"}:
        if "answer" not in value:
            return Action("none", note="answer call has no `answer` field")
        return Action("answer", answer=_format_answer(value["answer"]))
    return Action("none", note=f"unknown tool {tool!r}")


# --------------------------------------------------------------------------
# agent result
# --------------------------------------------------------------------------

@dataclass
class AgentResult:
    id: str
    task: str
    response: str
    stopped_reason: str
    steps: list[dict] = field(default_factory=list)
    messages: list[dict] = field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    duration_s: float = 0.0
    tool_calls: int = 0
    error: str = ""
    # Harness-side facts about this problem (view actually used, context
    # fallback, reduction stats, where the answer came from).  Empty for plain
    # harnesses without scale components.
    meta: dict = field(default_factory=dict)

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def to_dict(self, include_messages: bool = True) -> dict:
        out = {
            "id": self.id,
            "task": self.task,
            "response": self.response,
            "stopped_reason": self.stopped_reason,
            "steps": self.steps,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "tool_calls": self.tool_calls,
            "duration_s": self.duration_s,
            "error": self.error,
        }
        if self.meta:
            out["meta"] = self.meta
        if include_messages:
            out["messages"] = self.messages
        return out


# --------------------------------------------------------------------------
# context guard and answer helpers
# --------------------------------------------------------------------------

_ELIDED = "(earlier tool output removed by the harness to fit the context window)"
_FILE_WORDS = {"file", "answer.json", "saved", "save_answer", "saved answer", "answer file"}


def _graph_nodes(record: dict) -> list:
    if record.get("graphs"):
        return record["graphs"][0]["nodes"]
    return record["graph"]["nodes"]


def answer_parse_problem(record: dict, response: str | None) -> str:
    """'' if the scorer can read ``response``, else a short reason.

    Uses the scorer's own parsing functions and only the graph's node ids, never
    the ground truth, so it can steer re-prompts and fallbacks without leaking.
    """
    if not response:
        return "no answer"
    try:
        kind = get_task(record["task"]).answer_kind
    except KeyError:
        kind = "nodes"
    if kind == "nodes":
        inner = extract_list(response)
        if inner is None:
            return "no [ ... ] list was found"
        _, unknown = to_nodes(inner, _graph_nodes(record))
        if unknown:
            return f"these items are not node ids of this graph: {unknown[:3]}"
        return ""
    if _parse_scalar(kind, _answer_text(response)) is None:
        return f"could not read a {kind} answer"
    return ""


def _is_file_answer(response: str) -> bool:
    inner = _answer_text(response).strip().strip("[]`'\" .").lower()
    return inner in _FILE_WORDS


def format_saved_answer(saved: dict, record: dict) -> str:
    """Turn answer.json into the text a typed answer would have been."""
    text = str(saved.get("text", ""))
    try:
        kind = get_task(record["task"]).answer_kind
    except KeyError:
        kind = "nodes"
    value = saved.get("value")
    if kind == "two_lists" and isinstance(value, list) and len(value) == 2 \
            and all(isinstance(v, list) for v in value):
        text = ", ".join("[" + ", ".join(str(x) for x in v) + "]" for v in value)
    return f"<answer>{text}</answer>"


def _looks_truncated(text: str, result: ChatResult | None) -> bool:
    raw = getattr(result, "raw", None) or {}
    try:
        if raw.get("choices", [{}])[0].get("finish_reason") == "length":
            return True
    except (AttributeError, IndexError, TypeError):
        pass
    low = text.lower()
    if low.count("<answer>") > low.count("</answer>"):
        return True
    return text.count("```") % 2 == 1


def _stdout_candidate(record: dict, steps: list[dict]) -> str | None:
    """Last non-empty node list printed by a successful run (never_empty fallback)."""
    try:
        if get_task(record["task"]).answer_kind != "nodes":
            return None
    except KeyError:
        return None
    for step in reversed(steps):
        if not step.get("ok") or not step.get("stdout"):
            continue
        for match in reversed(list(_BRACKET_RE.finditer(step["stdout"]))):
            inner = match.group(1)
            if not inner.strip():
                continue
            candidate = f"<answer>[{inner}]</answer>"
            if not answer_parse_problem(record, candidate):
                return candidate
    return None


def prepare_messages(harness: Harness, record: dict,
                     model: Model | None = None) -> tuple[list[dict] | None, dict]:
    """Initial [system, user] messages, applying the context guard.

    Returns ``(None, meta)`` when even the smallest allowed view does not fit
    (``meta["context_overflow"] = True``).  For plain harnesses (no guard, no
    reduced view) ``meta`` is empty and the messages are exactly as before.
    """
    system = harness.system_message()
    requested = harness.view_for(record)
    if not harness.context_guard and requested != "reduced":
        return ([{"role": "system", "content": system},
                 {"role": "user", "content": harness.user_message(record, requested)}], {})

    candidates = [(requested, None)]
    if harness.context_guard:
        if harness.allow_tools and requested != "summary":
            candidates.append(("summary", None))
        elif not harness.allow_tools and requested in STYLES:
            candidates.append(("reduced", requested))   # keep the harness's text style
    counter = get_token_counter() if harness.context_guard else None
    budget = context_budget(harness.context_budget_tokens,
                            _budget_model(harness, model)) if counter else 0
    meta: dict = {"view_requested": requested}
    tried = []
    for view, style in candidates:
        text, stats = harness.render_view(record, view, style)
        messages = [{"role": "system", "content": system},
                    {"role": "user", "content": harness.user_message(record, view, text)}]
        meta["view_used"] = view
        meta["context_fallback"] = view != requested
        if stats:
            meta["reduction"] = stats
        else:
            meta.pop("reduction", None)
        if counter is None:
            return messages, meta
        n, how = counter.measure(messages, budget)
        tried.append([view, n])
        meta.update(prompt_tokens_est=n, context_budget=budget,
                    token_count=how if how == "heuristic" else counter.source)
        if n <= budget:
            if len(tried) > 1:
                meta["views_tried"] = tried
            return messages, meta
    meta.update(view_used=None, context_overflow=True, views_tried=tried)
    return None, meta


def _fit_context(messages: list[dict], counter, budget: int) -> tuple[bool, int]:
    """Elide old tool observations until the conversation fits; (fits, n_elided)."""
    n = counter.count_messages(messages, budget)
    elided = 0
    # never touch the system prompt, the problem statement or the last two turns
    for i in range(2, max(2, len(messages) - 2)):
        if n <= budget:
            break
        msg = messages[i]
        if msg["role"] == "user" and len(msg["content"]) > len(_ELIDED) + 50:
            msg["content"] = _ELIDED
            n = counter.count_messages(messages, budget)
            elided += 1
    return n <= budget, elided


class _MaxTokensShim:
    """Stands in for the model client when the harness sets its own max_tokens."""

    def __init__(self, max_tokens: int):
        self.max_tokens = max_tokens


def _budget_model(harness: Harness, model: Model | None):
    return _MaxTokensShim(harness.max_tokens) if harness.max_tokens else model


_THINK_OPEN = "<think>"
_THINK_CLOSE = "</think>"


def split_thinking(text: str, result: ChatResult | None = None) -> tuple[str, str]:
    """(visible reply, thinking) for a Qwen3 reply in thinking mode.

    Handles both server set-ups: the reasoning returned separately
    (``reasoning_content``, with ``content`` null while the model was still
    thinking) and the raw ``<think>...</think>`` text inside ``content``.
    A reply cut off inside ``<think>`` has no visible part.
    """
    text = text or ""
    raw = getattr(result, "raw", None) or {}
    try:
        msg = raw.get("choices", [{}])[0].get("message") or {}
    except (AttributeError, IndexError, TypeError):
        msg = {}
    reasoning = str(msg.get("reasoning_content") or msg.get("reasoning") or "")
    if reasoning and msg.get("content") is None:
        return "", reasoning.strip()
    thought = reasoning
    if _THINK_CLOSE in text:
        head, _, tail = text.rpartition(_THINK_CLOSE)
        head = head.replace(_THINK_OPEN, "").strip()
        thought = (thought + "\n" + head).strip() if thought else head
        return tail.strip(), thought
    if _THINK_OPEN in text:
        head, _, tail = text.partition(_THINK_OPEN)
        return head.strip(), (thought + "\n" + tail).strip() if thought else tail.strip()
    return text, thought.strip()


# --------------------------------------------------------------------------
# self-consistency: ground-truth-free answer checks and voting
# --------------------------------------------------------------------------

# Tasks with a sound feasibility check and objective.  For every other task a
# readable answer is "unverified" (tier 1) and voting falls back to majority.
VERIFIABLE_TASKS = frozenset({"shortest_path", "cycle_detection", "max_clique",
                              "diameter", "connected_components"})


def _parsed_nodes(record: dict, response: str | None) -> list | None:
    inner = extract_list(response) if response else None
    if inner is None:
        return None
    nodes, unknown = to_nodes(inner, _graph_nodes(record))
    return None if unknown else nodes


def _adjsets(record: dict) -> dict:
    g = record["graph"]
    adj = {v: set() for v in g["nodes"]}
    for e in g["edges"]:
        u, v = e[0], e[1]
        adj.setdefault(u, set()).add(v)
        adj.setdefault(v, set()).add(u)
    return adj


def _simple_path_ok(nodes: list, adj: dict) -> bool:
    if not nodes or len(set(nodes)) != len(nodes):
        return False
    return all(b in adj.get(a, ()) for a, b in zip(nodes, nodes[1:]))


def _bfs_dist(adj: dict, src, dst) -> int | None:
    dist = {src: 0}
    frontier = [src]
    while frontier and dst not in dist:
        nxt = []
        for u in frontier:
            for w in adj[u]:
                if w not in dist:
                    dist[w] = dist[u] + 1
                    nxt.append(w)
        frontier = nxt
    return dist.get(dst)


def verify_candidate(record: dict, response: str | None) -> tuple[int, float]:
    """(tier, objective) of a candidate answer, without the ground truth.

    tier 0: unreadable or provably infeasible; 1: readable but not verified
    (or a negative/empty answer); 2: verified feasible.  The objective only
    compares verified answers where a larger value is never worse: clique size,
    the length of a shortest path between the ends of a diameter witness, the
    number of distinct components hit, minus the length of an s-t path.
    """
    if answer_parse_problem(record, response):
        return 0, 0.0
    task = record.get("task", "")
    if (task not in VERIFIABLE_TASKS or record.get("graphs")
            or record["graph"].get("directed")):
        return 1, 0.0
    nodes = _parsed_nodes(record, response)
    if nodes is None:
        return 0, 0.0
    adj = _adjsets(record)
    if task == "shortest_path":
        if not nodes:
            return 1, 0.0
        p = record.get("params") or {}
        if (_simple_path_ok(nodes, adj) and nodes[0] == p.get("source")
                and nodes[-1] == p.get("target")):
            return 2, -float(len(nodes) - 1)
        return 0, 0.0
    if task == "cycle_detection":
        if not nodes:
            return 1, 0.0
        if len(nodes) >= 2 and nodes[0] == nodes[-1]:
            nodes = nodes[:-1]
        if len(nodes) >= 3 and _simple_path_ok(nodes, adj) and nodes[0] in adj[nodes[-1]]:
            return 2, 0.0
        return 0, 0.0
    if task == "max_clique":
        if not nodes or len(set(nodes)) != len(nodes):
            return 0, 0.0
        for i, a in enumerate(nodes):
            if any(b not in adj[a] for b in nodes[i + 1:]):
                return 0, 0.0
        return 2, float(len(nodes))
    if task == "diameter":
        if not _simple_path_ok(nodes, adj):
            return 0, 0.0
        if _bfs_dist(adj, nodes[0], nodes[-1]) != len(nodes) - 1:
            return 0, 0.0
        return 2, float(len(nodes) - 1)
    if task == "connected_components":
        if not nodes or len(set(nodes)) != len(nodes):
            return 0, 0.0
        parent: dict = {}

        def find(x):
            while parent.get(x, x) != x:
                parent[x] = parent.get(parent[x], parent[x])
                x = parent[x]
            return x
        for u, nbrs in adj.items():
            for w in nbrs:
                ru, rw = find(u), find(w)
                if ru != rw:
                    parent[ru] = rw
        roots = {find(v) for v in nodes}
        if len(roots) != len(nodes):
            return 0, 0.0
        return 2, float(len(nodes))
    return 1, 0.0


def _max_tier(record: dict) -> int:
    task = record.get("task", "")
    if (task in VERIFIABLE_TASKS and not record.get("graphs")
            and not record["graph"].get("directed")):
        return 2
    return 1


def answer_key(record: dict, response: str | None):
    """Normalized answer for voting (node lists as sets: rotations, reversed
    paths and reordered cliques count as the same answer)."""
    if not response:
        return None
    try:
        kind = get_task(record["task"]).answer_kind
    except KeyError:
        kind = "nodes"
    if kind == "nodes":
        nodes = _parsed_nodes(record, response)
        if nodes is None:
            return None
        return ("nodes", tuple(sorted({str(v) for v in nodes})))
    value = _parse_scalar(kind, _answer_text(response))
    return None if value is None else (kind, json.dumps(value, sort_keys=True, default=str))


def select_answer(record: dict, responses: list[str], vote: str) -> tuple[int, list[dict]]:
    """Index of the chosen response and per-candidate facts (tier, objective, votes)."""
    keys = [answer_key(record, r) for r in responses]
    counts: dict = {}
    for k in keys:
        if k is not None:
            counts[k] = counts.get(k, 0) + 1
    info = []
    for i, (r, k) in enumerate(zip(responses, keys)):
        tier, obj = verify_candidate(record, r)
        info.append({"tier": tier, "objective": obj, "votes": counts.get(k, 0)})

    def rank(i):
        c = info[i]
        if vote == "majority":
            return (1 if keys[i] is not None else 0, c["votes"], -i)
        return (c["tier"], c["objective"] if c["tier"] == 2 else 0.0, c["votes"], -i)
    best = max(range(len(responses)), key=rank) if responses else 0
    return best, info


def _run_samples(harness: Harness, model: Model, record: dict,
                 max_steps: int | None, save_messages: bool) -> AgentResult:
    started = time.perf_counter()
    single = harness.copy(n_samples=1)
    sampled = single.copy(temperature=harness.sample_temperature)
    target = _max_tier(record)
    attempts: list[AgentResult] = []
    for i in range(harness.n_samples):
        res = _run_single(single if i == 0 else sampled, model, record, max_steps,
                          save_messages)
        attempts.append(res)
        if harness.vote == "retry" and verify_candidate(record, res.response)[0] >= target:
            break
    responses = [a.response or "" for a in attempts]
    best, info = select_answer(record, responses, harness.vote)
    chosen = attempts[best]
    steps = [{"sample": i, **s} for i, a in enumerate(attempts, 1) for s in a.steps]
    meta = dict(chosen.meta)
    meta.update(
        vote=harness.vote,
        samples_used=len(attempts),
        chosen_sample=best + 1,
        vote_changed=answer_key(record, responses[best]) != answer_key(record, responses[0]),
        samples=[{"response": a.response or "", "stopped_reason": a.stopped_reason,
                  "prompt_tokens": a.prompt_tokens, "completion_tokens": a.completion_tokens,
                  "duration_s": round(a.duration_s, 3), **info[i]}
                 for i, a in enumerate(attempts)],
    )
    for key in ("thinking_chars",):
        total = sum(a.meta.get(key, 0) for a in attempts)
        if total:
            meta[key] = total
    return AgentResult(
        id=record["id"], task=record.get("task", ""),
        response=chosen.response, stopped_reason=chosen.stopped_reason,
        steps=steps, messages=chosen.messages if save_messages else [],
        prompt_tokens=sum(a.prompt_tokens for a in attempts),
        completion_tokens=sum(a.completion_tokens for a in attempts),
        duration_s=time.perf_counter() - started,
        tool_calls=sum(a.tool_calls for a in attempts),
        error=chosen.error, meta=meta,
    )


# --------------------------------------------------------------------------
# agent loop
# --------------------------------------------------------------------------

def run_agent(
    harness: Harness,
    model: Model,
    record: dict,
    max_steps: int | None = None,
    save_messages: bool = True,
) -> AgentResult:
    """Run one problem to completion (or to the step limit)."""
    if harness.n_samples > 1:
        return _run_samples(harness, model, record, max_steps, save_messages)
    return _run_single(harness, model, record, max_steps, save_messages)


def _run_single(
    harness: Harness,
    model: Model,
    record: dict,
    max_steps: int | None = None,
    save_messages: bool = True,
) -> AgentResult:
    """One attempt at one problem (see run_agent)."""
    started = time.perf_counter()
    step_limit = max_steps or harness.max_steps
    task = record.get("task", "")
    messages, meta = prepare_messages(harness, record, model)
    if messages is None:
        return AgentResult(id=record["id"], task=task, response="",
                           stopped_reason="context_overflow", meta=meta,
                           duration_s=time.perf_counter() - started)
    guard = harness.context_guard
    counter = get_token_counter() if guard else None
    budget = context_budget(harness.context_budget_tokens,
                            _budget_model(harness, model)) if guard else 0
    helper_code = harness.sandbox_helper_code()
    chat_kwargs = harness.chat_kwargs()
    file_hint = (" If you saved it with save_answer, reply <answer>file</answer>."
                 if harness.answer_file else "")

    steps: list[dict] = []
    prompt_tokens = completion_tokens = tool_calls = 0
    final_response = ""
    stopped_reason = "max_steps"
    sandbox: PythonSandbox | None = None
    format_retry_used = False
    context_full = False

    def call_model() -> ChatResult | None:
        """One model call; None if the guard says the conversation cannot fit."""
        nonlocal context_full
        if guard:
            fits, elided = _fit_context(messages, counter, budget)
            if elided:
                meta["observations_elided"] = meta.get("observations_elided", 0) + elided
            if not fits:
                context_full = True
                meta["context_overflow_mid_run"] = True
                return None
        return model.chat(messages, temperature=harness.temperature, **chat_kwargs)

    def reply_text(result: ChatResult) -> tuple[str, str]:
        """(visible text, thinking); thinking is '' unless enable_thinking."""
        text = result.text or ""
        if not harness.enable_thinking:
            return text, ""
        visible, thought = split_thinking(text, result)
        if thought:
            meta["thinking_chars"] = meta.get("thinking_chars", 0) + len(thought)
        return visible, thought

    def saved_answer() -> str | None:
        if not harness.answer_file or sandbox is None:
            return None
        saved = sandbox.read_saved_answer()
        return format_saved_answer(saved, record) if saved else None

    try:
        for step_index in range(1, step_limit + 1):
            result = call_model()
            if result is None:
                break
            prompt_tokens += result.prompt_tokens
            completion_tokens += result.completion_tokens
            text, thought = reply_text(result)
            messages.append({"role": "assistant", "content": text})
            action = parse_action(text)
            truncated = _looks_truncated(text, result)
            steps.append({
                "step": step_index,
                "response": text,
                "action": action.kind,
                "note": action.note,
                **({"truncated": True} if truncated and (harness.answer_file
                                                         or harness.never_empty) else {}),
                **({"thinking": thought} if thought else {}),
            })
            remaining = step_limit - step_index

            if action.kind == "answer" and action.answer:
                response = action.answer
                if harness.answer_file and _is_file_answer(response):
                    response = saved_answer()
                    if response is None:
                        steps[-1]["note"] = "file answer but nothing saved"
                        if remaining > 0:
                            messages.append({"role": "user", "content":
                                "No saved answer was found. Call save_answer(...) in a "
                                "```python block first, or type the answer."})
                            continue
                        response = ""
                    else:
                        meta["answer_source"] = "file"
                elif (harness.never_empty and not format_retry_used and remaining > 0):
                    problem = answer_parse_problem(record, response)
                    if problem:
                        format_retry_used = True
                        meta["format_retry"] = True
                        messages.append({"role": "user", "content":
                            f"Your answer could not be read: {problem}. Reply again with "
                            "the answer in the required format, using node ids of this "
                            f"graph.{file_hint}"})
                        continue
                if response:
                    final_response = response
                    stopped_reason = "answer"
                    break

            if action.kind == "code" and action.code is not None:
                if not harness.allow_tools:
                    messages.append({"role": "user", "content":
                        "Tools are disabled for this task. Answer from the graph text."})
                    continue
                tool_calls += 1
                if sandbox is None:
                    if harness.tool_backend == "c":
                        sandbox = CSandbox(record, limits=harness.sandbox_limits(),
                                           library=harness.c_library)
                    else:
                        sandbox = PythonSandbox(record, limits=harness.sandbox_limits(),
                                                preamble=harness.tool_preamble,
                                                block_networkx=harness.block_networkx,
                                                networkx_graph_only=harness.networkx_graph_only,
                                                extra_code=helper_code)
                run = sandbox.run(action.code)
                observation = run.observation()
                if harness.never_empty and remaining == 1:
                    observation += ("\n\nYou have one step left. Your next reply must be the "
                                    "final answer in <answer> tags (no more code)."
                                    + file_hint)
                steps[-1].update({
                    "code": action.code,
                    "ok": run.ok,
                    "timed_out": run.timed_out,
                    "duration_s": run.duration_s,
                    "stdout": run.stdout,
                    "stderr": run.stderr,
                })
                messages.append({"role": "user", "content": observation})
                continue

            # No usable action: nudge the model once per step.
            if truncated and harness.answer_file:
                nudge = ("Your reply was cut off at the output-token limit. Do not retype "
                         "long lists: compute the answer in a ```python block, call "
                         "save_answer(answer), then reply <answer>file</answer>.")
            elif truncated and harness.never_empty:
                nudge = ("Your reply was cut off at the output-token limit. Reply briefly: "
                         "a ```python block or <answer>...</answer> only.")
            elif harness.allow_tools:
                nudge = (
                    "I could not find a tool call or a final answer. Reply with a "
                    '{"tool": "run_python", ...} object, a ```python block, or '
                    "<answer>[...]</answer>."
                )
            else:
                nudge = ("I could not find a final answer. Tools are disabled; "
                         "reply with <answer>...</answer> in the requested format.")
            messages.append({"role": "user", "content": nudge})

        if stopped_reason == "max_steps" and not context_full:
            # One extra turn with no tool use: summarize the best result instead
            # of returning an empty prediction. This is a final-answer budget,
            # separate from the tool-step budget.
            final_nudge = (
                "You have reached the step limit. Do not run more code. Based on "
                "the observations above, give your final answer now as "
                "<answer>[...]</answer> (or [] for a negative answer)."
            )
            if harness.never_empty:
                final_nudge += (" If code timed out, use the best feasible result from "
                                "earlier observations." + file_hint)
            final_turns = 2 if harness.never_empty else 1
            for turn in range(final_turns):
                if turn == 1:
                    final_nudge = ("You must answer now. Reply with only <answer>...</answer> "
                                   "containing your best answer; do not write code."
                                   + file_hint)
                messages.append({"role": "user", "content": final_nudge})
                try:
                    result = call_model()
                except Exception as exc:  # keep the trajectory; runner records the miss
                    steps.append({"step": len(steps) + 1, "response": "",
                                  "action": "none", "note": f"final turn failed: {exc}"})
                    break
                if result is None:
                    break
                prompt_tokens += result.prompt_tokens
                completion_tokens += result.completion_tokens
                text, thought = reply_text(result)
                messages.append({"role": "assistant", "content": text})
                action = parse_action(text)
                steps.append({
                    "step": len(steps) + 1,
                    "response": text,
                    "action": action.kind,
                    "note": "final answer turn",
                    **({"truncated": True} if (harness.answer_file or harness.never_empty)
                       and _looks_truncated(text, result) else {}),
                    **({"thinking": thought} if thought else {}),
                })
                answer = _find_any_answer(text)
                if answer and harness.answer_file and _is_file_answer(answer):
                    answer = saved_answer()
                    if answer:
                        meta["answer_source"] = "file"
                if answer:
                    final_response = answer
                    stopped_reason = "final_answer"
                    break

        # Fallbacks: never return an empty/unreadable prediction when a
        # candidate exists.  answer.json first (answer_file), then the last node
        # list printed by a successful run (never_empty).
        if (harness.answer_file or harness.never_empty) and \
                answer_parse_problem(record, final_response):
            fallback, source = saved_answer(), "file_fallback"
            if not fallback and harness.never_empty:
                fallback, source = _stdout_candidate(record, steps), "stdout_fallback"
            if fallback and not answer_parse_problem(record, fallback):
                if final_response:
                    meta["unreadable_answer"] = final_response[:200]
                final_response = fallback
                meta["answer_source"] = source
                stopped_reason = source
        if context_full and not final_response:
            stopped_reason = "context_overflow"
    finally:
        if sandbox is not None:
            sandbox.close()

    duration = time.perf_counter() - started
    return AgentResult(
        id=record["id"],
        task=task,
        response=final_response,
        stopped_reason=stopped_reason,
        steps=steps,
        messages=messages if save_messages else [],
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        duration_s=duration,
        tool_calls=tool_calls,
        meta=meta,
    )


def expected_task_description(record: dict) -> str:
    """Short task label for logs (does not include the answer)."""
    try:
        kind = get_task(record["task"]).kind
    except KeyError:
        kind = "?"
    return f"{record['task']} ({kind})"
