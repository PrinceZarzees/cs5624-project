# Progress report: Harness Optimization for Graph Reasoning

*CS 5624 project, status as of 2026-11-29. Branch `zarzees/experiments`.*

## 1. The question

An LLM can answer questions about small graphs, like "what is the shortest path
from node 3 to node 7?" **Does that keep working on big graphs (up to 2000
nodes)?** In particular, if we tune the instructions and tools around the model
(the **harness**) on small, cheap graphs, does the tuned harness also work on
large ones?

- **Harness:** everything around the model. That is the system prompt, rules,
  tools (a Python sandbox, with or without the NetworkX graph library), the step
  and time limits, and how the answer is read.
- **Optimizer:** a loop where a second LLM (the critic) looks at failures and
  proposes harness edits. An edit is kept only if validation accuracy improves.
  We compare several optimizer styles: SkillOpt, GEPA, RRSI, EvoSkill and
  Meta-Harness.

## 2. What has been done

| When | Who | What |
|---|---|---|
| Oct 15–26 | Zarzees | **Foundation.** Random-graph generator (Erdős–Rényi, Barabási–Albert, Watts–Strogatz), 4–2000 nodes. Exact solvers for the ground truth. Answer scorer. GraphArena/GraphQA converters. 50+ tests |
| Nov 20–22 | Samin | **First full experiments with Qwen3-4B** (critic Qwen2.5-7B): baselines, scaling, tools on/off, all optimizers, ablation, router, costs, reviewer items. Plus a new direction, the **HDA** ("harness-developing agent"), where the model writes one C++ program per task. Draft report in `report/` |
| Nov 22–23 | Zarzees | **Rerun with a larger model, Qwen3-14B**, plus fixes for the large-graph failures: no-network sandbox, tool ladder, optimizers started where there is room to improve, a scale-aware harness, decomposition, bigger test splits, full GraphArena/GraphQA |
| Nov 24–27 | Zarzees | **gh3 study:** can a harness make Qwen3-14B solve many graph tasks, including **10 tasks never used during development**, *without* a graph library? Plus a cross-model check on **Gemma-4-12B-it** |

All model-written code in the 14B and gh3 runs executes **with no internet
access**. Every number below comes from freshly generated random graphs, so it
can't be looked up or memorized.

## 3. How we measure

- **Accuracy:** the percentage of problems answered exactly right, checked
  against the exact solver. For paths, cycles and cliques the answer must be a
  valid one *and* optimal.
- **Sizes:**

  | Split | Nodes |
  |---|---|
  | small | 4–50 |
  | medium | 100–300 |
  | large | 500–1000 |
  | stress | 2000 |

  The newer `*30` splits have 30 problems per task, so their numbers are more
  reliable.
- **Tasks:** shortest path, connected components, cycle detection, diameter and
  max clique. Reachability was added in the `*30` splits.
- Results are the mean of 3 repeats unless a result says "single run".

## 4. Main results, in plain words

### 4.1 Qwen3-4B (Samin)
- **The hand-written harness is strong on small graphs:** about 96% on held-out
  small graphs. It drops to about **73–75% on stress graphs**.
- **Tools matter enormously.** With NetworkX, large graphs score 84–92%; without
  tools, 0–11%.
- **The optimizers barely changed anything** (0–1 accepted edits). Two reasons:
  validation was already at ~100%, and GEPA had a bug (see §5).
- **HDA (C++ programs):** 8 of 10 easy tasks were perfect at every size. Max flow
  was perfect up to 2,000 nodes and dropped to 30% at 10–20k nodes. NP-hard tasks
  lose quality at scale.

### 4.2 Qwen3-14B: a bigger model alone does not fix big graphs
- **Better on small and medium graphs:** the best baseline goes from 95.8% to
  99.8% on small.
- **Stress graphs stay around 63–67%** for all three baselines, the same as or
  lower than with 4B.

