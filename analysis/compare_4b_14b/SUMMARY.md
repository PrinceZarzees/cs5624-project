# 14B vs 4B: comparison summary

Generated 2026-11-28 13:45 by `analysis/scripts/compare_4b_14b/run_all.py`.

- **4B** roots: `experiments/final`, `experiments/qwen3_4b_scaling_full`, `experiments/review_tool_access`, `experiments/qwen3_4b_ablation_val`, `experiments/qwen3_4b_ablation_full`, `experiments/qwen3_4b_ablation_stress` (critic: Qwen2.5-7B-Instruct)
- **14B** roots: `results/qwen3-14b/harness_study` (critic: Qwen3-14B (self))
- Accuracy in %, mean ± population std over repeats; † marks a single run.
- Observation flags: `single run` = at least one side has one repeat; `n.s.` = McNemar (paired by problem id, stacked over repeats) p ≥ 0.05; `no paired test` = per-problem results unavailable.

## Coverage (runs found)

| results | 4B | 14B |
|---|---:|---:|
| scaling (E2_repeats) | 37 | 36 |
| held-out (E1) | 9 | 9 |
| tool access (E2_tool_access) | 36 | 36 |
| no-tools 32k (E11) | 4 | 2 |
| optimizer searches (E3/E4) | 9 | 17 |
| optimizer evals | 8 | 156 |
| ablations (label × split) | 3 | 4 |
| runs with per-problem correctness | 54 | 239 |

## Observations (auto-generated)


**1. Scaling: accuracy by harness × split**

- 14B improves small accuracy by 3.6 points for baseline_a (89.3→92.9) [n.s., p=0.093]
- 14B improves medium accuracy by 2.0 points for baseline_a (86.2→88.2) [n.s., p=0.801]
- 14B improves large accuracy by 3.3 points for baseline_a (84.3→87.7) [n.s., p=0.268]
- 14B improves stress accuracy by 0.7 points for baseline_a (66.0→66.7) [n.s., p=1.000]
- 14B improves small accuracy by 3.1 points for baseline_b (94.4→97.6) [p=0.020]
- 14B improves medium accuracy by 2.2 points for baseline_b (92.0→94.2) [n.s., p=0.174]
- 14B lowers large accuracy by 8.7 points for baseline_b (90.7→82.0) [p=<0.001]
- 14B lowers stress accuracy by 11.2 points for baseline_b (74.5→63.3) [p=0.013]
- 14B improves small accuracy by 4.0 points for baseline_b_v2 (95.8→99.8) [p=<0.001]
- 14B improves medium accuracy by 4.0 points for baseline_b_v2 (90.7→94.7) [p=0.011]
- 14B improves large accuracy by 10.7 points for baseline_b_v2 (85.3→96.0) [p=<0.001]
- 14B lowers stress accuracy by 7.3 points for baseline_b_v2 (73.3→66.0) [n.s., p=0.052]
- small−large gap for baseline_a: +5.0 (4B) vs +5.2 (14B), change +0.2 pts [within 2 SE, not significant]
- small−stress gap for baseline_a: +23.3 (4B) vs +26.2 (14B), change +2.9 pts [within 2 SE, not significant]
- small−large gap for baseline_b: +3.8 (4B) vs +15.6 (14B), change +11.8 pts [beyond 2 SE]
- small−stress gap for baseline_b: +19.9 (4B) vs +34.2 (14B), change +14.3 pts [beyond 2 SE]
- small−large gap for baseline_b_v2: +10.4 (4B) vs +3.8 (14B), change -6.7 pts [beyond 2 SE]
- small−stress gap for baseline_b_v2: +22.4 (4B) vs +33.8 (14B), change +11.3 pts [beyond 2 SE]

**2. Per-task × split accuracy**

- Largest 14B gain: baseline_a on cycle_detection/large +41.7 pts (56.7→98.3, n=20/task) [~6.3 binomial SE]
- Largest 14B gain: baseline_a on cycle_detection/medium +38.9 pts (60.0→98.9, n=30/task) [~7.4 binomial SE]
- Largest 14B gain: baseline_b_v2 on max_clique/large +36.7 pts (46.7→83.3, n=20/task) [~4.6 binomial SE]
- Largest 14B loss: baseline_b on max_clique/stress -66.7 pts
- Task ranking by mean gain: cycle_detection +11.5, diameter +4.7, shortest_path +2.9, connected_components +0.6, max_clique -17.0

**3. Tools vs text-only**

- tools baseline_a on small: 14B +2.2 pts vs 4B (90.4→92.7) [n.s., p=0.295]
- text baseline_a on small: 14B -1.8 pts vs 4B (39.6→37.8) [no paired test]
- tools baseline_a on medium: 14B +1.8 pts vs 4B (86.4→88.2) [n.s., p=0.480]
- text baseline_a on medium: 14B -7.6 pts vs 4B (15.6→8.0) [no paired test]
- tools baseline_a on large: 14B -4.0 pts vs 4B (84.0→80.0) [no paired test]
- text baseline_a on large: 14B +8.0 pts vs 4B (0.0→8.0) [no paired test]
- tools baseline_b_v2 on small: 14B +2.4 pts vs 4B (96.4→98.9) [p=0.027]
- text baseline_b_v2 on small: 14B -14.9 pts vs 4B (35.8→20.9) [no paired test]
- tools baseline_b_v2 on medium: 14B +4.7 pts vs 4B (91.1→95.8) [p=0.003]
- text baseline_b_v2 on medium: 14B -10.4 pts vs 4B (15.3→4.9) [no paired test]
- tools baseline_b_v2 on large: 14B +2.7 pts vs 4B (92.0→94.7) [no paired test]
- text baseline_b_v2 on large: 14B +2.7 pts vs 4B (0.0→2.7) [no paired test]

