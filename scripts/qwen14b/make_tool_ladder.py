"""Build the tool-access ladder harnesses (E15) from the E2 tool-access harnesses.

Levels: 0 text (no tools, E2) | 1 Python stdlib only (py_nolib) |
        2 NetworkX graph object only, algorithms disabled (nx_graph_only) |
        3 full NetworkX (tools, E2).
Only the tool access and the wording that names the library change; everything
else (graph view, steps, limits, rule content) is copied from the level-3 harness.
"""
import json
from pathlib import Path

SRC = Path("results/qwen3-14b/harness_study/harnesses/tool_access")
NOLIB_V2 = Path("results/qwen3-14b/harness_study/harnesses/tool_access/baseline_b_v2_py_nolib.json")
OUT = Path("results/qwen3-14b/harness_study/harnesses/tool_ladder")

A_PROMPTS = {
    "py_nolib": ("You are a graph reasoning assistant. Solve the problem accurately. You may use "
                 "Python in the sandbox (standard library only; NetworkX is not installed). Use the "
                 "tools when they help, then give the final answer in the required format."),
    "nx_graph_only": ("You are a graph reasoning assistant. Solve the problem accurately. You may use "
                      "Python in the sandbox; `G` is a NetworkX graph, but NetworkX algorithm "
                      "functions are disabled. Use the tools when they help, then give the final "
                      "answer in the required format."),
}


def graph_only_rule(rule: str) -> str:
    return (rule
            .replace("Use `adj` and `edge_list` directly", "Use `G`'s neighbour and edge methods directly")
            .replace("NetworkX is not installed and imports fail",
                     "NetworkX algorithm functions are disabled and raise errors"))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    nolib_v2_rules = json.loads(NOLIB_V2.read_text())["rules"]
    for base in ("baseline_a", "baseline_b_v2"):
        tools = json.loads((SRC / f"{base}_tools.json").read_text())
        for level in ("py_nolib", "nx_graph_only"):
            h = dict(tools)
            h["name"] = f"{base}_{level}"
            h.pop("block_networkx", None); h.pop("networkx_graph_only", None)
            if level == "py_nolib":
                h["block_networkx"] = True
            else:
                h["networkx_graph_only"] = True
            if base == "baseline_a":
                h["system_prompt"] = A_PROMPTS[level]
            else:
                h["rules"] = (list(nolib_v2_rules) if level == "py_nolib"
                              else [graph_only_rule(r) for r in nolib_v2_rules])
            h["notes"] = (f"E15 tool ladder level {'1' if level == 'py_nolib' else '2'}: "
                          f"derived from {base}_tools.json")
            (OUT / f"{h['name']}.json").write_text(json.dumps(h, indent=2) + "\n")
            print("wrote", OUT / f"{h['name']}.json")


if __name__ == "__main__":
    main()
