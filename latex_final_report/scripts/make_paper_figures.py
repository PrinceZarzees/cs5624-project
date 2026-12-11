#!/usr/bin/env python3
"""Publication-style (ACL/ARR) figures for the final report.

    python latex_final_report/scripts/make_paper_figures.py

Writes vector PDFs (plus PNG previews) to latex_final_report/figs/paper/. Figures are drawn
at their printed size (ACL column = 3.03 in, text width = 6.3 in), so fonts print at 7-8 pt
and must be included with width=\\columnwidth or width=\\textwidth.

Data: analysis/stats/*.csv (accuracy and 95% bootstrap CIs over problems, 3 repeats
averaged) unless a function says otherwise.
"""
from __future__ import annotations

import collections
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Patch  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
STATS = ROOT / "analysis" / "stats"
OUT = ROOT / "latex_final_report" / "figs" / "paper"
OUT.mkdir(parents=True, exist_ok=True)

COL, FULL = 3.03, 6.3  # inches

# Okabe-Ito (colorblind-safe); gray for the starting point / reference.
C_BLUE, C_VERM, C_GREEN, C_ORANGE, C_SKY = "#0072B2", "#D55E00", "#009E73", "#E69F00", "#56B4E9"
C_GRAY, C_LIGHT, INK, GRID = "#9A9A9A", "#BFD9EC", "#222222", "#E3E3E3"

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["STIXGeneral", "DejaVu Serif"],
    "mathtext.fontset": "stix", "font.size": 8, "axes.labelsize": 8, "axes.titlesize": 8,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7,
    "axes.linewidth": 0.6, "axes.edgecolor": INK, "axes.labelcolor": INK,
    "xtick.color": INK, "ytick.color": INK, "text.color": INK,
    "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "xtick.major.size": 2.5, "ytick.major.size": 2.5,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlelocation": "left", "axes.titlepad": 4,
    "legend.frameon": False, "legend.handlelength": 1.2, "legend.columnspacing": 1.0,
    "lines.linewidth": 1.2, "errorbar.capsize": 1.5,
    "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.dpi": 300,
})
EB = dict(fmt="none", ecolor=INK, elinewidth=0.6, capsize=1.5, capthick=0.6)


def load(name):
    d = {}
    with open(STATS / name) as f:
        for r in csv.DictReader(f):
            if r["acc"]:
                d[(r["row"], r["col"])] = (float(r["acc"]), float(r["ci_lo"]), float(r["ci_hi"]))
    return d


def yerr(vals):
    return [[v[0] - v[1] for v in vals], [v[2] - v[0] for v in vals]]


def ygrid(ax, axis="y"):
    ax.grid(axis=axis, color=GRID, linewidth=0.4)
    ax.set_axisbelow(True)


def grouped(ax, groups, series, width=0.8):
    """series: list of (label, color, [(acc, lo, hi) per group])."""
    k = len(series); w = width / k
    for j, (lab, color, vals) in enumerate(series):
        xs = [i + (j - (k - 1) / 2) * w for i in range(len(groups))]
        ax.bar(xs, [v[0] for v in vals], w * 0.92, color=color, label=lab, linewidth=0)
        ax.errorbar(xs, [v[0] for v in vals], yerr=yerr(vals), **EB)
    ax.set_xticks(range(len(groups))); ax.set_xticklabels(groups)


def save(fig, name):
    fig.savefig(OUT / f"{name}.pdf")
    fig.savefig(OUT / f"{name}.png", dpi=220)
    plt.close(fig)
    print("wrote", OUT / f"{name}.pdf")