**4. Harness optimizers**

- EvoSkill — 4B: 0/3 edits accepted over 1 run(s), val 100.0→100.0; 14B: 0/10 edits accepted over 1 run(s), val 94.7→94.7 [single run per model]
- GEPA — 4B: 0/6 edits accepted over 1 run(s), val 100.0→100.0; 14B: 10/50 edits accepted over 5 run(s), val 94.0→94.0, 80.0→92.0, 31.3→44.7, 91.0→94.0, 96.0→99.3 [single run per model]
- Meta-Harness — 4B: 0/6 edits accepted over 1 run(s), val 98.0→98.0; 14B: 1/10 edits accepted over 1 run(s), val 94.0→97.3 [single run per model]
- RRSI-lite — 4B: 2/11 edits accepted over 2 run(s), val 96.0→98.0, 97.0→99.0; 14B: 8/50 edits accepted over 5 run(s), val 94.7→94.7, 81.3→94.0, 30.7→30.7, 92.0→99.0, 97.3→99.3
- RRSI-lite resulting harness on small (fresh): 96.0 (4B) vs 81.8 (14B) [single run]
- RRSI-lite resulting harness on medium: 96.0 (4B) vs 82.4 (14B) [single run]
- RRSI-lite resulting harness on large: 94.0 (4B) vs 80.0 (14B) [single run]
- RRSI-lite resulting harness on stress: 74.0 (4B) vs 62.7 (14B) [single run]
- SkillOpt — 4B: 1/6 edits accepted over 1 run(s), val 98.0→100.0; 14B: 8/50 edits accepted over 5 run(s), val 94.0→98.7, 80.0→93.3, 32.7→38.0, 92.0→96.0, 97.3→99.3 [single run per model]
- SkillOpt resulting harness on small (fresh): 98.7 (4B) vs 96.2 (14B) [single run]
- SkillOpt resulting harness on medium: 94.0 (4B) vs 84.9 (14B) [single run]
- SkillOpt resulting harness on large: 94.0 (4B) vs 78.7 (14B) [single run]
- SkillOpt resulting harness on stress: 76.0 (4B) vs 71.3 (14B) [single run]
- 4B: 3 of 9 optimizer runs started at 100% validation accuracy (no headroom for an accepted edit)

**5. Rule ablation (leave-one-rule-out)**

- 4B (baseline_b_v2, val): removing rule 5 costs the most (+12.0 pts); 1 of 14 removals increase accuracy [single run]
- Ablation (baseline_b_v2, large): Spearman ρ=-0.03 between per-rule drops of 4B and 14B; top-3 rules [3, 5, 6] vs [1, 9, 10] (overlap 0/3) [single run each]
- 4B (baseline_b_v2, large): removing rule 6 costs the most (+2.0 pts); 13 of 14 removals increase accuracy [single run]
- 14B (baseline_b_v2, large): removing rule 1 costs the most (+29.0 pts); 8 of 14 removals increase accuracy [single run]
- Ablation (baseline_b_v2, stress): Spearman ρ=+0.15 between per-rule drops of 4B and 14B; top-3 rules [1, 9, 10] vs [1, 10, 12] (overlap 2/3) [single run each]
- 4B (baseline_b_v2, stress): removing rule 1 costs the most (+10.0 pts); 0 of 14 removals increase accuracy [single run]
- 14B (baseline_b_v2, stress): removing rule 1 costs the most (+4.0 pts); 11 of 14 removals increase accuracy [single run]
- 14B (best_optimized, large): removing rule 4 costs the most (+2.0 pts); 5 of 9 removals increase accuracy [single run]
- 14B (best_optimized, stress): removing rule 1 costs the most (+2.0 pts); 6 of 9 removals increase accuracy [single run]

**6. Accuracy by graph characteristics**

- By graph family: largest 14B gain on 'tree' (+12.9 pts), smallest on 'er' (-4.7 pts)
- By density bin: largest 14B gain on 'very dense (>.30)' (+5.8 pts), smallest on 'very sparse (<.01)' (+1.2 pts)
- By node-count bin: largest 14B gain on '4-50' (+3.6 pts), smallest on '2000' (-6.3 pts)
- Size sensitivity: log n slope changes by -0.255 for 14B (model main effect +1.702) [CI excludes 0]

**7. Cost: tokens and wall time**

- Scaling runs: 14B uses 0.87× the tokens per problem of 4B (5,365 vs 6,172) and 6.28× the agent time (27.1s vs 4.3s)

## 1. Scaling: accuracy by harness × split

Accuracy (%) mean ± population std over repeats; † = single run; `reps` = repeats per split (small/medium/large/stress).

| harness | model | small | medium | large | stress | reps |
|---|---:|---:|---:|---:|---:|---:|
| A | 4B | 89.3 ± 1.6 | 86.2 ± 3.9 | 84.3 ± 2.4 | 66.0 ± 2.8 | 3/3/3/3 |
| A | 14B | 92.9 ± 0.6 | 88.2 ± 0.6 | 87.7 ± 0.9 | 66.7 ± 4.1 | 3/3/3/3 |
| B | 4B | 94.4 ± 0.6 | 92.0 ± 1.1 | 90.7 ± 3.7 | 74.5 ± 8.4 | 3/3/3/4 |
| B | 14B | 97.6 ± 1.1 | 94.2 ± 0.3 | 82.0 ± 2.2 | 63.3 ± 0.9 | 3/3/3/3 |
| B v2 | 4B | 95.8 ± 1.4 | 90.7 ± 0.9 | 85.3 ± 0.5 | 73.3 ± 0.9 | 3/3/3/3 |
| B v2 | 14B | 99.8 ± 0.3 | 94.7 ± 1.4 | 96.0 ± 1.4 | 66.0 ± 5.9 | 3/3/3/3 |

