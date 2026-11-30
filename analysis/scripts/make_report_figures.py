#!/usr/bin/env python3
"""Figures for analysis/progress_report.md (PNG, written to analysis/figures/).

    python analysis/scripts/make_report_figures.py

The numbers are the ones in the report tables (mean of 3 repeats unless the report
says otherwise); each figure names its source table in a comment.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "figures"
OUT.mkdir(exist_ok=True)

# Reference palette (light mode), fixed slot order; gray for "starting point".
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


# ---------------------------------------------------------------- 1: agent loop
def fig_agent_loop():
    fig, ax = plt.subplots(figsize=(7.2, 2.5))
    ax.set_xlim(0, 100); ax.set_ylim(0, 34); ax.axis("off")

    def box(x, y, w, h, title, sub, fc="#eef2f6", ec="#1f4e79"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.5",
                                    fc=fc, ec=ec, lw=1))
        ax.text(x + w / 2, y + h - 3.2, title, ha="center", va="top", fontsize=8.8, weight="bold")
        ax.text(x + w / 2, y + h - 7.6, sub, ha="center", va="top", fontsize=7.2, color=TEXT2,
                linespacing=1.35)

    def arrow(x0, y0, x1, y1, label="", dy=1.6, rad=0.0):
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=9,
                                     color=TEXT2, lw=0.9, connectionstyle=f"arc3,rad={rad}"))
        if label:
            ax.text((x0 + x1) / 2, (y0 + y1) / 2 + dy, label, ha="center", fontsize=6.8, color=TEXT2)

    box(0.5, 9, 18, 18, "Problem", "random graph\n+ question\n(e.g. shortest\npath 3 → 7)")
    box(26, 9, 22, 18, "Harness", "system prompt\n+ rules\n+ graph summary\n(n, m; no edge list)")
    box(53, 9, 18, 18, "LLM", "Qwen3-14B /\nGemma-4-12B\n(vLLM, temp 0)")
    box(79, 18.5, 20.5, 14, "Sandbox", "Python + graph G\nno internet\n30 s per call", fc="#fff4e5",
        ec=ORANGE)
    box(79, 0.5, 20.5, 14, "Scorer", "exact solver:\nvalid + optimal?", fc="#e8f7f2", ec=AQUA)
    arrow(19.5, 18, 25.5, 18)
    arrow(49, 18, 52.5, 18)
    arrow(71.6, 22, 78.6, 26.5, "code", dy=2.4)
    arrow(78.6, 23.5, 71.6, 19.5, "output", dy=-4.2)
    arrow(71.6, 13, 78.6, 8, "answer", dy=-4.6)
    ax.text(62, 31.5, "up to 8 code steps", ha="center", fontsize=7, color=TEXT2, style="italic")
    save(fig, "fig1_agent_loop.png")


# ---------------------------------------------------- 2: accuracy vs graph size
def fig_size():
    # Report §4.1/§4.2 (SUMMARY.md §1, best hand-written baseline "B v2").
    sizes = ["small\n4–50", "medium\n100–300", "large\n500–1000", "stress\n2000"]
    q4 = [95.8, 90.7, 85.3, 73.3]
    q14 = [99.8, 94.7, 96.0, 66.0]
    fig, ax = plt.subplots(figsize=(6.4, 2.9))
    x = range(len(sizes))
    ax.plot(x, q4, color=BLUE, lw=2, marker="o", ms=6, mec="white", mew=1.5)
    ax.plot(x, q14, color=ORANGE, lw=2, marker="o", ms=6, mec="white", mew=1.5)
    ax.text(3.08, q4[-1], "Qwen3-4B  73", va="center", fontsize=8.2, color=TEXT)
    ax.text(3.08, q14[-1], "Qwen3-14B  66", va="center", fontsize=8.2, color=TEXT)
    ax.text(-0.08, q14[0] + 2.2, "100", ha="center", fontsize=7.6, color=TEXT2)
    ax.text(-0.08, q4[0] - 5.0, "96", ha="center", fontsize=7.6, color=TEXT2)
    ax.set_xticks(list(x)); ax.set_xticklabels(sizes)
    ax.set_ylim(50, 105); ax.set_xlim(-0.3, 3.9)
    ax.set_ylabel("accuracy (%)")
    ax.set_title("Bigger model, same drop: accuracy falls on 2000-node graphs")
    clean(ax)
    save(fig, "fig2_size.png")


# -------------------------------------------------- 3: scale-aware ablation
def fig_ablation():
    # Report §4.3 table (stress30, 14B).
    rows = [("best hand-written baseline (v2)", 76.7, GRAY),
            ("scale-aware harness (all 4 parts)", 100.0, BLUE),
            ("  − size-aware rules", 68.2, ORANGE),
            ("  − answer file", 97.6, BLUE),
            ("  − check helpers", 98.1, BLUE),
            ("  − \"never return nothing\"", 99.8, BLUE)]
    fig, ax = plt.subplots(figsize=(6.4, 2.6))
    y = list(range(len(rows)))[::-1]
    for yi, (lab, v, c) in zip(y, rows):
        ax.barh(yi, v, height=0.56, color=c, alpha=1 if c != BLUE or "all 4" in lab else 0.55)
        ax.text(v + 1, yi, f"{v:.1f}", va="center", fontsize=8)
    ax.set_yticks(y); ax.set_yticklabels([r[0] for r in rows])
    ax.set_xlim(0, 110); ax.set_xlabel("accuracy on stress30 (%), 2000-node graphs")
    ax.set_title("Size-aware rules do almost all the work")
    clean(ax, "x")
    save(fig, "fig3_ablation.png")


# ------------------------------------------------------------- 4: tool ladder
def fig_tools():
    # Report §4.5 (14B, small graphs).
    rows = [("no tools", 38), ("Python,\nno NetworkX", 77), ("NetworkX,\nsolvers blocked", 72),
            ("full\nNetworkX", 93)]
    fig, ax = plt.subplots(figsize=(5.4, 2.6))
    for i, (lab, v) in enumerate(rows):
        ax.bar(i, v, width=0.55, color=GRAY if i == 0 else BLUE)
        ax.text(i, v + 2, f"{v}", ha="center", fontsize=8.4)
    ax.set_xticks(range(len(rows))); ax.set_xticklabels([r[0] for r in rows])
    ax.set_ylim(0, 105); ax.set_ylabel("accuracy (%)")
    ax.set_title("Writing code is the big step; the library adds 10–15")
    clean(ax)
    save(fig, "fig5_tools.png")


# -------------------------------------------------------------- 5: optimizers
def fig_optimizers():
    # Report §5.4 table (14B, start baseline_a, medium-graph validation, stress30, 3 repeats).
    rows = [("start\n(baseline_a)", 77.6, GRAY), ("SkillOpt", 90.4, BLUE), ("GEPA", 88.0, BLUE),
            ("RRSI", 89.6, BLUE)]
    fig, ax = plt.subplots(figsize=(5.0, 2.6))
    for i, (lab, v, c) in enumerate(rows):
        ax.bar(i, v, width=0.55, color=c)
        ax.text(i, v + 2, f"{v:.1f}", ha="center", fontsize=8.4)
    ax.set_xticks(range(len(rows))); ax.set_xticklabels([r[0] for r in rows])
    ax.set_ylim(0, 105); ax.set_ylabel("accuracy on stress30 (%)")
    ax.set_title("With medium-graph validation, all 3 optimizers gain 10–13 points")
    clean(ax)
    save(fig, "fig4_optimizers.png")


# ----------------------------------------------------------------- 6: gh3
def fig_gh3():
    # Report §5.8 table (14B, no graph library except the reference row).
    harn = ["starting point\n(Python, no NetworkX)", "hand-written task\nrecipes (t1_s3)",
            "optimizer output\n(SkillOpt)", "reference: full\nNetworkX + scale-aware"]
    seen = [71, 99, 89, 100]
    unseen_small = [71, 77, 86, 75]
    unseen_large = [82, 90, 86, 81]
    unseen_np = [24, 21, 35, 32]
    series = [("seen tasks, stress30", seen, BLUE), ("unseen tasks, small", unseen_small, ORANGE),
              ("unseen tasks, large", unseen_large, GRAY), ("unseen NP-hard", unseen_np, AQUA)]
    fig, ax = plt.subplots(figsize=(7.0, 3.0))
    w = 0.2
    for k, (lab, vals, c) in enumerate(series):
        xs = [i + (k - 1.5) * (w + 0.015) for i in range(len(harn))]
        ax.bar(xs, vals, width=w, color=c, label=lab)
        for xv, v in zip(xs, vals):
            ax.text(xv, v + 1.5, f"{v}", ha="center", fontsize=7)
    ax.set_xticks(range(len(harn))); ax.set_xticklabels(harn, fontsize=7.8)
    ax.set_ylim(0, 112); ax.set_ylabel("accuracy (%)")
    ax.legend(frameon=False, fontsize=7.0, ncol=4, loc="upper left", bbox_to_anchor=(0, 1.02), handlelength=1.2, columnspacing=1.0)
    ax.set_title("gh3: on unseen tasks, no library ≈ full NetworkX", pad=18)
    clean(ax)
    save(fig, "fig6_gh3.png")


# ------------------------------------------------------- 7: Qwen vs Gemma
def fig_gemma():
    # Report §5.9 table (stress30; Qwen = 3-run means; Gemma start and a_so_big6 = 3-run means, others single runs).
    rows = [("starting point (Python, no NetworkX)", 71, 54),
            ("hand-engineered rules (t1_s3)", 99, 61),
            ("optimizer output, SkillOpt (a_so_big6)", 89, 72),
            ("hand-written solvers (t2_solvers)", 93, 80),
            ("reference: full NetworkX + scale-aware", 100, 69)]
    fig, ax = plt.subplots(figsize=(6.6, 2.7))
    y = list(range(len(rows)))[::-1]
    for yi, (lab, q, g) in zip(y, rows):
        ax.plot([g, q], [yi, yi], color=GRID, lw=3, solid_capstyle="round", zorder=1)
        ax.scatter([q], [yi], s=46, color=BLUE, zorder=3, edgecolor="white", linewidth=1.5)
        ax.scatter([g], [yi], s=46, color=ORANGE, zorder=3, edgecolor="white", linewidth=1.5)
        ax.text(q + 1.8, yi, f"{q}", va="center", fontsize=7.6)
        ax.text(g - 1.8, yi, f"{g}", va="center", ha="right", fontsize=7.6)
    ax.scatter([], [], s=40, color=BLUE, label="Qwen3-14B (tuned on)")
    ax.scatter([], [], s=40, color=ORANGE, label="Gemma-4-12B (unchanged harness)")
    ax.legend(frameon=False, fontsize=7.6, ncol=2, loc="upper left", bbox_to_anchor=(0, 1.13))
    ax.set_yticks(y); ax.set_yticklabels([r[0] for r in rows], fontsize=7.8)
    ax.set_xlim(45, 108); ax.set_xlabel("accuracy on stress30 (%)")
    ax.set_title("Harnesses tuned on Qwen lose 13–38 points on Gemma", pad=22)
    clean(ax, "x")
    save(fig, "fig7_gemma.png")


if __name__ == "__main__":
    fig_agent_loop(); fig_size(); fig_ablation(); fig_tools(); fig_optimizers(); fig_gh3(); fig_gemma()
