# Base-model reproduction check (4B vs `/home/zarzees5075/cs5624-qwen14b/experiments/final`)

## Headline numbers (RESULTS_INDEX.md)

| item | expected | recomputed | k | ok |
|---|---:|---:|---:|---|
| scaling A small | 89.3±1.6 | 89.3±1.6 | 3 | yes |
| scaling B large | 90.7±3.7 | 90.7±3.7 | 3 | yes |
| scaling v2 small | 95.8±1.4 | 95.8±1.4 | 3 | yes |
| scaling v2 large | 85.3±0.5 | 85.3±0.5 | 3 | yes |
| scaling B stress (k=4) | 74.5±8.4 | 74.5±8.4 | 4 | yes |
| scaling v2 stress | 73.3±0.9 | 73.3±0.9 | 3 | yes |
| tools v2 small | 96.4±0.3 | 96.4±0.3 | 3 | yes |
| text v2 small | 35.8±0.6 | 35.8±0.6 | 3 | yes |
| held-out A fresh | 88.4±1.3 | 88.4±1.3 | 3 | yes |
| held-out B fresh | 93.8±0.8 | 93.8±0.8 | 3 | yes |
| held-out v2 fresh | 95.8±0.8 | 95.8±0.8 | 3 | yes |

- E2_repeats/summary.csv: 12/12 cells match (mean, std, k).
- E2_repeats/gen_gap.csv: 3/3 rows match.
- E2_repeats/mcnemar.csv: 34/36 rows reproduced exactly from reconstructed per-problem correctness (2 skipped: per-problem correctness not recoverable).
- E2_tool_access/summary.csv: 36/36 runs match.
- E3_optimizers/summary.csv: 6/6 rows match (accepted, rounds, val, evals).
- E8_characteristics/characteristics.csv (rep1): 30 rows match, 15 skipped (harness lacks complete per-problem rep1 data).

## Mismatches

- none