Generalization gap (points; positive = accuracy drops with size), ± combined standard error.

| harness | small−large 4B | small−large 14B | small−stress 4B | small−stress 14B |
|---|---:|---:|---:|---:|
| A | +5.0 ± 1.7 | +5.2 ± 0.7 | +23.3 ± 1.9 | +26.2 ± 2.4 |
| B | +3.8 ± 2.2 | +15.6 ± 1.4 | +19.9 ± 4.2 | +34.2 ± 0.9 |
| B v2 | +10.4 ± 0.8 | +3.8 ± 0.8 | +22.4 ± 1.0 | +33.8 ± 3.4 |

McNemar between harnesses within a model, paired by problem id and repeat (pairs stacked over repeats; per-repeat p in CSV).

| model | pair | split | reps | acc x/y | x-only/y-only | p (stacked) |
|---|---:|---:|---:|---:|---:|---:|
| 4B | A vs B | small | 3 | 89.3/94.4 | 19/42 | 0.004 |
| 4B | A vs B | medium | 2 | 89.0/92.7 | 19/30 | 0.152 |
| 4B | A vs B | large | 3 | 84.3/90.7 | 22/41 | 0.023 |
| 4B | A vs B | stress | 3 | 66.0/72.7 | 12/22 | 0.121 |
| 4B | A vs B v2 | small | 3 | 89.3/95.8 | 18/47 | <0.001 |
| 4B | A vs B v2 | medium | 2 | 89.0/91.0 | 21/27 | 0.471 |
| 4B | A vs B v2 | large | 3 | 84.3/85.3 | 26/29 | 0.788 |
| 4B | A vs B v2 | stress | 3 | 66.0/73.3 | 7/18 | 0.043 |
| 4B | B vs B v2 | small | 3 | 94.4/95.8 | 15/21 | 0.405 |
| 4B | B vs B v2 | medium | 3 | 92.0/90.7 | 33/27 | 0.519 |
| 4B | B vs B v2 | large | 3 | 90.7/85.3 | 31/15 | 0.026 |
| 4B | B vs B v2 | stress | 3 | 72.7/73.3 | 10/11 | 1.000 |
| 14B | A vs B | small | 3 | 92.9/97.6 | 8/29 | <0.001 |
| 14B | A vs B | medium | 3 | 88.2/94.2 | 3/30 | <0.001 |
| 14B | A vs B | large | 3 | 87.7/82.0 | 24/7 | 0.003 |
| 14B | A vs B | stress | 3 | 66.7/63.3 | 8/3 | 0.227 |
| 14B | A vs B v2 | small | 3 | 92.9/99.8 | 1/32 | <0.001 |
| 14B | A vs B v2 | medium | 3 | 88.2/94.7 | 11/40 | <0.001 |
| 14B | A vs B v2 | large | 3 | 87.7/96.0 | 5/30 | <0.001 |
| 14B | A vs B v2 | stress | 3 | 66.7/66.0 | 13/12 | 1.000 |
| 14B | B vs B v2 | small | 3 | 97.6/99.8 | 1/11 | 0.006 |
| 14B | B vs B v2 | medium | 3 | 94.2/94.7 | 21/23 | 0.880 |
| 14B | B vs B v2 | large | 3 | 82.0/96.0 | 2/44 | <0.001 |
| 14B | B vs B v2 | stress | 3 | 63.3/66.0 | 10/14 | 0.541 |

14B vs 4B for the same harness (McNemar paired by problem id; repeat r of one model paired with repeat r of the other, stacked).

| harness | split | 4B | 14B | Δ pts | 4B-only/14B-only | paired reps | p (stacked) |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | small | 89.3 | 92.9 | +3.6 | 32/48 | 3 | 0.093 |
| A | medium | 86.2 | 88.2 | +2.0 | 33/30 | 2 | 0.801 |
| A | large | 84.3 | 87.7 | +3.3 | 28/38 | 3 | 0.268 |
| A | stress | 66.0 | 66.7 | +0.7 | 16/17 | 3 | 1.000 |
| B | small | 94.4 | 97.6 | +3.1 | 9/23 | 3 | 0.020 |
| B | medium | 92.0 | 94.2 | +2.2 | 17/27 | 3 | 0.174 |
| B | large | 90.7 | 82.0 | -8.7 | 40/14 | 3 | <0.001 |
| B | stress | 74.5 | 63.3 | -11.2 | 21/7 | 3 | 0.013 |
| B v2 | small | 95.8 | 99.8 | +4.0 | 1/19 | 3 | <0.001 |
| B v2 | medium | 90.7 | 94.7 | +4.0 | 14/32 | 3 | 0.011 |
| B v2 | large | 85.3 | 96.0 | +10.7 | 5/37 | 3 | <0.001 |
| B v2 | stress | 73.3 | 66.0 | -7.3 | 19/8 | 3 | 0.052 |

> note: 4B baseline_b/test_stress: repeats 3;4;1 have >5% agent errors (no prediction)
> note: 4B baseline_b_v2/test_stress: repeats 3 have >5% agent errors (no prediction)

## 2. Per-task × split accuracy

**baseline_a** — cells: 4B / 14B (Δ pts), mean over repeats.

| task | small | medium | large | stress |
|---|---:|---:|---:|---:|
| connected_components | 100 / 100 (+0) | 100 / 100 (+0) | 100 / 100 (+0) | 100 / 100 (+0) |
| cycle_detection | 68 / 100 (+32) | 60 / 99 (+39) | 57 / 98 (+42) | 73 / 80 (+7) |
| diameter | 96 / 94 (-1) | 87 / 100 (+13) | 87 / 100 (+13) | 23 / 40 (+17) |
| max_clique | 91 / 70 (-21) | 90 / 43 (-47) | 80 / 40 (-40) | 70 / 33 (-37) |
| shortest_path | 92 / 100 (+8) | 94 / 99 (+4) | 98 / 100 (+2) | 63 / 80 (+17) |