# ------------------------------------------------------------- agent loop
def fig_agent_loop():
    fig, ax = plt.subplots(figsize=(COL, 1.25))
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set_xlim(0, 100); ax.set_ylim(0, 40); ax.axis("off")

    def box(x, y, w, h, title, sub, fc="white", ec=INK):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1.2",
                                    fc=fc, ec=ec, lw=0.8))
        ax.text(x + w / 2, y + h - 2.2, title, ha="center", va="top", fontsize=7, weight="bold")
        ax.text(x + w / 2, y + h - 8.2, sub, ha="center", va="top", fontsize=5.8, linespacing=1.15)

    def arrow(x0, y0, x1, y1, label="", dx=0, dy=1.5):
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=6,
                                     color=INK, lw=0.6))
        if label:
            ax.text((x0 + x1) / 2 + dx, (y0 + y1) / 2 + dy, label, ha="center", fontsize=5.6,
                    style="italic")

    box(0.5, 9, 17, 22, "Problem", "random graph\n+ question", fc="#E6F0F8", ec=C_BLUE)
    box(22, 9, 20, 22, "Harness", "prompt + rules\n+ graph summary\n(no edge list)", fc="#E6F0F8", ec=C_BLUE)
    box(47, 9, 20, 22, "LLM", "Qwen3, Gemma,\nMistral, gpt-oss\n(temp. 0)", fc="#E6F0F8", ec=C_BLUE)
    box(79, 22, 20.5, 16, "Sandbox", "Python + graph\n30 s per call", fc="#FBEADF", ec=C_VERM)
    box(79, 1, 20.5, 16, "Scorer", "exact solver", fc="#E0F2EC", ec=C_GREEN)
    arrow(18.2, 20, 21.4, 20)
    arrow(42.6, 20, 46.4, 20)
    arrow(67.6, 25, 78.4, 31, "code", dy=1.8)
    arrow(78.4, 27, 67.6, 22, "output", dy=-5.2)
    arrow(67.6, 14, 78.4, 9, "answer", dy=-5.4)
    ax.text(57, 34.5, "up to 8 steps", ha="center", fontsize=5.6, style="italic")
    save(fig, "fig_agent_loop")


# ------------------------------------------------------ size drop + ablation
def fig_scale():
    d = load("t31_size_4b_14b.csv"); ab = load("t32_ablation.csv")
    fig, (a, b) = plt.subplots(1, 2, figsize=(FULL, 1.75), layout="constrained",
                               gridspec_kw={"width_ratios": [1, 1.15]})
    sizes = ["small", "medium", "large", "stress"]
    for model, color, mk, dx in (("4B", C_BLUE, "o", -0.05), ("14B", C_VERM, "s", 0.05)):
        v = [d[("B v2", f"{s} {model}")] for s in sizes]
        xs = [i + dx for i in range(4)]
        a.plot(xs, [t[0] for t in v], color=color, marker=mk, ms=3.2, label=f"Qwen3-{model}")
        a.errorbar(xs, [t[0] for t in v], yerr=yerr(v), fmt="none", ecolor=color,
                   elinewidth=0.6, capsize=1.5, capthick=0.6)
    a.set_xticks(range(4)); a.set_xticklabels(["4–50", "100–300", "500–1,000", "2,000"])
    a.set_xlabel("nodes per graph"); a.set_ylabel("accuracy (%)"); a.set_ylim(50, 102)
    a.legend(loc="lower left"); a.set_title("(a) Harness B v2 by graph size"); ygrid(a)

    rows = [("B v2", "B v2", C_GRAY), ("S (full)", "S (scale-aware)", C_BLUE),
            ("S − size-aware rules", "S w/o size-aware rules", C_VERM),
            ("S − answer file", "S w/o answer file", C_SKY),
            ("S − check helpers", "S w/o check helpers", C_SKY),
            ("S − never return nothing", "S w/o never-empty", C_SKY)]
    y = list(range(len(rows)))[::-1]
    for yi, (lab, key, c) in zip(y, rows):
        v = ab[(key, "stress30")]
        b.barh(yi, v[0], 0.7, color=c, linewidth=0)
        b.errorbar(v[0], yi, xerr=[[v[0] - v[1]], [v[2] - v[0]]], **EB)
        b.text(v[2] + 1.2, yi, f"{v[0]:.1f}", va="center", fontsize=6.5)
    b.set_yticks(y); b.set_yticklabels([r[0] for r in rows])
    b.set_xlim(0, 110); b.set_xticks([0, 25, 50, 75, 100]); b.set_xlabel("accuracy on stress30 (%)")
    b.set_title("(b) Ablation of S, Qwen3-14B"); ygrid(b, "x")
    save(fig, "fig_scale")


