# Gemma-4-12B-it results

These results are from the gh3 study (see `../qwen3-14b/gh3/PLAN.md`). Every
harness here was built on Qwen3-14B and run **unchanged** on Gemma, so these are
cross-model checks.

| Folder | What |
|---|---|
| `gh3_crossmodel/runs/<harness>/<split>/rep1/` | 7 gh3 harnesses × 11 test sets (seen, unseen and public benchmarks), single runs. Submit lines are in `gh3_crossmodel/JOBS.md` |
| `gh3_hda/programs/gemma_*` | Solver programs Gemma wrote, one per task (HDA track), in labelled or statement-only mode, with or without thinking |
| `gh3_hda/runs/gemma_*`, `gh3_hda/scores/gemma_*` | The synthesis logs and the scores of those programs |

To summarize: `python analysis/scripts/gh3_aggregate.py results/gemma-4-12b/gh3_crossmodel/runs`.
The headline numbers are in `analysis/PROGRESS_REPORT.pdf` §4.9.
Run outputs still show their original paths (`experiments/gh3/xmodel/...`,
`experiments/gh3/t5_hda/...`).