**baseline_b** — cells: 4B / 14B (Δ pts), mean over repeats.

| task | small | medium | large | stress |
|---|---:|---:|---:|---:|
| connected_components | 94 / 100 (+6) | 99 / 100 (+1) | 93 / 100 (+7) | 85 / 100 (+15) |
| cycle_detection | 97 / 98 (+1) | 88 / 98 (+10) | 92 / 92 (+0) | 88 / 83 (-4) |
| diameter | 99 / 98 (-1) | 100 / 99 (-1) | 97 / 97 (+0) | 40 / 40 (+0) |
| max_clique | 86 / 92 (+7) | 74 / 74 (+0) | 72 / 22 (-50) | 80 / 13 (-67) |
| shortest_path | 97 / 100 (+3) | 99 / 100 (+1) | 100 / 100 (+0) | 80 / 80 (+0) |

**baseline_b_v2** — cells: 4B / 14B (Δ pts), mean over repeats.

| task | small | medium | large | stress |
|---|---:|---:|---:|---:|
| connected_components | 100 / 100 (+0) | 100 / 99 (-1) | 100 / 100 (+0) | 100 / 80 (-20) |
| cycle_detection | 100 / 100 (+0) | 93 / 100 (+7) | 87 / 98 (+12) | 90 / 83 (-7) |
| diameter | 97 / 100 (+3) | 98 / 99 (+1) | 93 / 98 (+5) | 33 / 40 (+7) |
| max_clique | 82 / 99 (+17) | 62 / 76 (+13) | 47 / 83 (+37) | 63 / 47 (-17) |
| shortest_path | 100 / 100 (+0) | 100 / 100 (+0) | 100 / 100 (+0) | 80 / 80 (+0) |

Mean Δ (14B − 4B, points) averaged over harnesses.

| task | small | medium | large | stress |
|---|---:|---:|---:|---:|
| connected_components | +1.9 | +0.0 | +2.2 | -1.7 |
| cycle_detection | +11.1 | +18.5 | +17.8 | -1.4 |
| diameter | +0.4 | +4.4 | +6.1 | +7.8 |
| max_clique | +0.7 | -11.1 | -17.8 | -40.0 |
| shortest_path | +3.7 | +1.9 | +0.6 | +5.6 |

## 3. Tools vs text-only

Accuracy (%), mean ± std over repeats; Δ = tools − text (points).

| harness | split | 4B tools | 4B text | 4B Δ | 14B tools | 14B text | 14B Δ | n |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | small | 90.4 ± 0.8 | 39.6 ± 2.8 | +50.9 | 92.7 ± 0.5 | 37.8 ± 1.6 | +54.9 | 150 |
| A | medium | 86.4 ± 1.9 | 15.6 ± 0.3 | +70.9 | 88.2 ± 0.8 | 8.0 ± 0.0 | +80.2 | 150 |
| A | large | 84.0 ± 3.3 | 0.0 ± 0.0 | +84.0 | 80.0 ± 0.0 | 8.0 ± 0.0 | +72.0 | 25 |
| B v2 | small | 96.4 ± 0.3 | 35.8 ± 0.6 | +60.7 | 98.9 ± 0.6 | 20.9 ± 0.3 | +78.0 | 150 |
| B v2 | medium | 91.1 ± 1.9 | 15.3 ± 0.5 | +75.8 | 95.8 ± 1.1 | 4.9 ± 0.6 | +90.9 | 150 |
| B v2 | large | 92.0 ± 3.3 | 0.0 ± 0.0 | +92.0 | 94.7 ± 5.0 | 2.7 ± 1.9 | +92.0 | 25 |

Text-only at 32k context on the full split (E11); `no-answer` = share of problems with no model response (e.g. prompt longer than the context).

| condition | split | 4B | 4B no-answer | 14B | 14B no-answer |
|---|---:|---:|---:|---:|---:|
| baseline_a_text | medium | 18.0† (n=150) | 0% | – | – |
| baseline_a_text | large | 11.0† (n=100) | 8% | 7.0† (n=100) | 7% |
| baseline_b_v2_text | medium | 16.7† (n=150) | 0% | – | – |
| baseline_b_v2_text | large | 10.0† (n=100) | 7% | 0.0† (n=100) | 7% |

## 4. Harness optimizers

Accepted edits / rounds, validation accuracy at start → best, and evaluation of the resulting harness. `=x` marks runs that accepted no edit: the resulting harness equals the start harness, so the start harness's own held-out/scaling mean is shown. Parentheses: change vs the start harness's mean on the same split (held-out runs for `small (fresh)`, scaling runs otherwise). † single run.

