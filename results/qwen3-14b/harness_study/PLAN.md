# Qwen3-14B rerun: experiment plan

Goal: rerun the project with **Qwen3-14B (thinking off) as actor and critic**
and see which conclusions from the Qwen3-4B / Qwen2.5-7B-critic runs
(`experiments/final/`) still hold. HDA, E10 (C/lang 2x2), the full E5 proxy and
E13 lint are out of scope. Output layout: [`LAYOUT.md`](LAYOUT.md). Job files:
`scripts/qwen14b/run_*.sbatch`. Submit: `scripts/qwen14b/submit_all.sh`.

## Common settings

- One vLLM server per job (`scripts/qwen14b/common.sh`), BF16, **max model len
  32768 for every job** (the 4B E2 runs used 8k; tools-on prompts are far below
  8k, so this changes only the no-tools conditions, which is the point),
  `--max-num-seqs 32`, runner `--workers 32` (E11: 8), `--max-tokens 768`,
  `--max-steps 8`, harness temperature 0.
- Data: the six splits (seed 5624) and `test_small_fresh` (seed 56240) were
  regenerated with `scripts/qwen14b/build_data.sh`; all seven files are
  **byte-identical** to the sha256 values in `data/manifest.json` /
  `data/manifest_final.json`. `test_small_fresh` has **0 overlap** with
  train/val/test_* (`scripts/final/check_disjoint.py`: new=150 old=900
  overlap=0). New `data/val_medium.jsonl` (P1 `valmed` variant): 100-300 nodes,
  20/task, seed 56241, overlap=0. Note: the data has **5 tasks** (shortest_path,
  connected_components, cycle_detection, diameter, max_clique); there is no
  reachability task in these splits.
- **v2 data (E18, E6_bench_full)**: `data/test_large30.jsonl` and
  `data/test_stress30.jsonl` (seed 56242, `configs/data_splits_v2.json`, sha256 in
  `data/manifest_v2.json`): same graph families/procedure as test_large /
  test_stress, **6 tasks x 30 = 180 each** (the 5 above + **reachability**,
  15/30 unreachable per split; answer = a real path or `[]`, scored by the
  existing exact scorer). Graph-level disjoint (exact node+edge set and
  WL-hash/isomorphism) from train/val/val_medium/test_*/test_small_fresh:
  `scripts/qwen14b/check_disjoint_all.py` -> new=360 existing=1150 overlap=0.
  Full benchmark files `data/bench/{grapharena_easy (1000), grapharena_hard (998),
  graphqa_test (1500)}.jsonl` (see `data/bench/README.md`). Rebuild/verify:
  `ONLY=v2 bash scripts/qwen14b/build_data.sh`.
- Every job is resumable (finished run dirs are skipped; the runner resumes from
  `predictions.jsonl`; optimizers replay `cache.sqlite`). Retry = resubmit the
  same sbatch line.
- Throughput reference (infra smoke, L40S, 8 workers): 10 small problems in 20 s,
  ~146 completion tokens/problem (the 14B is ~4x terser than the 4B), server
  start ~4.5 min. Estimates below assume ~1 problem/s at 32 workers on
  small/medium and ~0.4/s on large/stress, and ~2.5 requests per problem
  (agent steps); they are deliberately conservative. Every job is planned well
  under the 6 h `--time`.

## Optimizer design changes vs the 4B runs (and why)

1. **GEPA bug fixed** (`src/graphharness/gepa.py`). In the 4B run GEPA had
   *0 of 6* rounds with a tested candidate. Cause: GEPA reused the SkillOpt critic
   prompt, which asks for `{"system_prompt", "rules", ...}`; the critic always
   copied the system prompt verbatim and edited only the rules (verified: all 17
   SkillOpt/RRSI critic responses in `experiments/final/E3_optimizers` parse fine
   and keep the system prompt unchanged). GEPA keeps rules frozen and only takes
   `system_prompt`, so every proposal was dropped as "unchanged" and logged as
   "no valid candidate". The JSON parser was fine. Fix: GEPA appends a
   "rules are frozen, rewrite the system prompt" instruction to the critic prompt,
   saves each raw critic response (`candidates/round_XX_YY_critic.txt`) and logs
   why each proposal was rejected (`rejected` in `history.jsonl`). Regression test:
   `tests/test_optimizer.py::test_gepa_asks_for_prompt_only_and_logs_rejections`.
   The 4B GEPA result therefore says nothing about GEPA itself.
