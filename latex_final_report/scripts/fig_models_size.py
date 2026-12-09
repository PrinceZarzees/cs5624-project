"""Accuracy by graph size per model, harnesses B v2 and S (small multiples).
Reads analysis/stats/t_models_by_size.csv; writes latex_final_report/figs/fig_models_size.{pdf,png}."""
import csv, collections, os
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
rows = list(csv.DictReader(open(os.path.join(ROOT, "analysis/stats/t_models_by_size.csv"))))
SIZES = ["small", "medium", "large30", "stress30"]
XLAB = ["≤50", "≤300", "≤1k", "2k"]
MODELS = [("qwen3-14b", "Qwen3-14B", "#257de0", "o"), ("qwen3-32b", "Qwen3-32B", "#f47230", "s"),
          ("mistral-small-24b", "Mistral-24B", "#00b894", "^"), ("gpt-oss-20b", "gpt-oss-20b", "#f2a600", "D")]
acc = collections.defaultdict(dict)
for r in rows:
    if r["acc"]:
        acc[r["row"]][r["col"]] = float(r["acc"])

plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False})
fig, axes = plt.subplots(1, 2, figsize=(3.4, 2.2), sharey=True)
for ax, (h, title) in zip(axes, [("B v2", "Hand-written B v2"), ("S", "Scale-aware S")]):
    for key, name, col, mk in MODELS:
        d = acc.get(f"{key} / {h}", {})
        xs = [i for i, s in enumerate(SIZES) if s in d]
        if not xs:
            continue
        ax.plot(xs, [d[SIZES[i]] for i in xs], color=col, lw=1.5, marker=mk, ms=4,
                markeredgecolor="white", markeredgewidth=0.6, label=name)
    ax.set_title(title, fontsize=8)
    ax.set_xticks(range(4)); ax.set_xticklabels(XLAB, fontsize=6.5)
    ax.set_ylim(55, 101); ax.grid(axis="y", color="#e5e5e5", lw=0.5); ax.set_axisbelow(True)
    ax.tick_params(colors="#555555", length=2)
axes[0].set_ylabel("Accuracy (%)")
fig.supxlabel("Nodes per graph", fontsize=7, y=0.1)
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="upper center", ncol=2, frameon=False, fontsize=6.5, bbox_to_anchor=(0.5, 1.0))
fig.tight_layout(rect=(0, 0.04, 1, 0.84))
out = os.path.join(ROOT, "latex_final_report/figs/fig_models_size")
fig.savefig(out + ".pdf"); fig.savefig(out + ".png", dpi=200)
print("wrote", out)