# ----------------------------------------------- medium-val optimizers + routing
def fig_opt_router():
    m = load("t33_optimizers_medval.csv"); r = load("t35_router.csv")
    fig, (a, b) = plt.subplots(1, 2, figsize=(FULL, 1.75), layout="constrained")
    keys = [("A (start)", "A (start)"), ("SkillOpt", "SkillOpt (A, med. val)"),
            ("GEPA", "GEPA (A, med. val)"), ("RRSI", "RRSI (A, med. val)")]
    grouped(a, [k for k, _ in keys],
            [("5-task mean", C_BLUE, [m[(k, "stress30")] for _, k in keys]),
             ("maximum clique", C_VERM, [m[(k, "max clique")] for _, k in keys])], width=0.7)
    a.set_ylim(0, 122); a.set_yticks([0, 25, 50, 75, 100]); a.set_ylabel("accuracy on stress30 (%)")
    a.legend(loc="upper left", ncol=2)
    a.set_title("(a) Optimizers with medium validation, Qwen3-14B"); ygrid(a)

    rows = [("A", "A", C_GRAY), ("router\n(small-val)", "rule router, small-val specialists", C_SKY),
            ("router\n(medium-val)", "rule router, medium-val specialists", C_SKY),
            ("learned\nrouter", "learned router", C_SKY)]
    vals = [r[(k, "stress30")] for _, k, _ in rows] + [(100.0, 100.0, 100.0)]
    cols = [c for *_, c in rows] + [C_BLUE]
    xs = range(len(vals))
    b.bar(xs, [v[0] for v in vals], 0.62, color=cols, linewidth=0)
    b.errorbar(xs, [v[0] for v in vals], yerr=yerr(vals), **EB)
    for x, v in zip(xs, vals):
        b.text(x, v[2] + 2, f"{v[0]:.1f}", ha="center", fontsize=6.5)
    b.set_xticks(list(xs)); b.set_xticklabels([n for n, *_ in rows] + ["S"])
    b.set_ylim(0, 110); b.set_yticks([0, 25, 50, 75, 100])
    b.set_ylabel("accuracy on stress30 (%)")
    b.set_title("(b) Routing between specialists vs. S (6 tasks)"); ygrid(b)
    save(fig, "fig_opt_router")


# ------------------------------------------------------------- tool ladder
def fig_tools():
    t = load("t36_tool_ladder.csv")
    tools = [("text only", "no tools (text only)"), ("Python,\nno NetworkX", "Python, NetworkX blocked"),
             ("NetworkX,\nno solvers", "NetworkX, solvers blocked"), ("full\nNetworkX", "full NetworkX")]
    fig, ax = plt.subplots(figsize=(COL, 1.85), layout="constrained")
    grouped(ax, [n for n, _ in tools],
            [("4–50 nodes", C_BLUE, [t[(k, "small")] for _, k in tools]),
             ("100–300", C_VERM, [t[(k, "medium")] for _, k in tools]),
             ("500–1,000", C_GREEN, [t[(k, "large")] for _, k in tools])])
    ax.set_ylim(0, 105); ax.set_ylabel("accuracy (%)")
    ax.legend(loc="upper left", ncol=3, bbox_to_anchor=(0, 1.13))
    ygrid(ax)
    save(fig, "fig_tools")


