# analysis/

Everything that combines results across experiments and models.

| Path | What |
|---|---|
| `PROGRESS_REPORT.pdf` | The plain-language progress report. Its source is `progress_report.md`; rebuild with `python analysis/scripts/make_report_pdf.py analysis/progress_report.md analysis/PROGRESS_REPORT.pdf` (needs `reportlab`) |
| `compare_4b_14b/SUMMARY.md` | Qwen3-4B vs Qwen3-14B on the original experiments, with significance tests. Tables are in `tables/` (LaTeX) and `csv/`; figures are in `figures/` |
| `compare_4b_14b/NEW_EXPERIMENTS.md` | 14B-only experiments (E3 new starts, E6 full benchmarks, E15–E18) |
| `scripts/compare_4b_14b/` | Generator for SUMMARY.md. It reads the 4B folders from `master` (`experiments/final`, ...); pass `--base` with their location |
| `scripts/summarize_new.py` | Generator for NEW_EXPERIMENTS.md (reads `results/qwen3-14b/harness_study`) |
| `scripts/gh3_aggregate.py` | Table for any gh3-style run folder, e.g. `results/qwen3-14b/gh3/final/runs` or `results/gemma-4-12b/gh3_crossmodel/runs` |
| `scripts/make_report_pdf.py` | Markdown → PDF for the report |
