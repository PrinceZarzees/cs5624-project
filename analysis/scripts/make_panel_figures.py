#!/usr/bin/env python3
"""Multi-panel figures for the final report (the charts from the Dec 1 slides, redrawn).

    python analysis/scripts/make_panel_figures.py

Numbers and 95% CIs come from analysis/stats/*.csv (bootstrap over problems, 3 repeats
averaged). Output goes to latex_final_report/figs/.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import matplotlib.pyplot as plt  # noqa: E402

from make_report_figures import AQUA, BLUE, GRAY, GRID, ORANGE, TEXT2, clean  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
STATS = ROOT / "analysis" / "stats"
OUT = ROOT / "latex_final_report" / "figs"


def load(name):
    """{(row, col): (acc, lo, hi)} from a stats CSV."""
    d = {}
    with open(STATS / name) as f:
        for r in csv.DictReader(f):
            if r["acc"]:
                d[(r["row"], r["col"])] = (float(r["acc"]), float(r["ci_lo"]), float(r["ci_hi"]))
    return d


def err(vals):
    """Asymmetric error-bar array from (acc, lo, hi) triples."""
    return [[v[0] - v[1] for v in vals], [v[2] - v[0] for v in vals]]


def bars(ax, x, vals, color, width, label=None, fmt="{:.0f}", fs=7.2):
    ax.bar(x, [v[0] for v in vals], width, color=color, label=label)
    ax.errorbar(x, [v[0] for v in vals], yerr=err(vals), fmt="none", ecolor=TEXT2,
                elinewidth=0.8, capsize=2)
    for xi, v in zip(x, vals):
        ax.text(xi, v[2] + 1.5, fmt.format(v[0]), ha="center", va="bottom", fontsize=fs)


def save(fig, name):
    fig.savefig(OUT / name, facecolor="white")
    plt.close(fig)
    print("wrote", OUT / name)


# ------------------------------------------------ 1: size drop + S ablation
def fig_scale():
    d = load("t31_size_4b_14b.csv")
    ab = load("t32_ablation.csv")
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 3.1), gridspec_kw={"width_ratios": [1, 1.15]})

    sizes = ["small", "medium", "large", "stress"]
    labels = ["small\n4–50", "medium\n100–300", "large\n500–1,000", "stress\n2,000"]
    for model, color, dx in (("4B", BLUE, -0.04), ("14B", ORANGE, 0.04)):
        v = [d[("B v2", f"{s} {model}")] for s in sizes]
        x = [i + dx for i in range(4)]
        a.errorbar(x, [t[0] for t in v], yerr=err(v), color=color, lw=2, marker="o", ms=5,
                   mec="white", mew=1.2, capsize=2, elinewidth=0.8)
        a.text(3.15, v[-1][0], f"Qwen3-{model}  {v[-1][0]:.0f}", va="center", fontsize=8,
               color=color)
    a.set_xticks(range(4)); a.set_xticklabels(labels)
    a.set_ylim(50, 103); a.set_xlim(-0.3, 4.0); a.set_ylabel("accuracy (%)")
    a.set_title("(a) A bigger model still falls at 2,000 nodes (B v2)")
    clean(a)

    rows = [("B v2 (best hand-written)", "B v2", GRAY),
            ("S, scale-aware (all 4 parts)", "S (scale-aware)", BLUE),
            ("S − size-aware rules", "S w/o size-aware rules", ORANGE),
            ("S − answer file", "S w/o answer file", "#8ab8ee"),
            ("S − check helpers", "S w/o check helpers", "#8ab8ee"),
            ("S − \"never return nothing\"", "S w/o never-empty", "#8ab8ee")]
    y = list(range(len(rows)))[::-1]
    for yi, (lab, key, c) in zip(y, rows):
        v = ab[(key, "stress30")]
        b.barh(yi, v[0], height=0.6, color=c)
        b.errorbar(v[0], yi, xerr=[[v[0] - v[1]], [v[2] - v[0]]], fmt="none", ecolor=TEXT2,
                   elinewidth=0.8, capsize=2)
        b.text(v[2] + 1.2, yi, f"{v[0]:.1f}", va="center", fontsize=7.6)
    b.set_yticks(y); b.set_yticklabels([r[0] for r in rows])
    b.set_xlim(0, 112); b.set_xlabel("accuracy on stress30 (%), Qwen3-14B")
    b.set_title("(b) Size-aware rules do almost all the work")
    clean(b, "x")
    fig.tight_layout(w_pad=2.5)
    save(fig, "fig_panel_scale.png")


# --------------------------------------- 2: medium-val optimizers + routing
def fig_opt_router():
    m = load("t33_optimizers_medval.csv")
    r = load("t35_router.csv")
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 3.1))

    keys = [("A\n(start)", "A (start)"), ("SkillOpt", "SkillOpt (A, med. val)"),
            ("GEPA", "GEPA (A, med. val)"), ("RRSI", "RRSI (A, med. val)")]
    w = 0.38
    for j, (col, color, lab) in enumerate((("stress30", BLUE, "5-task mean"),
                                            ("max clique", ORANGE, "max clique only"))):
        vals = [m[(k, col)] for _, k in keys]
        bars(a, [i + (j - 0.5) * w for i in range(4)], vals, color, w, label=lab)
    a.set_xticks(range(4)); a.set_xticklabels([k for k, _ in keys])
    a.set_ylim(0, 112); a.set_ylabel("accuracy on stress30 (%)")
    a.legend(frameon=False, fontsize=7.6, ncol=2, loc="upper left", bbox_to_anchor=(0, 1.12))
    a.set_title("(a) Medium validation: gains come from max clique", pad=20)
    clean(a)

    rows = [("A\n(start)", "A", GRAY),
            ("router,\nsmall-val", "rule router, small-val specialists", ORANGE),
            ("router,\nmedium-val", "rule router, medium-val specialists", "#8ab8ee"),
            ("learned\nrouter", "learned router", "#8ab8ee")]
    vals = [r[(k, "stress30")] for _, k, _ in rows] + [(100.0, 100.0, 100.0)]
    colors = [c for *_, c in rows] + [BLUE]
    names = [n for n, *_ in rows] + ["S\n(one harness)"]
    for i, (v, c) in enumerate(zip(vals, colors)):
        bars(b, [i], [v], c, 0.6)
    b.set_xticks(range(len(names))); b.set_xticklabels(names)
    b.set_ylim(0, 112); b.set_ylabel("accuracy on stress30, 6 tasks (%)")
    b.set_title("(b) One good harness beats routing", pad=20)
    clean(b)
    fig.tight_layout(w_pad=2.5)
    save(fig, "fig_panel_opt_router.png")


# ----------------------------------------------------- 3: tool ladder by size
def fig_tools_size():
    t = load("t36_tool_ladder.csv")
    tools = [("no tools", "no tools (text only)"), ("Python,\nno NetworkX", "Python, NetworkX blocked"),
             ("NetworkX,\nsolvers blocked", "NetworkX, solvers blocked"),
             ("full\nNetworkX", "full NetworkX")]
    fig, ax = plt.subplots(figsize=(5.6, 2.9))
    w = 0.26
    for j, (size, color, lab) in enumerate((("small", BLUE, "small (4–50)"),
                                            ("medium", ORANGE, "medium (100–300)"),
                                            ("large", AQUA, "large (500–1,000)"))):
        vals = [t[(k, size)] for _, k in tools]
        bars(ax, [i + (j - 1) * w for i in range(4)], vals, color, w, label=lab, fs=6.6)
    ax.set_xticks(range(4)); ax.set_xticklabels([n for n, _ in tools])
    ax.set_ylim(0, 112); ax.set_ylabel("accuracy (%)")
    ax.legend(frameon=False, fontsize=7.2, ncol=3, loc="upper left", bbox_to_anchor=(0, 1.04))
    ax.set_title("Writing code is the big step; the library adds the rest", pad=14)
    clean(ax)
    save(fig, "fig_tools_size.png")


# -------------------------------------------- 4: Gemma transfer + re-tuning
def fig_gemma_panel():
    g = load("t37_gemma_optimized.csv")
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 2.9), gridspec_kw={"width_ratios": [1.2, 1]})

    # (a) same as fig7_gemma (report Gemma table, stress30)
    rows = [("no-library start", 71, 54), ("hand-written recipes", 99, 61),
            ("SkillOpt output", 89, 72), ("full NetworkX + S", 100, 65)]
    y = list(range(len(rows)))[::-1]
    for yi, (lab, q, gm) in zip(y, rows):
        a.plot([gm, q], [yi, yi], color=GRID, lw=3, solid_capstyle="round", zorder=1)
        a.scatter([q], [yi], s=42, color=BLUE, zorder=3, edgecolor="white", linewidth=1.4)
        a.scatter([gm], [yi], s=42, color=ORANGE, zorder=3, edgecolor="white", linewidth=1.4)
        a.text(q + 1.8, yi, f"{q}", va="center", fontsize=7.4)
        a.text(gm - 1.8, yi, f"{gm}", va="center", ha="right", fontsize=7.4)
    a.scatter([], [], s=36, color=BLUE, label="Qwen3-14B (tuned on)")
    a.scatter([], [], s=36, color=ORANGE, label="Gemma-4-12B (unchanged)")
    a.legend(frameon=False, fontsize=7.4, ncol=2, loc="upper left", bbox_to_anchor=(0, 1.12))
    a.set_yticks(y); a.set_yticklabels([r[0] for r in rows])
    a.set_xlim(45, 108); a.set_xlabel("accuracy on stress30 (%)")
    a.set_title("(a) Harnesses tuned on Qwen lose 17–38 points on Gemma", pad=20)
    clean(a, "x")

    sizes = [("small", "small"), ("medium", "medium"), ("large30", "large30"),
             ("stress30\n(2,000)", "stress30")]
    w = 0.38
    for j, (key, color, lab) in enumerate((("SkillOpt, tuned on Qwen", GRAY, "SkillOpt tuned on Qwen"),
                                            ("SkillOpt, tuned on Gemma", BLUE, "SkillOpt tuned on Gemma"))):
        vals = [g[(key, s)] for _, s in sizes]
        bars(b, [i + (j - 0.5) * w for i in range(4)], vals, color, w, label=lab)
    b.set_xticks(range(4)); b.set_xticklabels([n for n, _ in sizes])
    b.set_ylim(0, 112); b.set_ylabel("Gemma accuracy (%)")
    b.legend(frameon=False, fontsize=7.4, ncol=2, loc="upper left", bbox_to_anchor=(0, 1.12))
    b.set_title("(b) Re-tuning on Gemma helps, except at 2,000 nodes", pad=20)
    clean(b)
    fig.tight_layout(w_pad=2.5)
    save(fig, "fig_gemma_panel.png")


if __name__ == "__main__":
    fig_scale(); fig_opt_router(); fig_tools_size(); fig_gemma_panel()
