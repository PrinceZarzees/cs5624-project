"""Compute per-split statistics of the synthetic graph data for the report.

Reads the JSONL split files under data/ and data_final/ and writes a LaTeX
table (tables/dataset_stats.tex): problems, tasks, node range, mean edges,
mean density and family mix for each split.

Run from the repo root:  python3 latex_final_report/scripts/dataset_stats.py
"""
import json
import statistics as st
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "latex_final_report" / "tables" / "dataset_stats.tex"

# (label in the table, role, file)
SPLITS = [
    ("train", "opt.: find failures", "data/train.jsonl"),
    ("val (small)", "opt.: accept edits", "data/val.jsonl"),
    ("val\\_medium", "opt.: accept edits", "data/val_medium.jsonl"),
    ("test small", "test", "data_final/test_small_fresh.jsonl"),
    ("test medium", "test", "data/test_medium.jsonl"),
    ("large30", "test", "data/test_large30.jsonl"),
    ("stress30", "test", "data/test_stress30.jsonl"),
]


def density(n, m):
    return 2 * m / (n * (n - 1)) if n > 1 else 0.0


def split_stats(path):
    ns, ms, ds, fams, tasks = [], [], [], Counter(), Counter()
    with open(path) as f:
        for line in f:
            r = json.loads(line)
            meta = r.get("meta", {})
            g = r["graph"]
            n = meta.get("n_nodes", len(g["nodes"]))
            m = meta.get("n_edges", len(g["edges"]))
            ns.append(n)
            ms.append(m)
            ds.append(density(n, m))
            fams[meta.get("family", "other")] += 1
            tasks[r["task"]] += 1
    return dict(count=len(ns), tasks=len(tasks), nmin=min(ns), nmax=max(ns),
                nmean=st.mean(ns), mmean=st.mean(ms), dmean=st.mean(ds), fams=fams)


def main():
    rows = []
    for label, role, rel in SPLITS:
        s = split_stats(ROOT / rel)
        nodes = f"{s['nmin']:,}" if s["nmin"] == s["nmax"] else f"{s['nmin']:,}--{s['nmax']:,}"
        rows.append(f"{label} & {role} & {s['count']} & {s['tasks']} & {nodes} & "
                    f"{s['mmean']:,.0f} & {s['dmean']:.3f} \\\\")
        print(label, s["count"], s["tasks"], s["nmin"], s["nmax"], round(s["mmean"]),
              round(s["dmean"], 4), dict(s["fams"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        "\\begin{tabular}{llrrrrr}\n\\toprule\n"
        "Split & Role & Probs & Tasks & Nodes & Mean edges & Mean density \\\\\n\\midrule\n"
        + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
