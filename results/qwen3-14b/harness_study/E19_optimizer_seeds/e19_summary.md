# E19 optimizer seeds (Qwen3-14B, start harness A)

Mean ± sd over optimizer seeds (each seed = mean of 3 test repeats). Seeds 5624 (original E3), 5625, 5626. Unchanged runs count as harness A.

| Optimizer | val | seeds done | edits kept | val best | small (fresh) | stress30 (5 tasks) | stress30 max clique |
|---|---|---|---|---|---|---|---|
| skillopt | small | 3 | 1.3 ± 0.6 | 97.8 ± 2.1 | 95.1 ± 4.9 | 77.5 ± 9.7 | 82.6 ± 6.1 |
| skillopt | valmed | 3 | 1.3 ± 0.6 | 95.7 ± 0.6 | 92.4 ± 4.7 | 82.1 ± 8.9 | 78.5 ± 14.1 |
| gepa | small | 3 | 0.3 ± 0.6 | 93.8 ± 0.4 | 93.9 ± 1.0 | 79.5 ± 3.3 | 40.0 ± 19.2 |
| gepa | valmed | 3 | 2.0 ± 1.0 | 95.7 ± 2.1 | 93.0 ± 2.0 | 86.7 ± 1.2 | 91.1 ± 4.0 |
| rrsi | small | 3 | 0.7 ± 0.6 | 94.7 ± 1.3 | 92.0 ± 3.1 | 79.0 ± 3.2 | 36.7 ± 15.4 |
| rrsi | valmed | 3 | 2.3 ± 1.5 | 97.0 ± 2.0 | 95.1 ± 2.1 | 89.9 ± 0.3 | 95.2 ± 2.6 |
