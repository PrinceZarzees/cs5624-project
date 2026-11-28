## New harness fields (T4, all default-off)

All fields live in `Harness` (`src/graphharness/agent.py`). At their default
they are left out of `to_dict()`, so every existing harness keeps its hash and
behaviour (tested in `tests/test_t4_components.py`).

| field | default | what it does |
|---|---|---|
| `max_tokens` | `0` | Per-reply token budget sent with every request (`max_tokens` in the body). `0` = the client's `--max-tokens` (768 in gh3 jobs). The context-guard budget uses it too (`max_model_len - max_tokens - margin`). |
| `enable_thinking` | `false` | Qwen3 thinking mode: every request carries `chat_template_kwargs: {"enable_thinking": true}` (the server default stays off). The `<think>...</think>` part is split off before parsing (`split_thinking`), so code or answers inside it are never run or scored, and only the visible part is kept in the conversation. The thinking text is logged per step (`steps[i].thinking`) and its size in `meta.thinking_chars`. Handles both raw `<think>` text in `content` (our server) and a separate `reasoning_content` (a server with a reasoning parser); a reply cut off inside `<think>` counts as an empty, truncated reply. Use with a larger `max_tokens`. |
| `plan_first` | `false` | Adds `PLAN_FIRST_HINT` to the task message: the first reply starts with a short plan (problem type, size, algorithm, complexity), then the code in the same reply. |
| `example_trajectory` | `""` | Text of one solved example, appended to the system prompt under "## Worked example". |
| `text_view_max_nodes` | `0` | With a text `graph_view` (`edge_list`, `adjacency_list`, ...), show the text only for graphs with at most this many nodes; larger graphs get the `summary` view. `0` = no limit. |
| `n_samples` | `1` | Self-consistency: run the whole agent `n_samples` times per problem. Attempt 1 uses `temperature`; attempts 2..n use `sample_temperature`. Tokens and tool calls are summed; `meta.samples` lists every attempt (answer, tokens, check tier); `steps` carry a `sample` index. |
| `vote` | `"verified"` | How to pick among attempts. `majority`: most common readable answer (node lists compared as sets; ties go to the earliest attempt). `verified`: `verify_candidate` first (see below), then the task objective among verified answers, then majority. `retry`: stop at the first attempt that passes the check, else pick as `verified`. |
| `sample_temperature` | `0.7` | Temperature of attempts 2..n. |

`verify_candidate(record, response)` uses only the graph and the task
parameters, never the ground truth. Tier 0 = unreadable or provably infeasible,
1 = readable but not checkable (or an empty/negative answer), 2 = feasible.
Feasibility and objective are defined for the five seen tasks: s-t path
(objective: fewer edges), cycle (closed simple cycle), clique (pairwise
adjacent; objective: size), diameter witness (a shortest path between its end
points; objective: its length), components (representatives in distinct
components; objective: count). For each objective a larger value is never
worse than a smaller one, so the selector can never trade a correct answer
for a wrong one among feasible candidates. Other tasks fall back to majority.

`runner._meta_counts` also reports `samples_used_mean`, `vote_changed` and
`thinking_chars_mean` in `summary.json` when these features are used.