2. **Headroom.** With the 4B, baseline_b already scored 0.98-1.0 on the
   50-problem val sample, so GEPA/EvoSkill/Meta could not accept anything. The
   14B will be at least as strong, so:
   - the **main comparison starts from baseline_a** (4B: ~88-91% on small, the
     most headroom) with **all five optimizers** (SkillOpt, GEPA, RRSI-lite,
     Meta-Harness-lite, EvoSkill);
   - validation uses the **whole 150-problem val split** (0.67-pt resolution
     instead of 2 pts; RRSI: its two disjoint views of 75 = the same 150);
   - **10 rounds**, 6 train problems/task (30 per round), EvoSkill 10 rounds
     (4B: 3-4);
   - the from-baseline_b runs (SkillOpt, GEPA, RRSI) are kept to test whether a
     saturated start still gets edits accepted, and as the analogue of the 4B
     table;
   - P1 `_valmed`: validation on medium graphs (100-300 nodes), a harder,
     unsaturated acceptance signal. This breaks the "optimize on small graphs
     only" premise on purpose, so it is a separate variant, never mixed into the
     main table or the E12 selection;
   - P1 `_4bcfg`: SkillOpt/GEPA/RRSI from baseline_b with the exact 4B settings
     (6 rounds, 4 train/task, 10 val/task) for a like-for-like 4B-vs-14B row.
   The val headroom of each start harness is row 0 of each optimizer's
   `history.jsonl` (no separate job needed).
3. `--workers` was added to `gepa`, `meta_harness` and `evoskill` (they were
   sequential; default 1 keeps old behaviour). It only parallelizes actor calls.

## Experiments

Priorities: P0 = must-have, P1 = nice-to-have. "Problems" counts actor
problems (each is 1-8 requests); optimizer counts include all val/train
evaluations.

