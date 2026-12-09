#!/usr/bin/env python3
"""Summarize the manual error analysis sheet into tables and a figure.

Usage (from the repo root):
    python3 analysis/scripts/error_summary.py
    python3 analysis/scripts/error_summary.py --auto-only     # ignore human labels

Reads analysis/error_analysis/annotation_sheet.csv. The category of a row is its
human_category when one is filled in, otherwise its auto_category; the
`labeled_by` column of the tables says how many rows of each kind went in.

Writes to analysis/error_analysis/:
    table_category_by_size.{csv,tex}
    table_category_by_harness.{csv,tex}
    table_category_by_model.{csv,tex}
    agreement.txt                   auto vs human label agreement
    fig_error_categories.{pdf,png}  stacked bars: category by size and by harness group
"""
from __future__ import annotations

import argparse
import csv
import os
from collections import Counter, defaultdict

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DIR = os.path.join(REPO, "analysis/error_analysis")

NAMES = {
    "a": "Long output cut / mis-copied",
    "b": "Tool timeout",
    "c": "Valid but not optimal",
    "d": "Invalid answer",
    "e": "Made-up node ids",
    "f": "Empty / no answer",
    "g": "Wrong algorithm / buggy code",
    "h": "Context overflow",
    "i": "Format error",
    "j": "Helper bug / other",
}
SIZES = ["small", "medium", "large", "stress"]
SIZE_LABEL = {"small": "Small (4-50)", "medium": "Medium (100-300)",
              "large": "Large (500-1,000)", "stress": "Stress (2,000)"}
SPLIT_SIZE = {"test_small": "small", "test_small_fresh": "small", "test_medium": "medium",
              "test_large": "large", "test_large30": "large",
              "test_stress": "stress", "test_stress30": "stress"}
GROUPS = ["Hand-written A / B / B v2", "S (mostly pre-fix helpers)", "S without size-aware rules",
          "Optimized, medium val", "Optimized, small val", "Gemma-4-12B (all harnesses)"]

# validated categorical slots 1-7 (light mode) + neutral gray for "Other"
SLOTS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2"]
OTHER = "#9c9c9c"


def group_of(row):
    h, m = row["harness"], row["model"]
    if m.startswith("gemma"):
        return GROUPS[5]
    if "medium val" in h:
        return GROUPS[3]
    if "small val" in h:
        return GROUPS[4]
    if h.startswith("S without size-aware"):
        return GROUPS[2]
    if h == "S" or h.startswith("S (") or h.startswith("S without check"):
        return GROUPS[1]
    return GROUPS[0]


def load(auto_only):
    rows = list(csv.DictReader(open(os.path.join(DIR, "annotation_sheet.csv"))))
    for r in rows:
        human = (r.get("human_category") or "").strip().lower()[:1]
        if human and not auto_only:
            r["cat"], r["src"] = human, ("claude" if "claude-check" in (r.get("notes") or "")
                                         else "team")
        else:
            r["cat"], r["src"] = r["auto_category"], "auto"
        r["size"] = SPLIT_SIZE.get(r["split"], "?")
        r["group"] = group_of(r)
    return rows


def crosstab(rows, key, cols):
    t = defaultdict(Counter)
    for r in rows:
        t[r["cat"]][r[key]] += 1
    cats = sorted(t, key=lambda c: -sum(t[c].values()))
    return cats, t


