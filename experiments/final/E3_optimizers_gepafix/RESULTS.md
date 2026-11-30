# C2: 4B GEPA rerun with the fixed code (Qwen3-4B-Instruct-2507 actor, Qwen2.5-7B critic)

The old 4B GEPA row ("0 edits accepted") came from a bug: every proposal was dropped
(analysis/CONSISTENCY_FIXES.md #4). This rerun uses the fixed `gepa.py`.

Optimization (10 rounds, prompt-only, 2 candidates per round, small-graph validation):
- from baseline B: 1 edit accepted, val 0.96 -> 0.98
- from baseline A: 2 edits accepted, val 0.92 -> 0.96

Test evaluation, 3 repeats (job 975519). Accuracy %, mean of 3 reps (per rep in brackets).
Baselines: test_small_fresh from E1_heldout; medium/large/stress from E2_repeats (same model, settings, 3 reps).

| harness | test_small_fresh | test_medium | test_large | test_stress |
|---|---:|---:|---:|---:|
| baseline A | 88.4 | 86.2 | 84.3 | 66.0 |
| GEPA from A | 84.4 [83.3, 86.7, 83.3] | 85.6 [88.0, 86.7, 82.0] | 80.3 [78, 81, 82] | 66.7 [68, 66, 66] |
| baseline B | 93.8 | 92.0 | 90.7 | 74.5 |
| GEPA from B | 91.8 [89.3, 93.3, 92.7] | 90.7 [88.7, 90.7, 92.7] | 85.7 [86, 88, 83] | 68.7 [68, 72, 66] |

Reading: with the bug fixed GEPA does accept edits, and they raise small-graph validation
accuracy, but held-out accuracy goes down on every split (B: -2.0 small, -1.3 medium, -5.0 large,
-5.8 stress), with the biggest drops on the largest graphs. Same pattern as the RRSI overfitting probe:
a small, near-saturated validation set rewards edits that do not transfer to large graphs.
Differences on small/medium are within rep-to-rep noise; the large/stress drops for B are larger
than the spread of the 3 reps.
