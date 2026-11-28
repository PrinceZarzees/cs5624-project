"""Paper figures (PNG + PDF) for the model comparison.

Sized for ACL: single column 3.3 in, full width 6.9 in.  Harness identity uses
the Okabe-Ito palette *and* a marker shape; the model is encoded by line style
and fill (base model dashed/hollow, new model solid/filled), so nothing relies
on colour alone.
"""
from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import TwoSlopeNorm  # noqa: E402

from layout import HARNESSES, SPLITS  # noqa: E402

COL1, COL2 = 3.3, 6.9
H_COLOR = {"baseline_a": "#0072B2", "baseline_b": "#E69F00", "baseline_b_v2": "#009E73"}
H_MARK = {"baseline_a": "o", "baseline_b": "s", "baseline_b_v2": "^"}
H_LABEL = {"baseline_a": "A (zero-shot)", "baseline_b": "B (hand-crafted)", "baseline_b_v2": "B v2"}
SPLIT_LABEL = {"test_small": "small", "test_medium": "medium", "test_large": "large", "test_stress": "stress"}
INK, MUTED, GRID = "#222222", "#666666", "#DDDDDD"

plt.rcParams.update({
    "font.size": 8, "axes.titlesize": 8, "axes.labelsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "legend.fontsize": 6.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED,
    "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.5, "axes.axisbelow": True, "pdf.fonttype": 42, "ps.fonttype": 42,
    "savefig.dpi": 300, "lines.linewidth": 1.4,
})


def _save(fig, out: Path, name: str) -> list[str]:
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for ext in ("pdf", "png"):
        p = out / f"{name}.{ext}"
        fig.savefig(p, bbox_inches="tight")
        paths.append(str(p))
    plt.close(fig)
    return paths


def _size_series(agg, h, m):
    a = agg[(agg.harness == h) & (agg.model == m)].copy()
    if a.empty:
        return a
    a["o"] = a.split.map(lambda s: SPLITS.index(s) if s in SPLITS else 9)
    return a.sort_values("o")


def _size_axis(ax, agg):
    xs = agg.groupby("split").mean_nodes.mean()
    ticks = sorted((v, s) for s, v in xs.items() if pd.notna(v))
    ax.set_xscale("log")
    ax.set_xticks([t for t, _ in ticks])
    ax.set_xticklabels([f"{SPLIT_LABEL.get(s, s)}\n({t:.0f})" for t, s in ticks])
    ax.minorticks_off()
    lo = max(0, 100 * (agg["mean"] - agg["std"]).min() - 5)
    ax.set_ylim(5 * math.floor(lo / 5), 100)


def _draw_series(ax, agg, h, m, base, dodge):
    a = _size_series(agg, h, m)
    if a.empty:
        return
    col = H_COLOR.get(h, INK)
    hollow = m == base
    ax.errorbar(a.mean_nodes.values * dodge, 100 * a["mean"].values, yerr=100 * a["std"].values, color=col,
                marker=H_MARK.get(h, "o"), ms=4, ls="--" if hollow else "-", capsize=2, elinewidth=0.8,
                mfc="white" if hollow else col, mec=col, mew=1)


