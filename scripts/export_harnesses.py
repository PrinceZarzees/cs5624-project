#!/usr/bin/env python3
"""Write a readable copy of every harness used in the report to harnesses/.

    PYTHONPATH=src python scripts/export_harnesses.py

A harness is a frozen `Harness` object (src/graphharness/agent.py): a system prompt,
rules, the graph view, tool settings and limits. The hand-written ones (A, B, B v2, S)
are defined in agent.py; optimized, ablated and specialist harnesses are saved as JSON
under results/. For each one this script writes a Markdown page with
  - the settings,
  - the full system message the model receives (Harness.system_message()), and
  - for harnesses derived from A, a diff against A (what the optimizer changed).
The user message is the task question plus the graph view; see Harness.user_message.
"""
from __future__ import annotations

import difflib
import json
from pathlib import Path

from graphharness.agent import BASELINE_A, Harness, get_harness

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "harnesses"
HS = "results/qwen3-14b/harness_study"
E19 = f"{HS}/E19_optimizer_seeds"

# (folder, page name, short label used in the report, source, description)
# source: a built-in harness name, or a JSON path relative to the repo root.
ENTRIES: list[tuple[str, str, str, str, str]] = [
    ("hand_written", "A", "A", "baseline_a", "Minimal harness; start point of all optimizers."),
    ("hand_written", "B", "B", "baseline_b", "A plus general expert rules."),
    ("hand_written", "B_v2", "B v2", "baseline_b_v2", "B plus task-specific hints."),
    ("hand_written", "S", "S", "baseline_c_scale", "Scale-aware harness (size in prompt, answer file, "
     "never-empty answers, check helpers)."),
]
for comp, what in [("no_size_aware", "without the size-aware prompt"),
                   ("no_answer_file", "without the answer file"),
                   ("no_never_empty", "without the never-empty fallbacks"),
                   ("no_verify", "without the check helpers")]:
    ENTRIES.append(("S_ablations", f"S_{comp}", f"S {what}",
                    f"{HS}/harnesses/scale/baseline_c_scale_{comp}.json", f"Ablation: S {what}."))
OPT = {"skillopt": "SkillOpt", "gepa": "GEPA", "rrsi": "RRSI"}
for opt in OPT:
    for val, vname in (("small", "small validation"), ("valmed", "medium validation (100-300 nodes)")):
        for seed in (5624, 5625, 5626):
            p = f"{E19}/{opt}_baseline_a_{val}_s{seed}/opt/best_harness.json"
            ENTRIES.append(("optimized", f"{opt}_{val}_s{seed}", f"{OPT[opt]}, "
                            f"{vname}, seed {seed}", p, f"Best harness found by {OPT[opt]} from A with {vname}."))
for p, name, label in [(f"{HS}/E3_optimizers/meta_baseline_a/best_harness.json", "meta_harness", "Meta-Harness"),
                       (f"{HS}/E4_evoskill/baseline_a/best_harness.json", "evoskill", "EvoSkill")]:
    ENTRIES.append(("optimized", name, label, p, f"Best harness found by {label} from A, small validation."))
for g in ("sparse", "dense", "clique"):
    for v, vname in (("", "small validation"), ("_valmed", "medium validation")):
        ENTRIES.append(("specialists", f"spec_{g}{v}", f"{g} specialist, {vname}",
                        f"{HS}/harnesses/specialists/spec_{g}{v}.json",
                        f"SkillOpt from A on {g} graphs only, {vname}; used by the routers."))


def load(src: str) -> Harness | None:
    if not src.endswith(".json"):
        return get_harness(src)
    p = ROOT / src
    if not p.exists():
        return None
    data = json.loads(p.read_text())
    return Harness.from_dict(data.get("harness", data))


def settings_table(h: Harness) -> str:
    d = h.to_dict()
    rows = [f"| `{k}` | `{json.dumps(v)}` |" for k, v in d.items()
            if k not in ("version", "system_prompt", "rules", "tool_preamble", "notes")]
    return "| setting | value |\n|---|---|\n" + "\n".join(rows)


def page(label: str, src: str, desc: str, h: Harness, base: tuple[str, Harness] | None) -> str:
    where = (f"defined in `src/graphharness/agent.py` (name `{src}`)" if not src.endswith(".json")
             else f"[`{src}`](../../{src})")
    parts = [f"# {label}", "", desc, "", f"Source: {where}.", "", "## Settings", "", settings_table(h), "",
             "## System message (exactly what the model receives)", "", "~~~~text", h.system_message(), "~~~~"]
    if h.notes:
        parts[6:6] = [f"Notes saved with the harness: {h.notes}", ""]
    if base is not None:
        bname, bh = base
        diff = list(difflib.unified_diff(bh.system_message().splitlines(),
                                         h.system_message().splitlines(), bname, label, lineterm="", n=1))
        sd = {k: (v, h.to_dict().get(k)) for k, v in bh.to_dict().items()
              if k not in ("name", "notes", "version") and h.to_dict().get(k) != v}
        sd.update({k: (None, v) for k, v in h.to_dict().items() if k not in bh.to_dict()})
        parts += ["", f"## Changes compared with {bname}", "",
                  "```diff", *(diff or [f"(system message unchanged from {bname})"]), "```"]
        if sd:
            parts += ["", "Settings that differ: " + ", ".join(f"`{k}` {a!r} -> {b!r}" for k, (a, b) in sd.items()
                                                             if k not in ("system_prompt", "rules"))]
    return "\n".join(parts) + "\n"


def main() -> None:
    index = ["# Harnesses used in the report", "",
             "A harness is everything around the model: system prompt, rules, graph view, tools and limits.",
             "Each page shows the settings and the full system message; pages for harnesses derived from A",
             "also show what changed. Generated by `scripts/export_harnesses.py` (do not edit by hand).", "",
             "The hand-written harnesses are defined in `src/graphharness/agent.py`; the others are JSON",
             "files under `results/`, linked from each page. Load any of them with",
             "`graphharness.agent.get_harness(name_or_json_path)`, or run one with",
             "`python -m graphharness.runner --harness <name or .json>`.", ""]
    group = None
    for folder, name, label, src, desc in ENTRIES:
        h = load(src)
        if h is None:
            print("missing:", src)
            continue
        (OUT / folder).mkdir(parents=True, exist_ok=True)
        base = (None if src == "baseline_a" else
                ("S", get_harness("baseline_c_scale")) if folder == "S_ablations" else ("A", BASELINE_A))
        (OUT / folder / f"{name}.md").write_text(page(label, src, desc, h, base))
        if folder != group:
            group = folder
            index += ["", f"## {folder.replace('_', ' ')}", "", "| harness | page | source |", "|---|---|---|"]
        s = f"`agent.py`: `{src}`" if not src.endswith(".json") else f"[json](../{src})"
        index.append(f"| {label} | [{name}]({folder}/{name}.md) | {s} |")
    (OUT / "README.md").write_text("\n".join(index) + "\n")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