| optimizer | model | run | critic | acc/rounds | val init→best | small (fresh) | medium | large | stress | tokens (M) | wall (min) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| EvoSkill | 4B | E4_evoskill/baseline_b | Qwen2.5-7B-Instruct | 0/3 | 100.0→100.0 | =93.8 | =92.0 | =90.7 | =74.5 | 3.42 | 22.1 |
| EvoSkill | 4B | E4_evoskill/baseline_b_mixed | Qwen2.5-7B-Instruct | 0/5 | 94.0→94.0 | – | – | – | – | 1.48 | 8.1 |
| EvoSkill | 14B | E4_evoskill/baseline_a | Qwen3-14B (self) | 0/10 | 94.7→94.7 | =93.6 | =88.2 | =87.7 | =66.7 | 26.04 | 46.3 |
| GEPA | 4B | E3_optimizers/gepa_baseline_b | Qwen2.5-7B-Instruct | 0/6 | 100.0→100.0 | =93.8 | =92.0 | =90.7 | =74.5 | 0.64 | 4.4 |
| GEPA | 14B | E3_optimizers/gepa_baseline_a | Qwen3-14B (self) | 0/10 | 94.0→94.0 | =93.6 | =88.2 | =87.7 | =66.7 | 9.42 | 28.3 |
| GEPA | 14B | E3_optimizers/gepa_baseline_a_py_nolib | Qwen3-14B (self) | 3/10 | 80.0→92.0 | 87.3 | 70.2 | 75.0 | 75.3 | 8.73 | 54.3 |
| GEPA | 14B | E3_optimizers/gepa_baseline_a_text | Qwen3-14B (self) | 2/10 | 31.3→44.7 | 51.8 | 15.3 | 10.7 | 0.0 | 5.82 | 42.7 |
| GEPA | 14B | E3_optimizers/gepa_baseline_a_valmed | Qwen3-14B (self) | 3/10 | 91.0→94.0 | 93.3 (-0.2) | 90.9 (+2.7) | 97.7 (+10.0) | 78.0 (+11.3) | 7.32 | 52.5 |
| GEPA | 14B | E3_optimizers/gepa_baseline_b | Qwen3-14B (self) | 2/10 | 96.0→99.3 | 97.1 (+0.7) | 94.7 (+0.4) | 84.3 (+2.3) | 76.0 (+12.7) | 12.90 | 37.0 |
| Meta-Harness | 4B | E3_optimizers/meta_baseline_b | Qwen2.5-7B-Instruct | 0/6 | 98.0→98.0 | =93.8 | =92.0 | =90.7 | =74.5 | 1.27 | 10.8 |
| Meta-Harness | 14B | E3_optimizers/meta_baseline_a | Qwen3-14B (self) | 1/10 | 94.0→97.3 | 94.0 (+0.4) | 89.6 (+1.3) | 84.3 (-3.3) | 68.7 (+2.0) | 6.53 | 28.4 |
| RRSI-lite | 4B | E3_optimizers/rrsi_baseline_b | Qwen2.5-7B-Instruct | 1/5 | 96.0→98.0 | 96.0† (+2.2) | 96.0† (+4.0) | 94.0† (+3.3) | 74.0† (-0.5) | 1.09 | 15.3 |
| RRSI-lite | 4B | E3_optimizers/rrsi_baseline_b_run1 | Qwen2.5-7B-Instruct | 1/6 | 97.0→99.0 | – | – | – | – | 1.76 | 21.8 |
| RRSI-lite | 4B | E3_probe/rrsi_probe | Qwen2.5-7B-Instruct | 1/8 | 90.0→100.0 | – | – | – | – | 1.23 | 12.4 |
| RRSI-lite | 14B | E3_optimizers/rrsi_baseline_a | Qwen3-14B (self) | 0/10 | 94.7→94.7 | =93.6 | =88.2 | =87.7 | =66.7 | 4.20 | 29.3 |
| RRSI-lite | 14B | E3_optimizers/rrsi_baseline_a_py_nolib | Qwen3-14B (self) | 2/10 | 81.3→94.0 | 81.8 | 82.4 | 80.0 | 62.7 | 4.00 | 51.8 |
| RRSI-lite | 14B | E3_optimizers/rrsi_baseline_a_text | Qwen3-14B (self) | 0/10 | 30.7→30.7 | – | – | – | – | 0.51 | 8.6 |
| RRSI-lite | 14B | E3_optimizers/rrsi_baseline_a_valmed | Qwen3-14B (self) | 4/10 | 92.0→99.0 | 93.6 (+0.0) | 95.8 (+7.6) | 99.0 (+11.3) | 80.0 (+13.3) | 3.57 | 34.3 |
| RRSI-lite | 14B | E3_optimizers/rrsi_baseline_b | Qwen3-14B (self) | 2/10 | 97.3→99.3 | 95.8 (-0.7) | 84.4 (-9.8) | 74.3 (-7.7) | 57.3 (-6.0) | 6.45 | 24.3 |
| SkillOpt | 4B | E3_optimizers/skillopt_baseline_b | Qwen2.5-7B-Instruct | 1/6 | 98.0→100.0 | 98.7† (+4.9) | 94.0† (+2.0) | 94.0† (+3.3) | 76.0† (+1.5) | 2.41 | 23.6 |
| SkillOpt | 4B | E3_probe/skillopt_probe | Qwen2.5-7B-Instruct | 0/8 | 100.0→100.0 | – | – | – | – | 0.98 | 10.5 |
| SkillOpt | 14B | E3_optimizers/skillopt_baseline_a | Qwen3-14B (self) | 2/10 | 94.0→98.7 | 96.2 (+2.7) | 84.9 (-3.3) | 78.7 (-9.0) | 71.3 (+4.7) | 7.20 | 26.1 |
| SkillOpt | 14B | E3_optimizers/skillopt_baseline_a_py_nolib | Qwen3-14B (self) | 3/10 | 80.0→93.3 | 85.8 | 74.2 | 65.3 | 0.0 | 7.37 | 36.0 |
| SkillOpt | 14B | E3_optimizers/skillopt_baseline_a_text | Qwen3-14B (self) | 1/10 | 32.7→38.0 | 40.7 | 9.8 | 10.3 | 0.0 | 3.86 | 42.9 |
| SkillOpt | 14B | E3_optimizers/skillopt_baseline_a_valmed | Qwen3-14B (self) | 1/10 | 92.0→96.0 | 93.8 (+0.2) | 92.7 (+4.4) | 98.3 (+10.7) | 81.3 (+14.7) | 5.20 | 30.9 |
| SkillOpt | 14B | E3_optimizers/skillopt_baseline_b | Qwen3-14B (self) | 1/10 | 97.3→99.3 | 97.1 (+0.7) | 96.2 (+2.0) | 91.3 (+9.3) | 72.0 (+8.7) | 7.79 | 25.5 |

