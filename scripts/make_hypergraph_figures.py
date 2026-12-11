#!/usr/bin/env python3
"""Generate publication-quality figures for the hypergraph experiments."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
EXP_DIR = ROOT / "experiments/final/E_hypergraph"
FIG_DIR = EXP_DIR / "figures"

SPLITS = ["test_small_fresh", "test_medium", "test_large"]
SPLIT_TITLES = {
    "test_small_fresh": "Small (6–25 nodes)",
    "test_medium": "Medium (30–80 nodes)",
    "test_large": "Large (100–292 nodes)",
}

HARNESS_STYLE = {
    "hg_baseline_a": {
        "label": "hg_baseline_a (N-Set, no tools, k=3)",
        "short": "hg_baseline_a",
        "color": "#4C78A8",
        "marker": "s",
        "ls": "--",
    },
    "hg_baseline_b_v2": {
        "label": "hg_baseline_b_v2 (Python sandbox, k=3)",
        "short": "hg_baseline_b_v2",
        "color": "#F58518",
        "marker": "^",
        "ls": "-.",
    },
    "hg_skillopt": {
        "label": "hg_skillopt (SkillOpt, k=1)",
        "short": "hg_skillopt",
        "color": "#B279A2",
        "marker": "D",
        "ls": ":",
    },
    "hg_optimized": {
        "label": "hg_optimized (Meta-Harness, k=3)",
        "short": "hg_optimized",
        "color": "#54A24B",
        "marker": "o",
        "ls": "-",
    },
}

TASK_FAMILIES = [
    ("Low-Order", [
        ("hg_vertex_count", "Vertex Count"),
        ("hg_hyperedge_count", "Hyperedge Count"),
        ("hg_vertex_degree", "Vertex Degree"),
        ("hg_vertex_connection", "Vertex Connection"),
        ("hg_connected_vertices", "Connected Vertices"),
        ("hg_disconnected_vertices", "Disconnected Vertices"),
        ("hg_shortest_path", "Shortest Path"),
        ("hg_reachability", "Reachability"),
    ]),
    ("High-Order", [
        ("hg_hyperedge_degree", "Hyperedge Degree"),
        ("hg_vertexset_connection", "Vertex-Set Connection"),
        ("hg_vertexset_in_hyperedge", "Vertex-Set in Hyperedge"),
        ("hg_hyperedge_in_hyperedge", "Hyperedge in Hyperedge"),
        ("hg_shared_vertices", "Shared Vertices"),
    ]),
    ("Isomorphism", [
        ("hg_isomorphism", "Isomorphism"),
    ]),
]


def load_mean_nodes() -> dict[str, float]:
    mean_nodes: dict[str, float] = {}
    for sp in SPLITS:
        summary_path = EXP_DIR / "baselines/hg_baseline_b_v2" / sp / "summary.json"
        with open(summary_path) as f:
            data = json.load(f)
        mean_nodes[sp] = float(data["overall"]["mean_nodes"])
    return mean_nodes


def load_csv(path: Path) -> list[dict[str, str]]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def save_figure(fig: plt.Figure, stem: str) -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(FIG_DIR / f"{stem}.{ext}", bbox_inches="tight", dpi=240)
    plt.close(fig)


def plot_accuracy_vs_size() -> None:
    summary_rows = load_csv(EXP_DIR / "summary.csv")
    gap_rows = load_csv(EXP_DIR / "gen_gap.csv")
    mean_nodes = load_mean_nodes()

    plt.rcParams.update({
        "font.size": 9.5,
        "axes.titlesize": 10.5,
        "axes.labelsize": 9.5,
        "legend.fontsize": 8.2,
    })

    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(10.6, 3.9), gridspec_kw={"width_ratios": [1.35, 1.0]}
    )

    harnesses = ["hg_baseline_a", "hg_baseline_b_v2", "hg_skillopt", "hg_optimized"]
    xs = [mean_nodes[sp] for sp in SPLITS]

    for h in harnesses:
        st = HARNESS_STYLE[h]
        rows = {r["split"]: r for r in summary_rows if r["harness"] == h}
        ys = [float(rows[sp]["mean"]) * 100.0 for sp in SPLITS]
        yerrs = [float(rows[sp]["std"]) * 100.0 for sp in SPLITS]
        ax1.errorbar(
            xs,
            ys,
            yerr=yerrs,
            marker=st["marker"],
            linestyle=st["ls"],
            color=st["color"],
            linewidth=2.0,
            markersize=6.0,
            capsize=3.5,
            label=st["label"],
            zorder=4 if h == "hg_optimized" else 3,
        )

    # Annotate key points for primary 3-repeat harnesses
    for sp, x in zip(SPLITS, xs):
        for h in ["hg_optimized", "hg_baseline_b_v2", "hg_baseline_a"]:
            row = next(r for r in summary_rows if r["harness"] == h and r["split"] == sp)
            val = float(row["mean"]) * 100.0
            if h == "hg_optimized":
                offset = (0, 7)
            elif h == "hg_baseline_b_v2":
                offset = (0, -13)
            else:
                offset = (0, 8) if sp == "test_medium" else (0, -13)
            ax1.annotate(
                f"{val:.1f}%",
                (x, val),
                xytext=offset,
                textcoords="offset points",
                ha="center",
                fontsize=7.8,
                fontweight="bold" if h == "hg_optimized" else "normal",
                color=HARNESS_STYLE[h]["color"],
            )

    ax1.set_xscale("log")
    ax1.set_xticks(xs)
    ax1.set_xticklabels([f"Small\n({xs[0]:.1f})", f"Medium\n({xs[1]:.1f})", f"Large\n({xs[2]:.1f})"])
    ax1.minorticks_off()
    ax1.set_xlim(10, 270)
    ax1.set_ylim(44, 103)
    ax1.set_xlabel("Split & Mean Vertices (log scale)")
    ax1.set_ylabel("Accuracy (%)")
    ax1.set_title("(a) Accuracy Across Hypergraph Scales")
    ax1.grid(True, which="major", alpha=0.28, linestyle="--")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(loc="center right", bbox_to_anchor=(0.99, 0.43), frameon=True, framealpha=0.95)

    # Panel (b): Small-to-Large Generalization Gap (pp)
    gap_map = {r["harness"]: r for r in gap_rows}
    bar_labels = [
        "hg_baseline_a\n(N-Set, no tools)",
        "hg_baseline_b_v2\n(Sandbox + rules)",
        "hg_skillopt\n(SkillOpt, k=1)",
        "hg_optimized\n(Meta-Harness)",
    ]
    gaps = [float(gap_map[h]["delta_gen"]) * 100.0 for h in harnesses]
    gap_stds = [float(gap_map[h]["std"]) * 100.0 for h in harnesses]
    bar_colors = [HARNESS_STYLE[h]["color"] for h in harnesses]

    x_pos = np.arange(len(harnesses))
    bars = ax2.bar(
        x_pos,
        gaps,
        yerr=gap_stds,
        capsize=4,
        width=0.56,
        color=bar_colors,
        edgecolor="#222222",
        linewidth=0.7,
        alpha=0.92,
    )
    for bar, val, std in zip(bars, gaps, gap_stds):
        label_y = val + std + 0.8
        ax2.text(
            bar.get_x() + bar.get_width() / 2.0,
            label_y,
            f"+{val:.2f} pp" if std == 0 else f"+{val:.2f} pp\n(±{std:.2f})",
            ha="center",
            va="bottom",
            fontsize=7.6,
            fontweight="bold",
        )

    ax2.set_xticks(x_pos)
    ax2.set_xticklabels(bar_labels, fontsize=7.8)
    ax2.set_ylim(0, 36.5)
    ax2.set_ylabel(r"Generalization Gap $\Delta_{\mathrm{gen}}$ (Small $-$ Large, pp)")
    ax2.set_title("(b) Small-to-Large Generalization Gap (Lower is Better)")
    ax2.grid(True, axis="y", alpha=0.28, linestyle="--")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    fig.tight_layout(w_pad=2.2)
    save_figure(fig, "hypergraph_accuracy_vs_size")


def plot_accuracy_by_task() -> None:
    task_rows = load_csv(EXP_DIR / "summary_by_task.csv")
    lookup = {(r["harness"], r["split"], r["task"]): r for r in task_rows}

    ordered_tasks: list[tuple[str, str, str]] = []
    family_spans: list[tuple[str, int, int]] = []
    idx = 0
    for fam_name, items in TASK_FAMILIES:
        start = idx
        for tid, label in items:
            ordered_tasks.append((fam_name, tid, label))
            idx += 1
        family_spans.append((fam_name, start, idx - 1))

    n_tasks = len(ordered_tasks)
    harnesses = ["hg_baseline_a", "hg_baseline_b_v2", "hg_optimized"]

    plt.rcParams.update({
        "font.size": 8.8,
        "axes.titlesize": 10.0,
        "axes.labelsize": 9.0,
        "legend.fontsize": 8.5,
    })

    fig, axes = plt.subplots(1, 3, figsize=(13.2, 6.8), sharey=True)
    y_base = np.arange(n_tasks)[::-1]
    bar_h = 0.25
    offsets = {"hg_baseline_a": bar_h, "hg_baseline_b_v2": 0.0, "hg_optimized": -bar_h}

    for ax, sp in zip(axes, SPLITS):
        # Subtle alternating family background shading
        for fam_name, start, end in family_spans:
            if fam_name == "High-Order":
                y_top = (n_tasks - 1 - start) + 0.48
                y_bot = (n_tasks - 1 - end) - 0.48
                ax.axhspan(y_bot, y_top, color="#F2F4F8", zorder=0)
            elif fam_name == "Isomorphism":
                y_top = (n_tasks - 1 - start) + 0.48
                y_bot = (n_tasks - 1 - end) - 0.48
                ax.axhspan(y_bot, y_top, color="#FFF7EC", zorder=0)

        for h in harnesses:
            st = HARNESS_STYLE[h]
            ys = y_base + offsets[h]
            vals = [float(lookup[(h, sp, tid)]["accuracy_mean"]) * 100.0 for _, tid, _ in ordered_tasks]
            stds = [float(lookup[(h, sp, tid)]["accuracy_std"]) * 100.0 for _, tid, _ in ordered_tasks]
            bars = ax.barh(
                ys,
                vals,
                height=bar_h * 0.92,
                xerr=stds,
                error_kw={"elinewidth": 0.9, "capsize": 1.8, "ecolor": "#333333"},
                color=st["color"],
                edgecolor="#222222",
                linewidth=0.4,
                label=st["label"],
                zorder=3,
            )
            for bar, v, s in zip(bars, vals, stds):
                if h == "hg_optimized" or v < 85.0:
                    ax.text(
                        min(v + s + 1.4, 101.4),
                        bar.get_y() + bar.get_height() / 2.0,
                        f"{v:.0f}%",
                        va="center",
                        ha="left",
                        fontsize=6.5,
                        color="#111111" if h == "hg_optimized" else "#444444",
                        fontweight="bold" if h == "hg_optimized" else "normal",
                    )

        # Family divider lines
        for fam_name, start, end in family_spans[:-1]:
            sep_y = (n_tasks - 1 - end) - 0.5
            ax.axhline(sep_y, color="#666666", linestyle="--", linewidth=0.9, zorder=2)

        ax.set_xlim(0, 112)
        ax.set_xticks([0, 25, 50, 75, 100])
        ax.set_xlabel("Accuracy (%)")
        ax.set_title(SPLIT_TITLES[sp], fontweight="bold")
        ax.grid(True, axis="x", alpha=0.25, linestyle=":")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    axes[0].set_yticks(y_base)
    axes[0].set_yticklabels([label for _, _, label in ordered_tasks], fontsize=8.5)
    axes[0].set_ylim(-0.6, n_tasks - 0.4)

    # Family group badges on right margin of rightmost plot
    for fam_name, start, end in family_spans:
        y_mid = ((n_tasks - 1 - start) + (n_tasks - 1 - end)) / 2.0
        axes[2].text(
            114.0,
            y_mid,
            fam_name,
            va="center",
            ha="left",
            fontsize=8.5,
            fontweight="bold",
            color="#333333",
            rotation=270 if fam_name != "Isomorphism" else 0,
        )

    handles = [
        mpatches.Patch(color=HARNESS_STYLE[h]["color"], label=HARNESS_STYLE[h]["label"])
        for h in harnesses
    ]
    fig.legend(
        handles=handles,
        loc="upper center",
        bbox_to_anchor=(0.5, 1.02),
        ncol=3,
        frameon=True,
        framealpha=0.95,
    )
    fig.suptitle(
        "Per-Task Hypergraph Reasoning Accuracy Across Scales (3 Repeats, Qwen3-4B BF16)",
        y=1.06,
        fontsize=11.0,
        fontweight="bold",
    )
    fig.tight_layout(rect=[0, 0, 0.97, 0.98], w_pad=1.3)
    save_figure(fig, "hypergraph_accuracy_by_task")


def main() -> None:
    plot_accuracy_vs_size()
    plot_accuracy_by_task()
    print(f"Generated figures in {FIG_DIR}")


if __name__ == "__main__":
    main()