| Exp | Purpose / question | Feedback item | Problems | Est. requests | Job file (exports) | Depends on | Est. wall | Pri |
|---|---|---|---|---|---|---|---|---|
| E1 held-out | Accuracy of A/B/v2 on uncontaminated small graphs, 3 reps, McNemar vs `test_small` | held-out v2 | 3 harn x 3 reps x 150 = **1,350** | ~3.4k | `run_e1_heldout.sbatch` | - | ~0.5-1 h | P0 |
| E2 scaling | Accuracy vs size (small/medium/large/stress), gen gap small-large/stress with error bars, McNemar between harnesses | repeats / scaling | 3 harn x 450 = **1,350 per rep**, 3 jobs (REPS=1,2,3) = 4,050 | ~10k | `run_e2_scaling.sbatch` (`REPS=R`) | - | ~0.7-1.5 h each | P0 |
| E2 tool access | Tools vs text (no tools) for A and v2 on small, medium, large subset (5/task), 32k context, 3 reps | F2 | 4 cond x 325 = **1,300 per rep**, 3 jobs = 3,900 | ~8k (text = 1 step) | `run_e2_tool_access.sbatch` (`REPS=R`) | - | ~1-2 h each | P0 |
| E11 no-tools full large | Text conditions on all 100 large graphs at 32k (prompt length 20-40k; ~7% exceed 32k = recorded errors) | F2 | 2 x 100 = **200** | ~200 (long prefill) | `run_e11_notools.sbatch` | - | ~0.5-1 h | P0 |
| E3 optimizers (main) | Which optimizer finds accepted edits / val gains with a 14B actor+critic; from A: SkillOpt, GEPA, RRSI, Meta, EvoSkill; from B: SkillOpt, GEPA, RRSI | F4, F7 (RRSI), F5 (cost) | SkillOpt/RRSI/Meta/Evo ~10x(30+150)+150 = **~1,950**; GEPA ~10x(30+2x150)+150 = **~3,450**; 8 jobs ~19k | ~45k + ~10-20 critic calls each | `run_e3_optimize.sbatch` (`METHOD=m,START=s`) | - | ~1-3 h each | P0 |
| E3 eval | Each best harness (if changed) on small_fresh/medium/large/stress, 3 reps: does a val gain transfer to large graphs? | F4, F7 | 3 x 450 = **1,350** per changed run (0 if unchanged -> `UNCHANGED.json`); up to 8 jobs, ~11k | up to ~27k | `run_e3_eval.sbatch` (same exports) | afterok its optimizer | ~1 h each | P0 |
| E12 ablation v2 | Which of v2's 14 rules matter on large/stress | rule ablation (gen analysis, F3 cross-ref) | 15 variants x 100 = **1,500** (large), x 50 = **750** (stress) | ~5.6k | `run_e12_ablation.sbatch` (`LABEL=baseline_b_v2,SPLITS=s`), 2 jobs | - | ~1-2 h each | P0 |
| E12 ablation best | Same for the best optimized harness, picked on **val only** (`select_best_harness.py`) | as above, F7 | (rules+1) x 100 / x 50 (<= 1,700 / 850) | <= 6.4k | `run_e12_ablation.sbatch` (`LABEL=best_optimized,SPLITS=s`), 2 jobs | afterany all 8 main optimizer jobs | ~1-2 h each | P0 |
| E3 `_4bcfg` | Like-for-like with the 4B optimizer table (6 rounds, 4/10) from B: SkillOpt, GEPA, RRSI (+eval) | F4 | ~400-700 each + eval 1,350 if changed | ~2k + 3.4k | `run_e3_optimize/eval.sbatch` (`VARIANT=4bcfg`) | eval afterok opt | <1 h each | P1 |
| E3 `_valmed` | Does an unsaturated medium-graph acceptance signal produce edits that transfer? SkillOpt, GEPA from B (+eval) | F7, F4 | ~10x(30+100)+100 = ~1,400 / ~2,400 + eval | ~10k | same (`VARIANT=valmed`) | eval afterok opt | ~1-2 h | P1 |
| E3 probe | Overfitting probe: 10-problem acceptance batch from train, 8 rounds; start + every checkpoint on val and large | F7 | ~8x(20+10) + (1+k) x 250 | ~2-4k | `run_e3_probe.sbatch` | - | ~1-2 h | P1 | **Not run; script removed (E6 superseded by E6_bench_full).**
| E7 router | Global v2 vs rule router on 120 disconnected graphs (400-2000 nodes); decomposition+repair on 12 | F6 | 120 + 120 + 12 (router.py is sequential) | ~700 | `run_e7_router.sbatch` (builds data if missing, >5 min CPU) | - | ~2-4 h | P1 | **Not run; script removed (E6 superseded by E6_bench_full).**
| E6 real benchmarks | A/B/v2 on GraphArena easy/hard (100/task) and GraphQA test (50/task) | larger real bench | 3 x 2,600 = 7,800 (3 jobs by `BENCHES`) | ~20k | `run_e6_real_bench.sbatch` | needs data (below) | ~1.5-3 h each | P1 | **Not run; script removed (E6 superseded by E6_bench_full).**
| E6_bench_full | A/B/v2 (tools) on the FULL GraphArena easy/hard and GraphQA test files, 1 rep (replaces the sampled E6) | real bench, no sampling | grapharena_easy 3 x 1000 = **3,000**; grapharena_hard 3 x 998 = **2,994**; graphqa_test 3 x 1500 = **4,500**; 3 jobs | ~26k | `run_e6_bench_full.sbatch` (`BENCH=b`; optional `HARNESSES=h`) | data/bench (built) | ~1-1.5 h each (small graphs, <= 50 nodes) | P1 |
| E18 big splits | A/B/v2 + best val_medium-optimized harness (rrsi_baseline_a_valmed) on test_large30 / test_stress30 (6 x 30 each), 3 reps: tighter large/stress CIs + reachability | scaling with more problems | 4 x 360 = **1,440 per rep**, 3 jobs = 4,320 | ~11k | `run_e18_big_splits.sbatch` (`REPS=R`; optional `LABELS=...`) | data (built) | ~1-2 h each | P1 |
| E16 scale harness | baseline_c_scale (v2 + answer_file + size_aware + never_empty + verify_helpers + context guard) and its 4 one-flag ablations on small_fresh/medium/large30/stress30, 3 reps: do the large/stress failures (no prediction, give-up cliques, truncated outputs, retyped lists) go away, and which component matters | scale failures | 5 x 660 = **3,300 per rep**, 3 jobs = 9,900 | ~25k | `run_e16_scale.sbatch` (`REPS=R`; optional `HARNESSES=..`, `SPLITS=..`) | data v2 (built) | ~2-2.5 h each | P1 |
| E17 decomposition | No tools: text_guard (adjacency list, guard falls back to the reduced view) vs text_reduced (always the answer-preserving reduced view) on small/medium/large30/stress30, 3 reps | context overflow / decomposition | 2 x 660 = **1,320 per rep**, 3 jobs = 3,960 | ~4k (1-2 steps, long prefill) | `run_e17_decomp.sbatch` (`REPS=R`; optional `HARNESSES`, `SPLITS`, `WORKERS_LONG`) | data v2 (built) | ~1.5-2.5 h each | P1 |

P0 total: 28 jobs (1 E1 + 3 E2 + 3 tool access + 1 E11 + 8 optimizers + 8 evals
+ 4 ablations), roughly 40-45k actor problems. P1: 16 more jobs (E6 only if
its data is present).