### 4.3 Why large graphs fail, and the fix
Most failures were **caused by the harness, not by hard computation.** Exact
answers take under a second even at 2000 nodes. The real causes:
1. **Re-typing long answers.** The model re-typed long answers (200–500-node
   paths) and ran out of its reply length.
2. **A rule that backfired.** A hand-written rule said "on large graphs use a
   heuristic", so the model returned tiny cliques.
3. **Slow code.** Diameter code compared all pairs of nodes and timed out.

A **scale-aware harness** fixes these with the same step and time budget. It
adds four parts:
- **answers saved to a file**, so nothing gets re-typed;
- **size-aware rules**, with fast methods for big graphs;
- **"never return nothing"**, which falls back to the best answer so far;
- **check helpers**, small functions that test whether an answer is valid.

| Harness (14B, stress30, 5 tasks) | Accuracy |
|---|---|
| best hand-written baseline (v2) | 76.7 |
| **scale-aware harness** | **100.0** |
| scale-aware without size-aware rules | 68.2 |
| scale-aware without the answer file | 97.6 |
| scale-aware without "never return nothing" | 99.8 |
| scale-aware without the check helpers | 98.1 (6 runs) |

- **The size-aware rules do almost all the work:** without them, accuracy drops
  to 68%.
- The other three parts each add only 0–2 points on top.

An earlier version of this table showed the check helpers *hurting* (91.8 with
them, 98.9 without), and the answer file looking more important (82.9 without
it). Both came from two bugs in the helpers, not real effects (see §5).

### 4.4 Optimizers work once they can *see* the large-graph problems
- **Small-graph validation:** 14B already scores ~94–97%, so there is nothing
  to improve. SkillOpt, GEPA, RRSI and Meta-Harness each accepted only 0–2 edits.
- **Medium-graph validation** (100–300 nodes, still smaller than the test
  graphs): all three optimizers we tried, started from baseline_a (full
  NetworkX), improved stress accuracy by a similar amount:

  | Harness (14B, old stress split, 10 problems/task) | Edits accepted | Stress accuracy |
  |---|---|---|
  | start: baseline_a | – | 66.7 |
  | SkillOpt | 1/10 | **81.3** |
  | GEPA | 3/10 | 78.0 |
  | RRSI | 4/10 | 80.0 |

  No optimizer clearly beats the others. Only the RRSI harness was rerun on the
  bigger stress30 split: there it goes from **77.6% to 89.6%**, and max clique
  from **29% to 92%** (test accuracy, 3 repeats; the optimizer only saw
  medium validation graphs). Each optimizer is a single run (one seed).
- **Optimizers can also overfit to small graphs.** SkillOpt, started from the
  no-NetworkX harness, switched the prompt to a full edge list. That helped on
  small graphs and failed on every stress graph (0%), because the prompt no
  longer fit in the model's context.

### 4.5 How much does the graph library do? (14B, small graphs)

| Tools | Accuracy |
|---|---|
| none | 38% |
| Python, no NetworkX | 77% |
| NetworkX with solver functions blocked | 72% |
| full NetworkX | 93% |

The model can write the algorithms itself; the library adds 10–15 points.
Without tools, accuracy collapses as graphs grow: 8% on medium.

### 4.6 Breaking big graphs into smaller pieces (no tools)
The harness first shrinks the graph, for example to the part that contains the
two query nodes, or by repeatedly removing nodes that can't be in the answer.
- **Raw accuracy goes up** (medium 8% → 30%).
- **Most of that gain comes from cases where the shrinking itself gives away the
  answer.** Excluding those cases, the gain is only 1–3 points.
- 62% of stress problems still don't fit in the model's context.

### 4.7 Public benchmarks are too easy for this question
On the full GraphArena (easy and hard) and GraphQA test sets, all baselines
score **96–99%** with tools. Their graphs have at most 50 nodes, so they don't
test scaling.