# ---------------------------------------------- Gemma transfer + re-tuning
def fig_gemma():
    tr = load("t37_gemma_transfer.csv"); g = load("t37_gemma_optimized.csv")
    fig, (a, b) = plt.subplots(1, 2, figsize=(FULL, 1.75), layout="constrained",
                               gridspec_kw={"width_ratios": [1.15, 1]})
    rows = ["no-library start", "hand-written recipes", "SkillOpt output", "full NetworkX + S"]
    y = list(range(len(rows)))[::-1]
    for yi, row in zip(y, rows):
        q = tr[(row, "Qwen stress30")]; gm = tr[(row, "Gemma stress30")]
        a.plot([gm[0], q[0]], [yi, yi], color=GRID, lw=2.2, zorder=1, solid_capstyle="butt")
        a.plot(q[0], yi, "o", color=C_BLUE, ms=4, zorder=3)
        a.plot(gm[0], yi, "s", color=C_VERM, ms=3.6, zorder=3)
        a.text(q[0] + 1.5, yi, f"{q[0]:.0f}", va="center", fontsize=6.5)
        a.text(gm[0] - 1.5, yi, f"{gm[0]:.0f}", va="center", ha="right", fontsize=6.5)
    a.set_yticks(y); a.set_yticklabels(rows); a.set_xlim(45, 106); a.set_ylim(-0.5, 4.1)
    a.set_xlabel("accuracy on stress30 (%)")
    a.legend(handles=[Line2D([], [], marker="o", color=C_BLUE, ls="", ms=4, label="Qwen3-14B (tuned on)"),
                      Line2D([], [], marker="s", color=C_VERM, ls="", ms=3.6, label="Gemma-4-12B (unchanged)")],
             loc="upper center", ncol=2, bbox_to_anchor=(0.5, 1.03))
    a.set_title("(a) Qwen-built harnesses run on Gemma"); ygrid(a, "x")

    sizes = [("4–50", "small"), ("100–300", "medium"), ("500–1,000", "large30"), ("2,000", "stress30")]
    grouped(b, [n for n, _ in sizes],
            [("tuned on Qwen", C_GRAY, [g[("SkillOpt, tuned on Qwen", s)] for _, s in sizes]),
             ("re-tuned on Gemma", C_BLUE, [g[("SkillOpt, tuned on Gemma", s)] for _, s in sizes])],
            width=0.7)
    b.set_ylim(0, 122); b.set_yticks([0, 25, 50, 75, 100])
    b.set_xlabel("nodes per graph"); b.set_ylabel("Gemma accuracy (%)")
    b.legend(loc="upper left", ncol=2)
    b.set_title("(b) SkillOpt harness on Gemma"); ygrid(b)
    save(fig, "fig_gemma")


# -------------------------------------------------------------- 14B vs 32B
def fig_14b_32b():
    d = load("t31_14b_32b.csv")
    harn = [("A", "A"), ("B", "B"), ("B v2", "B v2"), ("RRSI\n(14B-tuned)", "RRSI (A, med. val)"),
            ("S*", "S w/o check helpers")]
    fig, axes = plt.subplots(1, 2, figsize=(FULL, 1.75), layout="constrained", sharey=True)
    for ax, (split, title) in zip(axes, (("large30", "(a) large30 (500–1,000 nodes)"),
                                          ("stress30", "(b) stress30 (2,000 nodes)"))):
        grouped(ax, [n for n, _ in harn],
                [("Qwen3-14B", C_BLUE, [d[(k, f"{split} 14B")] for _, k in harn]),
                 ("Qwen3-32B", C_VERM, [d[(k, f"{split} 32B")] for _, k in harn])], width=0.7)
        ax.set_ylim(0, 122); ax.set_yticks([0, 25, 50, 75, 100]); ax.set_title(title); ygrid(ax)
    axes[0].set_ylabel("accuracy (%)"); axes[0].legend(loc="upper left", ncol=2)
    save(fig, "fig_14b_32b")


# ------------------------------------------------------- programs (HDA track)
def fig_hda():
    # analysis/C5_HDA_MODELS.md, phase 1: test accuracy averaged over the 5 test sizes.
    given = {"Qwen3-4B": [0.983, 0.967, 0.958, 0.960, 0.957], "Qwen3-14B": [0.941, 0.941, 0.927, 0.958, 0.967],
             "gpt-oss-120b": [0.994, 0.991, 0.996, 0.993, 0.993]}
    hidden = {"Qwen3-4B": [0.584, 0.564, 0.551, 0.573, 0.580], "Qwen3-14B": [0.422, 0.407, 0.391, 0.418, 0.430],
              "gpt-oss-120b": [0.988, 0.990, 0.996, 0.992, 0.993]}
    models = list(given)
    fig, ax = plt.subplots(figsize=(COL, 1.6), layout="constrained")
    w = 0.36
    for j, (src, lab, c) in enumerate(((given, "task statement given", C_BLUE),
                                       (hidden, "task inferred from 5 examples", C_VERM))):
        vals = [100 * sum(src[m]) / 5 for m in models]
        xs = [i + (j - 0.5) * w for i in range(3)]
        ax.bar(xs, vals, w * 0.92, color=c, label=lab, linewidth=0)
        for x, v in zip(xs, vals):
            ax.text(x, v + 1.5, f"{v:.0f}", ha="center", fontsize=6.5)
    ax.set_xticks(range(3)); ax.set_xticklabels(models)
    ax.set_ylim(0, 125); ax.set_yticks([0, 25, 50, 75, 100]); ax.set_ylabel("test accuracy (%)")
    ax.legend(loc="upper left", ncol=2, bbox_to_anchor=(0, 1.04)); ygrid(ax)
    save(fig, "fig_hda")