### Dependency graph

```
independent: E1, E2 rep1..3, E2_tool_access rep1..3, E11, E12 v2 (large, stress),
             [P1] E3 probe, E7 router, E6 (x3), E6_bench_full (x3), E18 rep1..3,
             E16 rep1..3, E17 rep1..3
opt(skillopt,A) --afterok--> eval(skillopt,A)
opt(gepa,A)     --afterok--> eval(gepa,A)
opt(rrsi,A)     --afterok--> eval(rrsi,A)
opt(meta,A)     --afterok--> eval(meta,A)
opt(evoskill,A) --afterok--> eval(evoskill,A)
opt(skillopt,B) --afterok--> eval(skillopt,B)
opt(gepa,B)     --afterok--> eval(gepa,B)
opt(rrsi,B)     --afterok--> eval(rrsi,B)
all 8 main opt jobs --afterany--> E12 best_optimized (large), E12 best_optimized (stress)
[P1] opt(*,B,_4bcfg|_valmed) --afterok--> eval(same)
```

E12 `best_optimized` needs only optimizer outputs (selection is on val), not the
evals, so it can run in parallel with them. If no main run accepted an edit,
the job writes `SELECTED.json` and exits without using the GPU for long.

## CPU-only analyses (for the analysis agent; no GPU job)

