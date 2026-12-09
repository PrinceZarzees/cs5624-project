# Report TODO (updated 2026-12-08 night)

All results are in: new models, 3 optimizer seeds, 32B with fixed S, stats, error analysis.
Only TEAM items remain (red [PENDING] in the PDF):

1. Error analysis: after you review your 25 rows in ../analysis/error_analysis/annotation_sheet.csv,
   rerun `analysis/scripts/error_summary.py` and fill the agreement sentence (how many labels you changed).
2. Contributions: Noman's contribution; who wrote which section ("writing" x3).
3. AI disclosure: tools used, the prompts, the free response.
4. Rewrite every paragraph in your own words (AI-text limit 12.5%).
5. Check the 10 bib entries marked `% verify` in yourbib.bib.

Regenerate: stats `analysis/scripts/stats_final.py`; model figure `scripts/fig_models_size.py`;
seed table is tables/optimizer_seeds.tex (from E19_optimizer_seeds/e19_summary.md).

---- older notes below ----

# Final report: open items

`main.tex` is a **draft written with AI help** (Claude). Every paragraph must be rewritten by the
team before submission (Pangram limit: 12.5%). Numbers already in the text come from
`analysis/progress_report_detailed.md` (final), the data files (Table 1) and the results READMEs.

Red `[PENDING: ...]` markers show what is still missing. Before submitting: `grep -n pending main.tex`
must return only the `\newcommand` line.

## Compiling
No TeX is installed on ARC for this account, so the draft has **not been compiled yet**. Upload the
folder (`main.tex`, `yourbib.bib`, `acl.sty`, `acl_natbib.bst`, `figs/`, `tables/`) to Overleaf, or
install TeX locally. Static checks pass: environments balanced, all 28 `\cite` keys in the bib, all
`\ref`s have labels. After the first compile, check that sections 1–7 fill **at least 8 pages**
(estimate: ~8–8.5 pages now, ~8.5–9 once the pending text is in).

## Pending items and who fills them

| Line (approx.) | Item | Filled by |
|---|---|---|
| §2 list, §5 Models | Final-round model names (Mistral-Small-3.1-24B, gpt-oss-20b): confirm both ran | runs agent (R1/R4) |
| Table 2 (`tab:scale`) caption | 95% CIs | stats agent → `analysis/stats/` |
| Table 3 (`tab:ablation`) caption | paired tests vs. B v2 + CIs | stats agent |
| §6.2 "Seeds" paragraph + Table `tab:seeds` | 3-seed optimizer results (14B, SkillOpt/GEPA/RRSI × small/medium val) | runs agent (R3) + stats agent; table file `optimizer_seeds.tex` |
| §6.2 end | Mistral optimized on itself, small vs medium val (R2) | runs agent |
| Table `tab:proxy` caption | Δρ (medium − validation score) with bootstrap CI | stats agent |
| Table `tab:models` | Mistral / gpt-oss rows (A, B, B v2, S on stress30); 32B with fixed full S (R5) | runs agent (R1, R4, R5) |
| Figure `fig:models` | `figs/fig_models_size.png`: accuracy vs size, all models, B v2 and S | runs/stats agent once R1/R4 finish |
| §6.6 "New models" paragraph | 2–4 sentences on the new models | team, from R1/R4 |
| §6.8 Cost | GPU-hours of the final-round runs | runs agent (sacct) |
| §6.9 Statistical analysis | `headline_ci.tex`, `gap_regression.tex` + 2–4 sentences | stats agent |
| §7 Error analysis | N, agreement (κ), `error_categories.tex`, findings paragraph | error-analysis agent + team labeling |
| §8 Contributions | Noman's contribution; who wrote which section | team |
| §9 Limitations | seeds: "1 or 3" | after R3 |
| AI disclosure | other tools, all prompts, free response | team |

## Generated tables (`\maybeinput`)
Each table is taken from `tables/<name>.tex` in this folder if it exists, otherwise from the repo path
the analysis scripts write. **Copy the final files into `tables/`** so the folder compiles on its own
(e.g. on Overleaf):

| Name in `tables/` | Repo path the scripts write | Expected content |
|---|---|---|
| `optimizer_seeds.tex` | `../analysis/stats/tables/optimizer_seeds.tex` | tabular: method × val setting, mean ± sd over 3 seeds, stress30 + small, accepted edits |
| `headline_ci.tex` | `../analysis/stats/tables/headline_ci.tex` | tabular: headline accuracies with 95% CI, Holm-adjusted p |
| `gap_regression.tex` | `../analysis/stats/tables/gap_regression.tex` | tabular: harness × log(nodes) slopes (clustered logistic) |
| `error_categories.tex` | `../analysis/error_analysis/tables/categories.tex` | tabular: failure category × harness/size counts |

The files must contain only a `tabular` (the `table` float and caption are in `main.tex`). If the
stats or error-analysis agents use other names, change the `\maybeinput` lines. The error codebook in
§7 should match the categories the labeling actually uses.

## Other checks before submission
- Bib entries marked `% verify` in `yourbib.bib` were added from memory (NetworkX, vLLM, ReAct, PAL,
  NLGraph, OPRO, DSPy, Qwen3, Barabási–Albert, Watts–Strogatz), and RRSI/SkillLift have incomplete
  author lists. Check each one on arXiv or in the venue.
- The abstract says "five open-weight models"; update it if the new models are added.
- `tables/dataset_stats.tex` is generated: `python3 latex_final_report/scripts/dataset_stats.py`
  (from the repo root).
- Figures in `figs/` are copies from `analysis/figures*`; only `fig1_agent_loop.png` is used now. The
  others are there in case the team wants them in place of tables.

## Build
`/home/zarzees5075/.conda/envs/tex/bin/tectonic -X compile main.tex` (run in this folder; writes main.pdf).
The BibTeX "another \bibstyle" message comes from the template (acl.sty + apalike) and is harmless.