### 4.8 gh3: a general harness without a graph library (14B)
Seen tasks are the 5 above. Unseen tasks are 10 others never used during
development. Accuracy in %:

| Harness | small | stress30 | unseen small | unseen large | unseen NP-hard |
|---|---|---|---|---|---|
| starting point (Python, no NetworkX) | 78 | 71 | 71 | 82 | 24 |
| hand-engineered rules (t1_s3) | 99 | **99** | 77 | **90** | 21 |
| optimizer output, SkillOpt (a_so_big6) | 98 | 89 | **86** | 86 | 35 |
| thinking mode on (single run) | 95 | 89 | 85 | 89 | **40** |
| *code-skill tier:* hand-written solvers preloaded (t2_solvers) | 100 | 93 | 80 | 79 | 28 |
| *reference:* full NetworkX + scale-aware | 100 | **100** | 75 | 81 | 32 |

What this shows:
- **Good rules without a library match full NetworkX on the seen tasks**
  (99 vs 100 on stress30).
- **Hand-engineered rules transfer only partly to new tasks.** The optimizer's
  harness generalizes better to unseen tasks.
- **Unseen NP-hard tasks stay hard for everyone** (21–40%).
- **The scale-aware harness doesn't port directly to no-library mode:** that
  variant (`baseline_c_scale_nolib`) scores only 56% on stress30.
- **Code-skill tier:** this harness preloads algorithm code, so it is
  reported separately from rules-only harnesses.

Full table: run `python analysis/scripts/gh3_aggregate.py results/qwen3-14b/gh3/final/runs`.

### 4.9 Other models: do these harnesses work on Gemma-4-12B?
We took gh3 harnesses that were built and tuned on Qwen3-14B and ran them
unchanged on a different model, **Gemma-4-12B-it**. These are single runs (the
Qwen numbers are 3-run averages). Accuracy in %:

| Harness (built on Qwen3-14B) | Qwen small | Gemma small | Qwen stress30 | Gemma stress30 | Gemma unseen small | Gemma GraphArena hard |
|---|---|---|---|---|---|---|
| starting point (Python, no NetworkX) | 78 | 49 | 71 | 56 | 62 | 53 |
| hand-engineered rules (t1_s3) | 99 | 65 | **99** | 61 | 69 | 89 |
| optimizer output, SkillOpt (a_so_train6) | 99 | 79 | 89 | **74** | 76 | 87 |
| optimizer output, SkillOpt (a_so_big6) | 98 | 80 | 89 | 73 | 73 | 86 |
| *code-skill tier:* hand-written solvers (t2_solvers) | 100 | 63 | 93 | **80** | 61 | 59 |
| *reference:* full NetworkX + scale-aware | 100 | 69 | 100 | 69 | 62 | 77 |

What this shows:
- **Every harness helps Gemma compared with its own starting point,** but Gemma
  is 13–37 points below Qwen with the same harness.
- **Hand-engineered rules transfer worst.** They give 99% on Qwen but only 61%
  on Gemma on stress30, because they were tuned to Qwen's behaviour.
- **The optimizer's harnesses transfer best among rules-only harnesses**
  (73–74% on Gemma stress30). Preloaded solvers do best on stress30 (80%) but
  poorly on the public benchmarks.
- **Even full NetworkX doesn't rescue Gemma** (69%). The weak point is how the
  model uses the tools, not the tools themselves.

**Writing programs instead of answering (HDA, with Gemma).** In gh3's HDA track,
the model writes one Python program per task, and the frozen program is then
scored with no LLM at test time. Results on the 5 seen tasks, at three graph
sizes up to 1000 nodes:

| Model | Thinking on | Thinking off |
|---|---|---|
| Qwen3-14B | 90–100% | 100% |
| Gemma-4-12B-it | 50–60% | 100% |

- With thinking on, Gemma used about 10–60× more output tokens and wrote
  *worse* programs.