def fig_accuracy_vs_size(agg: pd.DataFrame, base: str, new: str, out: Path):
    """Two versions: one column (all harnesses, dodged) and full width (one panel per harness)."""
    if agg is None or agg.empty:
        return []
    from matplotlib.lines import Line2D
    hs = [h for h in HARNESSES if h in set(agg.harness)]
    dodge = {base: 0.93, new: 1.07}
    paths = []
    # single column
    fig, ax = plt.subplots(figsize=(COL1, 2.4))
    for h in hs:
        for m in (base, new):
            _draw_series(ax, agg, h, m, base, dodge[m])
    _size_axis(ax, agg)
    ax.set_xlabel("split (mean nodes, log scale)")
    ax.set_ylabel("accuracy (%)")
    hh = [Line2D([], [], color=H_COLOR[h], marker=H_MARK[h], ls="", ms=4, label=H_LABEL[h]) for h in hs]
    mh = [Line2D([], [], color=MUTED, ls="--", marker="o", mfc="white", ms=4, label=base),
          Line2D([], [], color=MUTED, ls="-", marker="o", ms=4, label=new)]
    l1 = ax.legend(handles=hh, loc="lower left", frameon=False)
    ax.add_artist(l1)
    ax.legend(handles=mh, loc="lower center", bbox_to_anchor=(0.62, 0), frameon=False)
    paths += _save(fig, out, "fig_accuracy_vs_size")
    # small multiples
    fig, axes = plt.subplots(1, len(hs), figsize=(COL2, 2.1), sharey=True, squeeze=False)
    for ax, h in zip(axes[0], hs):
        for m in (base, new):
            _draw_series(ax, agg, h, m, base, dodge[m])
        _size_axis(ax, agg)
        ax.set_title(H_LABEL.get(h, h))
    axes[0][0].set_ylabel("accuracy (%)")
    axes[0][len(hs) // 2].set_xlabel("split (mean nodes, log scale)")
    axes[0][0].legend(handles=[Line2D([], [], color=MUTED, ls="--", marker="o", mfc="white", ms=4, label=base),
                               Line2D([], [], color=MUTED, ls="-", marker="o", ms=4, label=new)],
                      loc="lower left", frameon=False)
    fig.tight_layout(w_pad=0.8)
    paths += _save(fig, out, "fig_accuracy_vs_size_panels")
    return paths


def fig_gen_gap(gaps: pd.DataFrame, base: str, new: str, out: Path):
    if gaps is None or gaps.empty:
        return []
    kinds = [g for g in ("small−large", "small−stress") if g in set(gaps.gap)]
    fig, axes = plt.subplots(1, len(kinds), figsize=(COL1, 2.0), sharey=True, squeeze=False)
    hs = [h for h in HARNESSES if h in set(gaps.harness)]
    w = 0.38
    for ax, g in zip(axes[0], kinds):
        for j, m in enumerate((base, new)):
            vals, errs = [], []
            for h in hs:
                x = gaps[(gaps.harness == h) & (gaps.model == m) & (gaps.gap == g)]
                vals.append(100 * x.delta_gen.iloc[0] if len(x) else np.nan)
                errs.append(100 * x.se.iloc[0] if len(x) else 0)
            pos = np.arange(len(hs)) + (j - 0.5) * w
            colors = [H_COLOR.get(h, INK) for h in hs]
            ax.bar(pos, vals, w * 0.92, yerr=errs, capsize=2, color=colors if m == new else "white",
                   edgecolor=colors, linewidth=1.0, hatch=None if m == new else "////",
                   error_kw=dict(elinewidth=0.8, ecolor=INK), label=m)
        ax.axhline(0, color=INK, lw=0.6)
        ax.set_xticks(range(len(hs)))
        ax.set_xticklabels([H_LABEL[h].split(" (")[0] for h in hs])
        ax.set_title(g.replace("−", " − "))
        ax.grid(axis="x", visible=False)
    axes[0][0].set_ylabel("accuracy gap (points)")
    from matplotlib.patches import Patch
    fig.tight_layout(w_pad=0.6)
    fig.legend(handles=[Patch(facecolor="white", edgecolor=MUTED, hatch="////", label=base),
                        Patch(facecolor=MUTED, edgecolor=MUTED, label=new)], frameon=False,
               loc="lower center", bbox_to_anchor=(0.5, 0.99), ncol=2)
    return _save(fig, out, "fig_gen_gap_compare")


def fig_per_task_heatmap(diff: pd.DataFrame, base: str, new: str, out: Path):
    if diff is None or diff.empty:
        return []
    hs = [h for h in HARNESSES if h in set(diff.harness)]
    tasks = sorted(set(diff.task))
    splits = [s for s in SPLITS if s in set(diff.split)]
    vmax = max(5.0, float(np.nanmax(np.abs(100 * diff.delta.values))))
    norm = TwoSlopeNorm(vmin=-vmax, vcenter=0, vmax=vmax)
    fig, axes = plt.subplots(1, len(hs), figsize=(COL2, 0.32 * len(tasks) + 0.9), sharey=True, squeeze=False)
    im = None
    for ax, h in zip(axes[0], hs):
        M = np.full((len(tasks), len(splits)), np.nan)
        for _, r in diff[diff.harness == h].iterrows():
            if r.split in splits:
                M[tasks.index(r.task), splits.index(r.split)] = 100 * r.delta
        im = ax.imshow(M, cmap="RdBu", norm=norm, aspect="auto")
        for i in range(len(tasks)):
            for j in range(len(splits)):
                if not np.isnan(M[i, j]):
                    v = M[i, j]
                    ax.text(j, i, f"{v:+.0f}", ha="center", va="center", fontsize=6.5,
                            color="white" if abs(v) > 0.6 * vmax else INK)
        ax.set_xticks(range(len(splits)))
        ax.set_xticklabels([SPLIT_LABEL[s] for s in splits], rotation=35, ha="right", rotation_mode="anchor")
        ax.set_yticks(range(len(tasks)))
        ax.set_yticklabels([t.replace("_", " ") for t in tasks])
        ax.set_title(H_LABEL.get(h, h))
        ax.grid(False)
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.tick_params(length=0)
    cb = fig.colorbar(im, ax=axes[0].tolist(), shrink=0.9, pad=0.015)
    cb.set_label(f"{new} − {base} (points)")
    cb.outline.set_visible(False)
    return _save(fig, out, "fig_per_task_delta_heatmap")


def fig_tools(agg: pd.DataFrame, base: str, new: str, out: Path):
    if agg is None or agg.empty:
        return []
    hs = [h for h in HARNESSES if h in set(agg.harness)] + sorted(set(agg.harness) - set(HARNESSES))
    splits = [s for s in SPLITS if s in set(agg.split)]
    fig, axes = plt.subplots(1, len(hs), figsize=(COL2 if len(hs) > 1 else COL1, 2.0), sharey=True, squeeze=False)
    combos = [(base, "tools"), (base, "text"), (new, "tools"), (new, "text")]
    w = 0.2
    for ax, h in zip(axes[0], hs):
        col = H_COLOR.get(h, INK)
        for j, (m, mode) in enumerate(combos):
            vals, errs = [], []
            for s in splits:
                x = agg[(agg.harness == h) & (agg.model == m) & (agg["mode"] == mode) & (agg.split == s)]
                vals.append(100 * x["mean"].iloc[0] if len(x) else np.nan)
                errs.append(100 * x["std"].iloc[0] if len(x) else 0)
            pos = np.arange(len(splits)) + (j - 1.5) * w
            ax.bar(pos, vals, w * 0.9, yerr=errs, capsize=1.5,
                   color=col if mode == "tools" else "white", edgecolor=col, linewidth=0.9,
                   alpha=1.0 if m == new else 0.45, hatch=None if mode == "tools" else "////",
                   error_kw=dict(elinewidth=0.7, ecolor=INK))
        ax.set_xticks(range(len(splits)))
        ax.set_xticklabels([SPLIT_LABEL[s] for s in splits])
        ax.set_title(H_LABEL.get(h, h))
        ax.set_ylim(0, 100)
        ax.grid(axis="x", visible=False)
    axes[0][0].set_ylabel("accuracy (%)")
    from matplotlib.patches import Patch
    handles = [Patch(facecolor=MUTED, edgecolor=MUTED, alpha=0.45, label=f"{base} tools"),
               Patch(facecolor="white", edgecolor=MUTED, alpha=0.45, hatch="////", label=f"{base} text"),
               Patch(facecolor=MUTED, edgecolor=MUTED, label=f"{new} tools"),
               Patch(facecolor="white", edgecolor=MUTED, hatch="////", label=f"{new} text")]
    fig.legend(handles=handles, loc="upper center", ncol=4, frameon=False, bbox_to_anchor=(0.5, 1.08))
    fig.tight_layout()
    return _save(fig, out, "fig_tools_compare")


def fig_ablation_scatter(abl: pd.DataFrame, base: str, new: str, out: Path):
    if abl is None or abl.empty or not {base, new} <= set(abl.model):
        return []
    if "label" not in abl:
        abl = abl.assign(label="harness")
    order = ["val"] + SPLITS
    groups = sorted({(l, s) for l, s in zip(abl.label, abl.split)
                     if {base, new} <= set(abl[(abl.label == l) & (abl.split == s)].model)},
                    key=lambda g: (g[0], order.index(g[1]) if g[1] in order else 9))
    if not groups:
        return []
    multi = len({g[0] for g in groups}) > 1
    fig, axes = plt.subplots(1, len(groups), figsize=(min(COL2, 2.2 * len(groups) + 0.3), 2.2), squeeze=False)
    for ax, (lab, s) in zip(axes[0], groups):
        d = abl[(abl.split == s) & (abl.label == lab)].pivot_table(index="rule_index", columns="model", values="acc_drop")
        x, y = 100 * d[base].values, 100 * d[new].values
        lim = max(3, np.nanmax(np.abs(np.r_[x, y]))) * 1.15
        ax.axhline(0, color=GRID, lw=0.8)
        ax.axvline(0, color=GRID, lw=0.8)
        ax.plot([-lim, lim], [-lim, lim], color=MUTED, lw=0.6, ls=":")
        ax.scatter(x, y, s=16, color="#0072B2", edgecolor="white", linewidth=0.5, zorder=3)
        groups = {}
        for i, xi, yi in zip(d.index, x, y):
            if not (np.isnan(xi) or np.isnan(yi)):
                groups.setdefault((round(xi, 2), round(yi, 2)), []).append(str(int(i)))
        top = sorted(groups.items(), key=lambda kv: -max(abs(kv[0][0]), abs(kv[0][1])))[:4]
        for (xi, yi), ids in top:
            if max(abs(xi), abs(yi)) > 0:
                ax.annotate("r" + ",".join(ids), (xi, yi), xytext=(3, -6 if yi > 0 else 3),
                            textcoords="offset points", fontsize=5.5, color=INK)
        ax.set_xlim(-lim, lim)
        ax.set_ylim(-lim, lim)
        ax.set_aspect("equal")
        ax.set_title(f"{lab}, {SPLIT_LABEL.get(s, s)}" if multi else SPLIT_LABEL.get(s, s))
        ax.set_xlabel(f"drop {base} (pts)")
    axes[0][0].set_ylabel(f"drop {new} (pts)")
    fig.tight_layout()
    return _save(fig, out, "fig_ablation_drops")