> note: observations exclude probe / mixed-split optimizer runs (still listed in the table)

## 5. Rule ablation (leave-one-rule-out)

**baseline_b_v2, val** (harness baseline_b_v2) — 4B: full 95.3% (n=150, notable threshold 4.9 pts). `*` = notable.

| rule | 4B drop |
|---|---:|
| 0: Use the NetworkX `G` object directly; never infer edges or d | +2.7 |
| 1: Prefer exact library routines: nx.shortest_path, nx.connecte | +1.3 |
| 2: For maximum clique, run exact search only when the graph is  | +2.0 |
| 3: Check feasibility before answering: path endpoints and edges | +2.7 |
| 4: Keep sandbox output short: print only the result, its length | +2.0 |
| 5: If code times out or errors, change the algorithm instead of | +12.0* |
| 6: Put only the final node list inside <answer></answer>; use [ | +2.7 |
| 7: For connected components, print `list(nx.connected_component | +4.7 |
| 8: For diameter, find a pair of nodes whose shortest-path dista | -0.7 |
| 9: Always call print(...) on the value you need. The sandbox al | +4.7 |
| 10: For maximum clique on small graphs, print `nx.max_weight_cli | +0.0 |
| 11: Once a successful run prints a feasible result, stop and giv | +3.3 |
| 12: Never filter, sort, or index nodes by numeric value; node id | +2.0 |
| 13: Materialize NetworkX generators with list(...) or dict(...)  | +3.3 |

**baseline_b_v2, large** (harness baseline_b_v2) — 4B: full 85.0% (n=100, notable threshold 10.1 pts); 14B: full 90.0% (n=100, notable threshold 8.5 pts). `*` = notable.

| rule | 4B drop | 4B p | 14B drop | 14B p |
|---|---:|---:|---:|---:|
| 0: Use the NetworkX `G` object directly; never infer edges or d | -4.0 | 0.424 | +0.0 | 1.000 |
| 1: Prefer exact library routines: nx.shortest_path, nx.connecte | -3.0 | 0.690 | +29.0* | <0.001 |
| 2: For maximum clique, run exact search only when the graph is  | -3.0 | 0.607 | -6.0 | 0.146 |
| 3: Check feasibility before answering: path endpoints and edges | -1.0 | 1.000 | -1.0 | 1.000 |
| 4: Keep sandbox output short: print only the result, its length | -4.0 | 0.388 | -7.0 | 0.065 |
| 5: If code times out or errors, change the algorithm instead of | -1.0 | 1.000 | -2.0 | 0.815 |
| 6: Put only the final node list inside <answer></answer>; use [ | +2.0 | 0.804 | +4.0 | 0.503 |
| 7: For connected components, print `list(nx.connected_component | -1.0 | 1.000 | -4.0 | 0.424 |
| 8: For diameter, find a pair of nodes whose shortest-path dista | -5.0 | 0.267 | -6.0 | 0.180 |
| 9: Always call print(...) on the value you need. The sandbox al | -5.0 | 0.383 | +9.0* | 0.064 |
| 10: For maximum clique on small graphs, print `nx.max_weight_cli | -4.0 | 0.503 | +6.0 | 0.210 |
| 11: Once a successful run prints a feasible result, stop and giv | -4.0 | 0.388 | -4.0 | 0.454 |
| 12: Never filter, sort, or index nodes by numeric value; node id | -2.0 | 0.754 | -7.0 | 0.092 |
| 13: Materialize NetworkX generators with list(...) or dict(...)  | -3.0 | 0.508 | +5.0 | 0.302 |

**baseline_b_v2, stress** (harness baseline_b_v2) — 4B: full 76.0% (n=50, notable threshold 17.1 pts); 14B: full 62.0% (n=50, notable threshold 19.4 pts). `*` = notable.

| rule | 4B drop | 4B p | 14B drop | 14B p |
|---|---:|---:|---:|---:|
| 0: Use the NetworkX `G` object directly; never infer edges or d | +0.0 | 1.000 | -6.0 | 0.375 |
| 1: Prefer exact library routines: nx.shortest_path, nx.connecte | +10.0 | 0.227 | +4.0 | 0.774 |
| 2: For maximum clique, run exact search only when the graph is  | +6.0 | 0.453 | -18.0 | 0.012 |
| 3: Check feasibility before answering: path endpoints and edges | +6.0 | 0.453 | -8.0 | 0.344 |
| 4: Keep sandbox output short: print only the result, its length | +0.0 | 1.000 | -10.0 | 0.227 |
| 5: If code times out or errors, change the algorithm instead of | +0.0 | 1.000 | -14.0 | 0.039 |
| 6: Put only the final node list inside <answer></answer>; use [ | +2.0 | 1.000 | -10.0 | 0.125 |
| 7: For connected components, print `list(nx.connected_component | +0.0 | 1.000 | -4.0 | 0.688 |
| 8: For diameter, find a pair of nodes whose shortest-path dista | +4.0 | 0.688 | -6.0 | 0.581 |
| 9: Always call print(...) on the value you need. The sandbox al | +10.0 | 0.125 | -16.0 | 0.021 |
| 10: For maximum clique on small graphs, print `nx.max_weight_cli | +8.0 | 0.219 | +4.0 | 0.727 |
| 11: Once a successful run prints a feasible result, stop and giv | +4.0 | 0.688 | -8.0 | 0.289 |
| 12: Never filter, sort, or index nodes by numeric value; node id | +2.0 | 1.000 | +2.0 | 1.000 |
| 13: Materialize NetworkX generators with list(...) or dict(...)  | +6.0 | 0.375 | -4.0 | 0.727 |

**best_optimized, large** (harness baseline_b-candidate-candidate) — 14B: full 70.0% (n=100, notable threshold 13.0 pts). `*` = notable.

| rule | 14B drop | 14B p |
|---|---:|---:|
| 0: Use the NetworkX `G` object directly; never infer edges or d | -14.0* | <0.001 |
| 1: Prefer exact library routines: nx.shortest_path, nx.connecte | -12.0 | 0.012 |
| 2: For maximum clique, run exact search only when the graph is  | -19.0* | <0.001 |
| 3: Check feasibility before answering: path endpoints and edges | -3.0 | 0.508 |
| 4: Keep sandbox output short: print only the result, its length | +2.0 | 0.688 |
| 5: If code times out or errors, change the algorithm instead of | +1.0 | 1.000 |
| 6: Put only the final node list inside <answer></answer>; use [ | +0.0 | 1.000 |
| 7: Handle exceptions gracefully: if a graph operation raises an | +0.0 | 1.000 |
| 8: For maximum clique, verify the result by checking that all p | -3.0 | 0.549 |

**best_optimized, stress** (harness baseline_b-candidate-candidate) — 14B: full 58.0% (n=50, notable threshold 19.7 pts). `*` = notable.

| rule | 14B drop | 14B p |
|---|---:|---:|
| 0: Use the NetworkX `G` object directly; never infer edges or d | -10.0 | 0.062 |
| 1: Prefer exact library routines: nx.shortest_path, nx.connecte | +2.0 | 1.000 |
| 2: For maximum clique, run exact search only when the graph is  | -18.0 | 0.022 |
| 3: Check feasibility before answering: path endpoints and edges | -12.0 | 0.070 |
| 4: Keep sandbox output short: print only the result, its length | -6.0 | 0.375 |
| 5: If code times out or errors, change the algorithm instead of | +0.0 | 1.000 |
| 6: Put only the final node list inside <answer></answer>; use [ | +2.0 | 1.000 |
| 7: Handle exceptions gracefully: if a graph operation raises an | -8.0 | 0.125 |
| 8: For maximum clique, verify the result by checking that all p | -6.0 | 0.250 |

> note: drop = full − variant (positive: removing the rule hurts). Each ablation is a single run; a rule is called notable when |drop| ≥ 2 binomial SE of a difference (≈2·sqrt(2p(1−p)/n)) or McNemar p < 0.05 when per-problem results exist.

## 6. Accuracy by graph characteristics

**Graph family** — cells: 4B / 14B (Δ pts); n = observations 4B/14B (all harnesses).

| Graph family | all | n | A | B | B v2 |
|---|---:|---:|---:|---:|---:|
| ba | 84.3 / 83.7 (-0.5) | 833/855 | 84.5 / 76.5 (-8.0) | 88.9 / 84.2 (-4.6) | 79.3 / 90.5 (+11.2) |
| er | 87.4 / 82.7 (-4.7) | 746/765 | 88.4 / 80.0 (-8.4) | 86.8 / 78.8 (-8.0) | 87.1 / 89.4 (+2.4) |
| mixed | 98.0 / 99.1 (+1.2) | 790/810 | 100.0 / 100.0 (+0.0) | 94.3 / 100.0 (+5.7) | 100.0 / 97.4 (-2.6) |
| tree | 83.7 / 96.5 (+12.9) | 790/810 | 63.3 / 97.0 (+33.7) | 91.4 / 94.8 (+3.4) | 93.7 / 97.8 (+4.1) |
| ws | 88.1 / 87.7 (-0.5) | 791/810 | 89.3 / 83.0 (-6.3) | 88.5 / 87.8 (-0.7) | 86.7 / 92.2 (+5.6) |

**Density bin** — cells: 4B / 14B (Δ pts); n = observations 4B/14B (all harnesses).

| Density bin | all | n | A | B | B v2 |
|---|---:|---:|---:|---:|---:|
| dense (.10-.30) | 93.0 / 94.5 (+1.5) | 657/657 | 92.7 / 86.8 (-5.9) | 93.2 / 97.3 (+4.1) | 93.2 / 99.5 (+6.4) |
| medium (.03-.10) | 92.7 / 94.4 (+1.7) | 648/666 | 89.2 / 91.9 (+2.7) | 94.6 / 93.7 (-0.9) | 94.1 / 97.7 (+3.6) |
| sparse (.01-.03) | 91.3 / 92.8 (+1.5) | 804/900 | 90.7 / 88.7 (-2.0) | 92.3 / 95.3 (+3.0) | 90.7 / 94.3 (+3.7) |
| very dense (>.30) | 91.5 / 97.4 (+5.8) | 189/189 | 84.1 / 95.2 (+11.1) | 93.7 / 96.8 (+3.2) | 96.8 / 100.0 (+3.2) |
| very sparse (<.01) | 82.7 / 83.9 (+1.2) | 1652/1638 | 78.0 / 83.9 (+5.8) | 85.6 / 79.9 (-5.7) | 84.1 / 88.1 (+4.0) |

**Node-count bin** — cells: 4B / 14B (Δ pts); n = observations 4B/14B (all harnesses).

| Node-count bin | all | n | A | B | B v2 |
|---|---:|---:|---:|---:|---:|
| 4-50 | 93.2 / 96.7 (+3.6) | 1350/1350 | 89.3 / 92.9 (+3.6) | 94.4 / 97.6 (+3.1) | 95.8 / 99.8 (+4.0) |
| 100-300 | 90.8 / 92.4 (+1.6) | 1200/1350 | 89.0 / 88.2 (-0.8) | 92.0 / 94.2 (+2.2) | 90.7 / 94.7 (+4.0) |
| 500-1000 | 86.8 / 88.6 (+1.8) | 900/900 | 84.3 / 87.7 (+3.3) | 90.7 / 82.0 (-8.7) | 85.3 / 96.0 (+10.7) |
| 2000 | 71.6 / 65.3 (-6.3) | 500/450 | 66.0 / 66.7 (+0.7) | 74.5 / 63.3 (-11.2) | 73.3 / 66.0 (-7.3) |

Logistic regression `correct ~ log n + 10·density + task + harness + is_14B + is_14B:log n` (Newton-Raphson as in e8_regression; repeats pooled, so CIs are optimistic).

| term | coef | ci_lo | ci_hi | odds_ratio |
|---|---:|---:|---:|---:|
| intercept | +5.986 | +5.407 | +6.565 | 397.65 |
| log_n | -0.519 | -0.600 | -0.438 | 0.60 |
| density | -0.289 | -0.370 | -0.208 | 0.75 |
| task[connected_components] | +0.884 | +0.390 | +1.379 | 2.42 |
| task[cycle_detection] | -1.193 | -1.513 | -0.872 | 0.30 |
| task[diameter] | -1.224 | -1.543 | -0.905 | 0.29 |
| task[max_clique] | -2.597 | -2.893 | -2.301 | 0.07 |
| harness[baseline_b] | +0.417 | +0.231 | +0.603 | 1.52 |
| harness[baseline_b_v2] | +0.637 | +0.442 | +0.831 | 1.89 |
| is_14B | +1.702 | +1.063 | +2.342 | 5.49 |
| is_14B:log_n | -0.255 | -0.360 | -0.150 | 0.77 |

> note: runs without per-problem correctness (excluded): 4B baseline_a/test_medium/rep1
> note: accuracy pools all (problem, repeat) outcomes; n = problem-repeat observations.

## 7. Cost: tokens and wall time

Per-problem cost on the scaling splits (mean tokens and mean agent seconds per problem).

| harness | split | tok 4B | tok 14B | agent s 4B | agent s 14B | tok ratio | time ratio |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | small | 5,376 | 2,061 | 3.3 | 9.9 | 0.38× | 2.96× |
| A | medium | 6,253 | 2,377 | 4.0 | 16.2 | 0.38× | 4.07× |
| A | large | 4,935 | 2,948 | 4.0 | 23.4 | 0.60× | 5.89× |
| A | stress | 8,356 | 10,132 | 7.6 | 51.5 | 1.21× | 6.81× |
| B | small | 3,792 | 3,478 | 2.4 | 13.1 | 0.92× | 5.44× |
| B | medium | 3,728 | 3,309 | 3.1 | 14.0 | 0.89× | 4.49× |
| B | large | 4,393 | 4,261 | 3.5 | 46.0 | 0.97× | 13.26× |
| B | stress | 8,967 | 11,746 | 8.2 | 65.2 | 1.31× | 7.98× |
| B v2 | small | 5,811 | 3,094 | 3.4 | 10.0 | 0.53× | 2.97× |
| B v2 | medium | 5,454 | 3,689 | 3.3 | 12.9 | 0.68× | 3.90× |
| B v2 | large | 6,160 | 4,048 | 3.6 | 15.4 | 0.66× | 4.25× |
| B v2 | stress | 10,836 | 13,230 | 5.4 | 47.3 | 1.22× | 8.68× |

Totals per experiment (sum over runs found; ablation wall time is not logged; optimizer search tokens include actor + critic).

| experiment | runs 4B | tokens (M) 4B | wall (h) 4B | runs 14B | tokens (M) 14B | wall (h) 14B |
|---|---:|---:|---:|---:|---:|---:|
| ablation | 45 | 26.0 | – | 50 | 25.0 | – |
| held-out (E1) | 9 | 7.2 | 0.20 | 9 | 3.9 | 0.21 |
| notools_32k | 4 | 9.2 | 0.12 | 2 | 11.8 | 0.65 |
| optimizer evals | 8 | 3.8 | 0.16 | 156 | 130.0 | 10.39 |
| optimizer search | 9 | 14.3 | 2.15 | 17 | 126.9 | 9.99 |
| scaling (E2) | 37 | 22.3 | 0.76 | 36 | 16.7 | 1.41 |
| tool access | 36 | 21.4 | 0.50 | 36 | 27.2 | 1.91 |

> note: tokens/problem and agent s/problem come from summary.json (mean over problems, then over repeats); wall s/problem = run duration / n and depends on --workers and GPU sharing, so compare it with care.

## Figures

- `figures/fig_accuracy_vs_size.png`
- `figures/fig_accuracy_vs_size_panels.png`
- `figures/fig_gen_gap_compare.png`
- `figures/fig_per_task_delta_heatmap.png`
- `figures/fig_tools_compare.png`
- `figures/fig_ablation_drops.png`

LaTeX tables: `tables/tab_ablation_baseline_b_v2_large_compare.tex`, `tables/tab_ablation_baseline_b_v2_stress_compare.tex`, `tables/tab_ablation_best_optimized_large_compare.tex`, `tables/tab_ablation_best_optimized_stress_compare.tex`, `tables/tab_characteristics_compare.tex`, `tables/tab_cost_per_experiment_compare.tex`, `tables/tab_cost_per_problem_compare.tex`, `tables/tab_gen_gap_compare.tex`, `tables/tab_optimizers_compare.tex`, `tables/tab_per_task_delta.tex`, `tables/tab_scaling_compare.tex`, `tables/tab_tools_compare.tex`

## Data provenance and caveats

- 4B: model names recorded in summaries: qwen3-4b
- 4B: 94 eval runs found; per-problem correctness available for 54 (0 from scores.jsonl, 54 reconstructed from summary failures)
- 14B: model names recorded in summaries: qwen3-14b
- 14B: 239 eval runs found; per-problem correctness available for 239 (239 from scores.jsonl, 0 reconstructed from summary failures)
- Base reproduction check vs experiments/final: 0 mismatch(es); see `base_reproduction.md`.