# ------------------------------------------------------------ proxy ranking
def fig_proxies():
    # results/qwen3-14b/harness_study/E20_proxy/results.md, subset "all" (170 candidates).
    rows = [("10 medium-graph problems", 0.566, 0.454, 0.656),
            ("medium + evolved rubric", 0.448, 0.315, 0.557),
            ("static harness features", 0.447, 0.306, 0.564),
            ("optimizer's validation score", 0.326, 0.192, 0.455),
            ("LLM judge, learned rubric", 0.290, 0.129, 0.426),
            ("LLM judge, zero-shot rubric", 0.242, 0.089, 0.389),
            ("10 small-graph problems", 0.184, 0.027, 0.329)]
    fig, ax = plt.subplots(figsize=(COL, 1.7), layout="constrained")
    y = list(range(len(rows)))[::-1]
    for yi, (lab, r, lo, hi) in zip(y, rows):
        c = C_BLUE if yi == y[0] else INK
        ax.plot([lo, hi], [yi, yi], color=c, lw=0.8)
        ax.plot(r, yi, "o", color=c, ms=3.2)
        ax.text(hi + 0.02, yi, f"{r:.2f}", va="center", fontsize=6.5)
    ax.set_yticks(y); ax.set_yticklabels([r[0] for r in rows])
    ax.axvline(0, color=C_GRAY, lw=0.5, ls="--")
    ax.set_xlim(-0.05, 0.8); ax.set_xlabel(r"Spearman $\rho$ with large-graph accuracy")
    ygrid(ax, "x")
    save(fig, "fig_proxies")


# ------------------------------------------------------ models by graph size
def fig_models_size():
    acc = collections.defaultdict(dict)
    with open(STATS / "t_models_by_size.csv") as f:
        for r in csv.DictReader(f):
            if r["acc"]:
                acc[r["row"]][r["col"]] = float(r["acc"])
    sizes = ["small", "medium", "large30", "stress30"]
    models = [("qwen3-14b", "Qwen3-14B", C_BLUE, "o"), ("qwen3-32b", "Qwen3-32B", C_VERM, "s"),
              ("mistral-small-24b", "Mistral-24B", C_GREEN, "^"), ("gpt-oss-20b", "gpt-oss-20b", C_ORANGE, "D")]
    fig, axes = plt.subplots(1, 2, figsize=(COL, 1.85), layout="constrained", sharey=True)
    for ax, (h, title) in zip(axes, (("B v2", "(a) B v2"), ("S", "(b) S"))):
        for key, name, c, mk in models:
            dd = acc.get(f"{key} / {h}", {})
            xs = [i for i, s in enumerate(sizes) if s in dd]
            ax.plot(xs, [dd[sizes[i]] for i in xs], color=c, marker=mk, ms=2.8, lw=1, label=name)
        ax.set_xticks(range(4)); ax.set_xticklabels(["≤50", "≤300", "≤1k", "2k"])
        ax.set_ylim(55, 102); ax.set_title(title); ygrid(ax)
    axes[0].set_ylabel("accuracy (%)")
    fig.supxlabel("nodes per graph", fontsize=7)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="outside upper center", ncol=4, fontsize=6.2, handlelength=1.4,
               columnspacing=0.7)
    save(fig, "fig_models_size")


if __name__ == "__main__":
    fig_agent_loop(); fig_scale(); fig_opt_router(); fig_tools(); fig_gemma()
    fig_14b_32b(); fig_hda(); fig_proxies(); fig_models_size()
