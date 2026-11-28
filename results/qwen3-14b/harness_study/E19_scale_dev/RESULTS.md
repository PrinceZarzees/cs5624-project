# C1/E19: scale-aware harness variants on dev splits only (Qwen3-14B, 3 repeats)

Question: the best test number in E16 (`baseline_c_scale_no_verify`, 98.9% on test_stress30) was
found on test data. Is it also the best choice when selecting on development data only?

| harness | val (150, 4-50 nodes) | val_medium (100, 100-300) | gh3_dev_large (50, 500-1000) | mean |
|---|---|---|---|---:|
| baseline_c_scale | 98.2 ± 0.6 | 99.3 ± 0.9 | 100.0 ± 0.0 | 99.2 |
| **baseline_c_scale_no_verify** | **99.8 ± 0.3** | **99.3 ± 0.5** | **100.0 ± 0.0** | **99.7** |
| baseline_c_scale_no_never_empty | 93.1 ± 1.3 | 94.0 ± 0.8 | 91.3 ± 0.9 | 92.8 |
| baseline_c_scale_no_answer_file | 93.3 ± 0.5 | 86.7 ± 1.9 | 78.0 ± 1.6 | 86.0 |
| baseline_c_scale_no_size_aware | 82.0 ± 0.5 | 68.0 ± 2.9 | 67.3 ± 3.4 | 72.4 |

Answer: yes. Selected on dev only, `baseline_c_scale_no_verify` is the best variant (99.7 mean, never
worse than the full harness on any dev split). The only per-task difference is cycle detection on
small graphs (100% vs 93%), the same task where the verify helpers hurt on test_stress30 (100% vs 63%).
The component ranking matches the test ranking: size-aware rules > answer file > never-empty > verify.
The dev margin is small (0.5 points), so the paper should say "selected on dev; the verify helpers do
not help and hurt cycle detection", not "verify helpers are harmful in general".
