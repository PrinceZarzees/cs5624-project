#!/usr/bin/env python3
"""Extra figures for analysis/progress_report_all.md (PNG, written to analysis/figures_all/).

    python analysis/scripts/make_all_report_figures.py

Same style and palette as make_report_figures.py (validated categorical order:
blue, orange, aqua, yellow; gray = starting point). Each figure names its source file.
Values are direct-labeled because orange/aqua/yellow are below 3:1 contrast on white.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "figures_all"
OUT.mkdir(exist_ok=True)
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
GRAY, TEXT, TEXT2, GRID = "#a3a3a3", "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "text.color": TEXT,
    "axes.labelcolor": TEXT2, "axes.edgecolor": GRID, "axes.linewidth": 0.8,
    "xtick.color": TEXT2, "ytick.color": TEXT2, "axes.titlesize": 10.5,
    "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.titlepad": 10,
    "figure.dpi": 200, "savefig.bbox": "tight", "savefig.pad_inches": 0.08,
})


def clean(ax, grid_axis="y"):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis=grid_axis, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def save(fig, name):
    fig.savefig(OUT / name, facecolor="white")
    plt.close(fig)
    print("wrote", OUT / name)


def legend(ax, items, loc="upper left"):
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=c, label=l) for l, c in items], frameon=False, loc=loc,
              fontsize=8, ncol=len(items), handlelength=1.2, columnspacing=1.2)


# ------------------------------------------------- A: 14B -> 32B, same harnesses
def fig_32b():
    # results/qwen3-32b/RESULTS.md (5 tasks, 3 repeats). 14B scale-aware no-verify stress30 = 98.1
    # (6 runs, E16 + E16b); its 32B numbers are from results/qwen3-32b/scaling/baseline_c_scale_no_verify.
    harn = ["A", "B", "B v2", "RRSI\n(14B-tuned)", "scale-\naware*"]
    panels = [("large30 (500–1000 nodes)", [84.0, 78.9, 92.9, 95.8, 99.6], [87.3, 76.2, 90.9, 85.3, 93.6]),
              ("stress30 (2000 nodes)", [77.6, 74.7, 76.7, 89.6, 98.1], [75.6, 71.3, 83.6, 72.7, 93.3])]
    fig, axes = plt.subplots(1, 2, figsize=(8.0, 3.0), sharey=True)
    w = 0.36
    for ax, (title, q14, q32) in zip(axes, panels):
        for i, (a, b) in enumerate(zip(q14, q32)):
            ax.bar(i - w / 2 - 0.01, a, width=w, color=BLUE)
            ax.bar(i + w / 2 + 0.01, b, width=w, color=ORANGE)
            ax.text(i - w / 2, a + 1.5, f"{a:.0f}", ha="center", fontsize=7.2)
            ax.text(i + w / 2, b + 1.5, f"{b:.0f}", ha="center", fontsize=7.2)
        ax.set_xticks(range(len(harn))); ax.set_xticklabels(harn, fontsize=7.4)
        ax.set_ylim(0, 112); ax.set_title(title, fontsize=9.2, fontweight="normal", color=TEXT2)
        clean(ax)
    axes[0].set_ylabel("accuracy (%)")
    legend(axes[0], [("Qwen3-14B", BLUE), ("Qwen3-32B", ORANGE)])
    fig.suptitle("A bigger model does not fix large graphs; harness choice matters more",
                 x=0.06, y=1.06, ha="left", fontsize=10.5, fontweight="bold")
    save(fig, "figA_14b_vs_32b.png")


# --------------------------------------------------- B: HDA (programs) by model
def fig_hda():
    # analysis/C5_HDA_MODELS.md, phase 1, test accuracy averaged over the 5 test sizes (up to 10k-20k nodes).
    given = {"Qwen3-4B": [0.983, 0.967, 0.958, 0.960, 0.957], "Qwen3-14B": [0.941, 0.941, 0.927, 0.958, 0.967],
             "gpt-oss-120b": [0.994, 0.991, 0.996, 0.993, 0.993]}
    hidden = {"Qwen3-4B": [0.584, 0.564, 0.551, 0.573, 0.580], "Qwen3-14B": [0.422, 0.407, 0.391, 0.418, 0.430],
              "gpt-oss-120b": [0.988, 0.990, 0.996, 0.992, 0.993]}
    models = list(given)
    fig, ax = plt.subplots(figsize=(5.6, 2.8))
    w = 0.36
    for i, m in enumerate(models):
        g = 100 * sum(given[m]) / 5; h = 100 * sum(hidden[m]) / 5
        ax.bar(i - w / 2 - 0.01, g, width=w, color=BLUE)
        ax.bar(i + w / 2 + 0.01, h, width=w, color=ORANGE)
        ax.text(i - w / 2, g + 1.5, f"{g:.0f}", ha="center", fontsize=7.8)
        ax.text(i + w / 2, h + 1.5, f"{h:.0f}", ha="center", fontsize=7.8)
    ax.set_xticks(range(len(models))); ax.set_xticklabels(models)
    ax.set_ylim(0, 128); ax.set_yticks([0, 20, 40, 60, 80, 100]); ax.set_ylabel("test accuracy (%)")
    legend(ax, [("task statement given", BLUE), ("statement hidden (infer from 5 examples)", ORANGE)])
    ax.set_title("Writing programs: only the largest model infers hidden tasks")
    clean(ax)
    save(fig, "figB_hda_models.png")


# --------------------------------------------------------- C: proxy ranking
def fig_proxy():
    # results/qwen3-14b/harness_study/E20_proxy/results.md, subset "all" (170 candidate harnesses).
    rows = [("10 medium-graph problems (cheap_medium)", 0.566, 0.454, 0.656),
            ("medium + evolved rubric", 0.448, 0.315, 0.557),
            ("static harness features (ridge)", 0.447, 0.306, 0.564),
            ("optimizer's own small-graph validation", 0.326, 0.192, 0.455),
            ("LLM rubric, evolved (SkillLift-style)", 0.290, 0.129, 0.426),
            ("LLM rubric, zero-shot", 0.242, 0.089, 0.389),
            ("10 small-graph problems (cheap_small)", 0.184, 0.027, 0.329)]
    fig, ax = plt.subplots(figsize=(6.6, 2.9))
    y = list(range(len(rows)))[::-1]
    for yi, (lab, r, lo, hi) in zip(y, rows):
        ax.plot([lo, hi], [yi, yi], color=BLUE, lw=2, solid_capstyle="round", alpha=0.45)
        ax.plot([r], [yi], "o", color=BLUE, ms=7, mec="white", mew=1.5)
        ax.text(hi + 0.02, yi, f"{r:.2f}", va="center", fontsize=8)
    ax.set_yticks(y); ax.set_yticklabels([r[0] for r in rows], fontsize=8)
    ax.axvline(0, color=TEXT2, lw=0.8)
    ax.set_xlim(-0.05, 0.8); ax.set_xlabel("Spearman ρ with accuracy on 500–1000-node graphs (95% CI)")
    ax.set_title("Which cheap signal ranks harnesses for large graphs? (14B)")
    clean(ax, "x")
    save(fig, "figC_proxies.png")


if __name__ == "__main__":
    fig_32b(); fig_hda(); fig_proxy()