def write_tables(rows, key, cols, col_labels, stem, caption):
    cats, t = crosstab(rows, key, cols)
    total = Counter(r[key] for r in rows)
    with open(os.path.join(DIR, stem + ".csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["category", "name"] + cols + ["total"])
        for c in cats:
            w.writerow([c, NAMES.get(c, c)] + [t[c][k] for k in cols] + [sum(t[c].values())])
        w.writerow(["", "total"] + [total[k] for k in cols] + [len(rows)])
    # LaTeX (booktabs)
    head = " & ".join(["Error category"] + col_labels + ["Total"])
    # table* + resizebox so wide tables fit the ACL two-column layout
    lines = [r"\begin{table*}[t]", r"\centering\small",
             r"\resizebox{0.8\textwidth}{!}{%",
             r"\begin{tabular}{l" + "r" * (len(cols) + 1) + "}", r"\toprule",
             head + r" \\", r"\midrule"]
    for c in cats:
        cells = [str(t[c][k]) if t[c][k] else "--" for k in cols]
        lines.append(" & ".join([f"({c}) {NAMES.get(c, c)}"] + cells
                                + [str(sum(t[c].values()))]) + r" \\")
    lines += [r"\midrule",
              " & ".join(["Total"] + [str(total[k]) for k in cols] + [str(len(rows))]) + r" \\",
              r"\bottomrule", r"\end{tabular}}",
              rf"\caption{{{caption}}}", rf"\label{{tab:{stem}}}", r"\end{table*}"]
    open(os.path.join(DIR, stem + ".tex"), "w").write("\n".join(lines) + "\n")
    return cats, t


def agreement(rows):
    lab = [r for r in rows if (r.get("human_category") or "").strip()]
    lines = [f"rows with a human label: {len(lab)} of {len(rows)}"]
    if lab:
        agree = sum(r["human_category"].strip().lower()[:1] == r["auto_category"] for r in lab)
        lines.append(f"auto label == human label: {agree}/{len(lab)} "
                     f"({100 * agree / len(lab):.0f}%)")
        by = Counter((r["auto_category"], r["human_category"].strip().lower()[:1])
                     for r in lab if r["human_category"].strip().lower()[:1] != r["auto_category"])
        for (a, h), n in by.most_common():
            lines.append(f"  auto {a} -> human {h}: {n}")
        src = Counter("claude" if "claude-check" in (r.get("notes") or "") else "team" for r in lab)
        lines.append(f"labelled by: {dict(src)}")
    open(os.path.join(DIR, "agreement.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


def figure(rows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    overall = Counter(r["cat"] for r in rows)
    order = [c for c, _ in overall.most_common()]
    shown = order[:7]                         # 7 validated slots, rest -> Other
    color = {c: SLOTS[i] for i, c in enumerate(shown)}
    stack = shown + (["other"] if len(order) > 7 else [])

    def seg(r):
        return r["cat"] if r["cat"] in shown else "other"

    plt.rcParams.update({"font.size": 8, "font.family": "DejaVu Sans",
                         "axes.edgecolor": "#c8c8c8", "axes.linewidth": 0.6})
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.9), gridspec_kw={"wspace": 0.95})
    panels = [("size", SIZES, [SIZE_LABEL[s] for s in SIZES], "By graph size"),
              ("group", GROUPS, GROUPS, "By harness")]
    for ax, (key, cats, labels, title) in zip(axes, panels):
        cnt = {k: Counter(seg(r) for r in rows if r[key] == k) for k in cats}
        y = list(range(len(cats)))[::-1]
        left = [0] * len(cats)
        for s in stack:
            vals = [cnt[k][s] for k in cats]
            col = color.get(s, OTHER)
            ax.barh(y, vals, left=left, height=0.62, color=col,
                    edgecolor="white", linewidth=1.0)
            for yi, v, l in zip(y, vals, left):
                if v >= 2:
                    ink = "white" if s in ("a", "g") or col in (SLOTS[0], SLOTS[5], SLOTS[6]) \
                        else "#191919"
                    ax.text(l + v / 2, yi, str(v), ha="center", va="center",
                            fontsize=6.5, color=ink)
            left = [l + v for l, v in zip(left, vals)]
        for yi, tot in zip(y, left):
            ax.text(tot + 0.6, yi, f"n={tot}", va="center", fontsize=6.5, color="#666666")
        ax.set_yticks(y)
        ax.set_yticklabels(labels)
        ax.set_xlim(0, max(left) * 1.18 + 1)
        ax.set_xlabel("failed problems (count)", color="#666666")
        ax.set_title(title, loc="left", fontsize=8.5, color="#191919")
        ax.tick_params(colors="#666666", length=0)
        for sp in ("top", "right", "left"):
            ax.spines[sp].set_visible(False)
        ax.xaxis.grid(True, color="#ececec", linewidth=0.6)
        ax.set_axisbelow(True)
    handles = [plt.Rectangle((0, 0), 1, 1, color=color.get(s, OTHER)) for s in stack]
    names = [NAMES.get(s, "Other") if s != "other" else
             "Other (" + ", ".join(NAMES[c].lower() for c in order[7:]) + ")" for s in stack]
    fig.legend(handles, names, loc="upper center", ncol=3, frameon=False, fontsize=6.8,
               bbox_to_anchor=(0.5, 1.13), handlelength=1.0, columnspacing=1.2)
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(DIR, f"fig_error_categories.{ext}"), bbox_inches="tight",
                    dpi=220)
    print("wrote fig_error_categories.pdf/png")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--auto-only", action="store_true")
    args = ap.parse_args()
    rows = load(args.auto_only)
    src = Counter(r["src"] for r in rows)
    print(f"{len(rows)} rows; category source: {dict(src)}")
    write_tables(rows, "size", SIZES, [SIZE_LABEL[s] for s in SIZES],
                 "table_category_by_size",
                 f"Manual error analysis: {len(rows)} failed problems by error category and "
                 "graph size.")
    write_tables(rows, "group", GROUPS, ["Hand", "S", "S$-$size", "Opt-med", "Opt-small",
                                         "Gemma"],
                 "table_category_by_harness",
                 "Error categories by harness group. Hand = A, B, B v2; S$-$size = S without "
                 "size-aware rules; Opt-med / Opt-small = optimized with medium / small "
                 "validation.")
    models = sorted({r["model"] for r in rows})
    write_tables(rows, "model", models, models, "table_category_by_model",
                 "Error categories by model.")
    agreement(rows)
    overall = Counter(r["cat"] for r in rows)
    for c, n in overall.most_common():
        print(f"  ({c}) {NAMES.get(c, c):32s} {n}")
    figure(rows)


if __name__ == "__main__":
    main()
