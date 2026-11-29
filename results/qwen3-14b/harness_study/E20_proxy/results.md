# C6/E20: cheap proxies for large-graph accuracy (Qwen3-14B)

Candidates with an oracle label: 170 (fullnx 131, py_nolib 39). Oracle = accuracy on proxy_large (50 problems).

| subset | proxy | n | Spearman rho [95% CI] | pairwise acc | top-1 regret |
|---|---|---:|---|---:|---:|
| all | opt_val | 170 | 0.326 [0.192, 0.455] | 0.632 | 0.28 |
| all | cheap_small | 170 | 0.184 [0.027, 0.329] | 0.56 | 0.26 |
| all | cheap_medium | 170 | 0.566 [0.454, 0.656] | 0.727 | 0.18 |
| all | rubric_zs | 170 | 0.242 [0.089, 0.389] | 0.594 | 0.14 |
| all | rubric_evo | 170 | 0.29 [0.129, 0.426] | 0.61 | 0.16 |
| all | features | 170 | 0.447 [0.306, 0.564] | 0.689 | 0.24 |
| all | medium+rubric | 170 | 0.448 [0.315, 0.557] | 0.685 | 0.08 |
| fullnx | opt_val | 131 | 0.095 [-0.078, 0.264] | 0.543 | 0.28 |
| fullnx | cheap_small | 131 | 0.091 [-0.076, 0.25] | 0.522 | 0.14 |
| fullnx | cheap_medium | 131 | 0.311 [0.159, 0.453] | 0.622 | 0.18 |
| fullnx | rubric_zs | 131 | -0.272 [-0.424, -0.111] | 0.408 | 0.14 |
| fullnx | rubric_evo | 131 | -0.305 [-0.449, -0.138] | 0.373 | 0.16 |
| fullnx | features | 131 | 0.013 [-0.164, 0.176] | 0.513 | 0.24 |
| fullnx | medium+rubric | 131 | -0.009 [-0.157, 0.147] | 0.499 | 0.08 |
| py_nolib | opt_val | 39 | 0.299 [-0.063, 0.594] | 0.638 | 0.02 |
| py_nolib | cheap_small | 39 | 0.139 [-0.214, 0.451] | 0.539 | 0.08 |
| py_nolib | cheap_medium | 39 | 0.126 [-0.231, 0.465] | 0.565 | 0.08 |
| py_nolib | rubric_zs | 39 | -0.012 [-0.28, 0.275] | 0.507 | 0.12 |
| py_nolib | rubric_evo | 39 | 0.151 [-0.161, 0.437] | 0.569 | 0.04 |
| py_nolib | features | 39 | 0.22 [-0.141, 0.556] | 0.615 | 0.2 |
| py_nolib | medium+rubric | 39 | 0.255 [-0.039, 0.509] | 0.62 | 0.1 |

Cost per candidate (mean tokens): full large-graph rollout 496,400; 20-problem cheap rollouts 70,349; rubric judging (all calls, all folds) 742,727 tokens in total (980 judge + 20 proposer calls).

## Reading (C6)

- **Best cheap proxy: a 10-problem rollout on medium graphs (100-300 nodes).** Spearman 0.57 [0.45, 0.66]
  over all 170 candidates and 0.31 [0.16, 0.45] within the full-NetworkX candidates, at about 1/7 of the
  token cost of the 50-problem large-graph rollout (70k vs 496k tokens per candidate).
- **The signal the optimizers actually use (small-graph validation accuracy) is a weak predictor of
  large-graph accuracy:** 0.33 overall, 0.10 [-0.08, 0.26] within full-NetworkX candidates. This is the
  project question answered directly: small-graph scores rank harnesses poorly for large graphs.
- **LLM-judged rubrics do not help with a 14B judge.** Zero-shot 0.24 overall and -0.27 within
  full-NetworkX; the SkillLift-style evolved rubric (4 group folds x 5 rounds, 16 labelled candidates
  per round, about 63 oracle labels per fold) did not beat the zero-shot rubric on held-out folds
  (per-fold test rho evolved vs zero-shot: 0.48/0.47, 0.74/0.71, 0.19/-0.05, -0.58/-0.56). The judge
  rewards long, careful-sounding harnesses, which on large graphs are often worse (more output, more
  steps). A stronger judge/proposer is the obvious next step and was not available.
- **Combining the medium rollout with the evolved rubric** gives the lowest top-1 regret (0.08: its
  top pick is 8 points below the best candidate), but no better rank correlation than the medium
  rollout alone.
- Static features (ridge, grouped CV) reach 0.45 overall but 0.01 within full-NetworkX: they mostly
  learn the tool mode, not harness quality.
