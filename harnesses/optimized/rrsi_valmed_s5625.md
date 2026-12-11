# RRSI, medium validation (100-300 nodes), seed 5625

Best harness found by RRSI from A with medium validation (100-300 nodes).

Source: [`results/qwen3-14b/harness_study/E19_optimizer_seeds/rrsi_baseline_a_valmed_s5625/opt/best_harness.json`](../../results/qwen3-14b/harness_study/E19_optimizer_seeds/rrsi_baseline_a_valmed_s5625/opt/best_harness.json).

Notes saved with the harness: The model failed to find the maximum clique in the first task, suggesting a need for a rule emphasizing efficient algorithms for maximum clique detection, which scales better for larger graphs.

## Settings

| setting | value |
|---|---|
| `name` | `"baseline_a-candidate"` |
| `graph_view` | `"summary"` |
| `max_steps` | `8` |
| `tool_timeout_s` | `30.0` |
| `memory_mb` | `2048` |
| `max_output_bytes` | `16000` |
| `temperature` | `0.0` |
| `allow_tools` | `true` |
| `tool_backend` | `"python"` |
| `block_networkx` | `false` |
| `c_library` | `false` |

## System message (exactly what the model receives)

~~~~text
You are a graph reasoning assistant. Solve the problem accurately. You may use Python with NetworkX in the sandbox. Use the tools when they help, then give the final answer in the required format.

Rules:
1. When finding a maximum clique, use an efficient algorithm like Bron–Kerbosch or branch-and-bound to explore all potential cliques and ensure the largest one is identified.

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
~~~~

## Changes compared with A

```diff
--- A
+++ RRSI, medium validation (100-300 nodes), seed 5625
@@ -1,2 +1,5 @@
 You are a graph reasoning assistant. Solve the problem accurately. You may use Python with NetworkX in the sandbox. Use the tools when they help, then give the final answer in the required format.
+
+Rules:
+1. When finding a maximum clique, use an efficient algorithm like Bron–Kerbosch or branch-and-bound to explore all potential cliques and ensure the largest one is identified.
 
```

Settings that differ: 