- **E8 characteristics** (F3): `graphharness.characteristics` / the
  `scripts/final/e8_regression.py` approach over `E2_repeats/*/rep*/<split>` and
  `E1_heldout` run dirs (scores.jsonl rows + data/*.jsonl meta: family,
  density, size).
- **E9 costs** (F5): tokens, tool calls and wall time from `summary.json`
  (runs) and `history.jsonl` + `*_summary.json` (`total_tokens`, `duration_s`)
  of the optimizers. Caveat: a resumed run dir (`attempts.log` with more than
  one `start`) or a resumed optimizer (cache replay) undercounts time and, for
  run dirs, tokens. Use single-attempt dirs for cost numbers.
- McNemar / bootstrap CIs for E1/E2/E3-eval: paired by problem id across reps
  and harnesses (`graphharness.stats`).

## E16 / E17: scale components and decomposition (design notes)

Motivation (observed with tools on, 500-2000 nodes): "no prediction" dominates
diameter/shortest_path/cycle on stress. The trajectories show why: the code
already printed the right 200-500-node path, but the model re-typed it in
`<answer>` and hit `--max-tokens 768`, so every later reply was cut off at the
same place (`E12_ablation/best_optimized/test_stress/full`, 9/50). Further:
v2's "use a heuristic on large graphs" makes max_clique give up (exact
`max_weight_clique` takes <0.3 s on every stress graph, k-core or not);
printing every component overflows the 16 KB cap; long lists get re-typed with
format errors. No-tools text and an optimizer that chose `edge_list` give 0% on
stress because prompts exceed 32k (API error -> empty prediction).

Code (all new behaviour is opt-in per harness; plain harnesses, their hashes and
their outputs are unchanged, `tests/test_scale_harness.py`):

- `src/graphharness/context_guard.py` + `agent.prepare_messages`: **context guard**
  (`context_guard: true`). Budget = 32768 - max_tokens (768) - 512 = 31488 tokens.
  Counting: a conservative heuristic first (digits and the space before each
  number count one token each, as in Qwen's tokenizer); only if that exceeds the
  budget is the real tokenizer (`MODEL_PATH`, loaded lazily) used. The heuristic
  was an upper bound for all 3,440 real prompts checked (small..stress30 x
  adjacency/edge/reduced/scale views; ratio 1.00-1.06x of the exact count). Text
  view too big -> `summary` (tools) or `reduced` (no tools) -> else a clean
  `context_overflow` result (no model call, note `context_overflow`). During a
  tool loop, old tool outputs are elided if the conversation would overflow.
  Recorded per problem in `scores.jsonl` `harness_meta`. `runner --context-guard`
  turns the guard on for any harness (e.g. an optimizer's edge_list harness; new
  hash, new `--out`). Verified on test_stress/test_stress30/test_large30: no
  guarded prompt exceeds the budget.
- `src/graphharness/reduction.py`: **`graph_view: "reduced"`** (answer-preserving
  reductions, see the module docstring; `harness_meta.reduction.reveals` flags
  what a reduction gives away). Checked on all 660 problems of
  small/medium/large30/stress30: optimum unchanged and the reduced-graph solution
  is a correct original answer for every problem. Reveal decisions:
  *reachability* keeps the union of the s- and t-components (+ twin removal, no
  pendant pruning, rendered as one piece) so the shown graph is consistent with
  both answers (`reveals: none`); *cycle_detection* uses the 2-core, which
  reveals the yes/no decision always (non-empty 2-core => a cycle exists; a cycle
  must still be written) and the whole answer when empty (`decision`/`answer`;
  stress30: 14/30 `answer`, 16/30 `decision`) - allowed as standard
  preprocessing, **flag in the paper**; *max_clique* k-core pruning with a
  greedy bound sometimes leaves only the clique (`answer`: 9/30 stress30, 14/30
  large30); *connected_components* is never reduced.
- `src/graphharness/sandbox.py`: `save_answer` and `check_*` helpers (pure
  Python, no ground truth in the sandbox), injected only when the flags are on.
- `src/graphharness/agent.py`: Harness flags `answer_file`, `size_aware`,
  `never_empty`, `verify_helpers`, `context_guard`, `context_budget_tokens`,
  `reduced_style`; `baseline_c_scale` built-in. A saved answer is turned into
  exactly the text a typed answer would be (`<answer>[a, b, c]</answer>`) and
  scored by the unchanged scorer. Answer readability checks use only the
  scorer's parser and the graph's node ids, never the ground truth.

Reduced-view prompt sizes on test_stress30 (exact Qwen tokens incl. system
prompt; problems that fit the 31,488 budget / 30, median and max of those): cycle
30/30, 1,337 / 3,701; max_clique 11/30, 723 / 13,103; shortest_path 11/30,
4,416 / 27,213; reachability 15/30, 21,919 / 30,985; diameter 2/30, 27,404 /
27,664 (twin removal barely shrinks these graphs); connected_components 0/30 (no
reduction). The full adjacency list never fits on stress30 (median 37k-62k
tokens per task). On test_large30 the adjacency list fits for 174/180, the
reduced view for 175/180.

Fairness: same model, 8 tool steps, 30 s per run, 16 KB output, 768 max tokens
as the baselines. never_empty adds at most one extra no-tool final-answer turn
(like the existing final turn) and one format re-prompt; `answer_source` and
`format_retry` in `harness_meta` let you report how often each fired. The
multi-call decomposition (solve each component in a separate call) was not
implemented; the single-call reduced view renders components separately instead.

## Things that need a decision / known gaps

- **Cluster**: the `#SBATCH --partition/--qos` lines are L40S placeholders
  (`fal_l40s_normal_short`, max wall 1 day; jobs ask for 6 h). Use
  `SBATCH_ARGS="-M <cluster> -p <partition> --qos=<qos>"` with `submit_all.sh`.
  Dependencies work only within one cluster, so submit everything to one cluster.
- **E6_bench_full scope**: uses ALL rows of the Phase-1 GraphArena (Distance,
  Connected; easy+hard) and GraphQA test (shortest_path, cycle_check,
  reachability) files; 2 GraphArena-hard Connected rows excluded (duplicate node
  names). The other GraphArena (8) and GraphQA (9) task types were never
  ingested and are not available offline; adding GraphQA's would need a HF
  download (`graphharness.graphqa_adapter`), GraphArena's the 1.4 GB dataset.zip.
  GraphQA rows are scored with a witness (path / cycle / `[]`), stricter than
  GraphQA's yes/no.
- **E6 data missing** (sampled E6 only; superseded by E6_bench_full): `data/grapharena_eval100/` and `data/graphqa_eval50/`
  are not in either checkout, and only `Connected_*`/`Distance_*` GraphArena
  pickles are present locally (`/home/zarzees5075/cs5624/data/raw_grapharena`), so
  the 10-task GraphArena set cannot be rebuilt offline; GraphQA needs a download
  from Hugging Face (`graphharness.graphqa_adapter`). E6 is skipped by
  `submit_all.sh` until the data exists.
- **Optimizer settings differ from 4B** (main profile, see above). The strict
  like-for-like rows are the P1 `_4bcfg` runs. If GPU time is tight, the
  from-baseline_b main runs can be dropped in favour of `_4bcfg`.
- Single run per ablation variant (as for 4B); deltas of 1-2 problems are noise.
  The E2 repeats give the run-to-run spread of the full v2 harness on large/stress.
- **E16/E17 reveal flags**: the cycle 2-core and the max-clique k-core can hand
  the model (part of) the answer (`harness_meta.reduction.reveals`). Decide
  whether to report E17 with all problems or excluding `reveals == "answer"`
  (both are computable from `scores.jsonl`).
