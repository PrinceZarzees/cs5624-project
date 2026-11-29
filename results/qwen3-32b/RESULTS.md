# C4: Qwen3-32B on the scaling study (3 repeats, thinking off, 2x L40S, same settings as 14B)

Accuracy %, mean ± sd over 3 repeats; large30/stress30 use the 5 original tasks (reachability excluded)
so they compare with the 14B E16/E18 numbers.

| harness | small fresh | medium | large30 14B → 32B | stress30 14B → 32B |
|---|---:|---:|---|---|
| A | 82.2 ± 0.8 | 85.1 ± 1.9 | 84.0 → 87.3 | 77.6 → 75.6 |
| B | 84.7 ± 1.9 | 84.2 ± 1.1 | 78.9 → 76.2 | 74.7 → 71.3 |
| B v2 | 96.2 ± 1.1 | 92.9 ± 1.3 | 92.9 → 90.9 | 76.7 → **83.6** |
| RRSI (14B-optimized, valmed) | 92.4 ± 1.4 | 86.2 ± 1.7 | 95.8 → 85.3 | 89.6 → 72.7 |
| Scale-aware (built on 14B failures) | 97.6 ± 0.3 | 87.1 ± 0.3 | 98.7 → 81.3 | 91.8 → 80.9 |
| Scale-aware, no verify (C1 choice) | job 975522 | | 99.6 → … | 98.9 → … |

Reading:
- **A bigger model does not fix large graphs.** With the hand-written harnesses, 32B is within ±7 points of
  14B at 2,000 nodes (A 75.6, B 71.3, v2 83.6 vs 77.6 / 74.7 / 76.7).
- **Harnesses tuned for one model do not transfer cleanly to a bigger model of the same family.** The two
  harnesses built or optimized on 14B lose 10-17 points on 32B at scale (scale-aware 91.8 → 80.9; RRSI
  89.6 → 72.7), while plain v2 gains 7. Failure notes: 32B returns cycles that do not close (cycle detection
  63-67%) and paths that miss the requested endpoints when it uses the answer file / check helpers, the same
  helpers C1 found harmful on 14B.
- 32B with baseline A is weaker than 14B on small graphs (82.2 vs 93.6): it under-uses the sandbox on
  diameter (returns a shorter path than the diameter) and max clique (returns a clique one node short).