- With thinking off, its programs were perfect.

Details: `results/gemma-4-12b/gh3_crossmodel/` and `results/qwen3-14b/gh3/t5_hda/STATUS.md`.

## 5. Things to be careful about

- **Two bugs in the check helpers lowered every harness that used them**
  (scale-aware, `t1_s3`, the full-NetworkX reference). They are fixed in
  `src/graphharness/sandbox.py`, and the affected runs were redone:
  1. The helpers said `"ok: ..."`, but the model tested `== "VALID"`. Correct
     cycles were then thrown away.
  2. `check_clique` crashed when given the output of `nx.max_weight_clique`
     (a clique and its size together). The model then switched to a method that
     returns *a* clique, not the largest.

  Both were found by reading test-set transcripts, but the fixes are general bug
  fixes, not tuning. The Gemma runs were barely affected (1 problem).

- **The 4B "GEPA accepted 0 edits" result is a bug, not a finding.** GEPA's critic
  never changed the system prompt, so every proposal was thrown away. This is
  fixed in `src/graphharness/gepa.py`. The 4B report should not present it as
  evidence about GEPA.
- **The data has 5 tasks, not the 6 in the proposal.** Reachability exists only
  in the newer `*30` splits.
- **The original stress split has only 10 problems per task**, so per-task numbers
  from it are noisy. Use the `*30` splits for claims about large graphs.
- **Many optimizer runs and all leave-one-rule-out ablations are single runs.**
  The summaries mark this.
- **GraphQA is scored more strictly than in its paper:** a "yes" needs a valid
  path or cycle as proof.
- **The 4B per-problem results were never saved for every run**, because the old
  `.gitignore` dropped them. The 14B and gh3 runs keep them.
- **Much of the report text in `report/` is marked AI-DRAFT** and must be
  rewritten by the team.

## 6. Open decisions for the team

1. **Which story is the paper?** Options:
   - (a) "harnesses tuned on small graphs vs large graphs": 4B → 14B → scale-aware
     harness → medium-graph validation;
   - (b) the HDA program-synthesis direction;
   - (c) the gh3 "general harness without a library" study;
   - or (a) as the main story with (b) and (c) as extensions.
2. **Which "best harness" to report.** With the helper bugs fixed, the full
   scale-aware harness is best (100% on stress30), and the check helpers no
   longer look harmful.
3. **Combining branches.** This branch holds the Qwen3-14B and Gemma-4-12B work.
   The Qwen3-4B results are on `master` and Samin's branch. The results are to
   be combined later.
4. **Report writing.** The AI-DRAFT sections in `report/` need to be rewritten,
   and the new 14B/gh3 results need to be added.

## 7. Where to find things

This branch is organized by model: `results/qwen3-14b/`, `results/gemma-4-12b/`,
and `analysis/` for everything that combines them (including this report).

| What | Where |
|---|---|
| 4B results and paper draft (Samin) | `master` branch: `experiments/final/RESULTS_INDEX.md`, `report/` |
| 14B results, start page | `results/qwen3-14b/harness_study/README.md` |
| 4B vs 14B tables and figures | `analysis/compare_4b_14b/SUMMARY.md` |
| Newer 14B experiments | `analysis/compare_4b_14b/NEW_EXPERIMENTS.md` |
| gh3 plan and per-track notes | `results/qwen3-14b/gh3/PLAN.md`, `results/qwen3-14b/gh3/*/STATUS.md` |
| Gemma-4-12B cross-model results | `results/gemma-4-12b/gh3_crossmodel/runs/` (summarize with `analysis/scripts/gh3_aggregate.py`) |
| How to run jobs on VT ARC | `scripts/qwen14b/README.md` |
| Benchmark contents | `data/bench/README.md` |

Large files (step-by-step transcripts, caches, logs) are kept on VT ARC in
`/home/zarzees5075/cs5624-zarzees/results/` and are not in git.
