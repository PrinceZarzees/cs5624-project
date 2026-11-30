# Progress report: Harness Optimization for Graph Reasoning

*CS 5624 project, status as of 2026-11-30 (presentation Dec 1, final deadline Dec 11). Branch `zarzees/experiments`,
now including Bikash's merge of all branches and his checkpoint runs C1–C8 (`bk/merge-zarzees-1129`; his own
combined report is `analysis/progress_report_all.md`).*

## At a glance

- **The question:** if we tune the instructions and tools around an LLM (its
  *harness*) on small graphs, does the tuning still work on big graphs (up to
  2000 nodes)?
- **Finding 1, bigger model ≠ fix:** Qwen3-4B, 14B and 32B all score ~95–100%
  on small graphs with a good hand-written harness and drop to ~66–84% on
  2000-node graphs. 14B → 32B changes 2000-node accuracy by only −3 to +7 points.
- **Finding 2, the failures are the harness's fault:** a *scale-aware*
  harness (same budget) takes 14B from 77% to **100%** on 2000-node graphs. Its
  size-aware rules do almost all of the work.
- **Finding 3, optimizers need to see hard cases:** validated on small graphs,
  optimizers change almost nothing, or make large graphs worse (4B GEPA, rerun
  with the bug fixed: validation up, test down on every split). Validated on
  medium graphs, SkillOpt, GEPA and RRSI all raise accuracy on 2000-node graphs
  (78% → 88–90%).
- **Finding 4, no graph library needed for new tasks:** on 10 tasks we never
  prepared for, a harness without a graph library does as well as full NetworkX:
  the model writes the algorithms itself. Hand-written task recipes give 99% on
  the tasks they were written for, but only small gains on new tasks.
- **Finding 5, harnesses are model-specific:** the same harnesses lose 13–38
  points on Gemma-4-12B. Hand-written rules transfer worst. Optimizing directly
  on Gemma recovers most of the gap on small and medium graphs (+11 to +18
  points), but not on 2000-node graphs.
- **Finding 6, small-graph scores are a poor guide for large graphs:** over 170
  candidate harnesses, the optimizer's own validation score correlates only 0.33
  with large-graph accuracy. Ten medium-graph problems do better (0.57) at 1/7 of
  the cost of a large-graph test. LLM-judged rubrics did not help.
- **Finding 7, specialists and routing:** specialists tuned on small graphs of one
  kind break at scale (0% on 2000-node graphs). A max-clique specialist tuned on
  *medium* graphs gets 93% on 2000-node max clique (start: 37%).
- **Finding 8, writing programs (HDA):** when the model writes one program per
  task and it is run on graphs up to 10–20k nodes, 4B, 14B and gpt-oss-120b reach
  95–99% if given the task statement. If the task must be inferred from 5
  examples, only gpt-oss-120b stays at 99% (4B 57%, 14B 41%).

## 1. What is our project?

An LLM can answer questions about small graphs, like "what is the shortest path
from node 3 to node 7?" We ask: **does that keep working on big graphs?** And if
we tune the harness on small, cheap graphs, does the tuned harness also work on
large ones?

- **Harness:** everything around the model, with the model weights frozen. That
  is the system prompt, rules, tools (a Python sandbox, with or without the
  NetworkX graph library), the step and time limits, and how the answer is read.
- **Optimizer:** a loop where a second LLM (the *critic*) reads failures and
  proposes harness edits. An edit is kept only if accuracy on a validation set
  improves. No model is trained.
- **Why it matters:** tuning a harness is cheap compared with fine-tuning, but
  it is usually done on small examples. If the tuning doesn't carry over to
  larger inputs, it can fail quietly in real use.

![Figure 1. How one problem is solved. The harness gives the model the question and a short graph summary (not the edge list). The model writes Python code that runs on the graph in a sandbox with no internet, reads the output, and repeats for up to 8 steps. The final answer is checked by an exact solver.](figures/fig1_agent_loop.png)

**What has been done so far:**

| When | Who | What |
|---|---|---|
| Oct 15–26 | Zarzees | **Foundation.** Random-graph generator, exact solvers for the ground truth, answer scorer, GraphArena/GraphQA converters, 50+ tests |
| Nov 20–22 | Samin | **First full experiments with Qwen3-4B:** baselines, scaling, tools on/off, all optimizers, ablation, router, costs. Plus **HDA**, where the model writes one C++ program per task. Draft report in `report/` |
| Nov 22–23 | Zarzees | **Rerun with Qwen3-14B**, plus fixes for the large-graph failures: no-network sandbox, tool ladder, optimizers started where there is room to improve, scale-aware harness, decomposition, bigger test splits, full GraphArena/GraphQA |
| Nov 24–27 | Zarzees | **gh3 study:** a harness *without* a graph library, tested on 10 tasks never used in development. Cross-model check on **Gemma-4-12B-it** |
| Nov 28–29 | Zarzees | Found and fixed two bugs in the answer-check helpers and reran everything they touched. Optimized directly on Gemma and tested the result. Fixed the GEPA critic bug |
| Nov 28–29 | Bikash | **Merged all branches** (`bk/merge-zarzees-1129`). Checkpoints C1–C8: best harness chosen on dev data only, 4B GEPA rerun with Samin's exact 4B model, **Qwen3-32B**, HDA with **Qwen3-14B and gpt-oss-120b**, **cheap proxies** for large-graph accuracy, **specialists + router + decomposition**, **Python vs C × library**, Gemma repeats. Fixed the C sandbox and C library |

## 2. Datasets: what we use and how we built it

**Main data: our own random graphs.** We generate every problem ourselves
(`src/graphharness/generators.py`, `build_data.py`):

1. **Draw a random graph** from one of three standard families:
   Erdős–Rényi (random edges), Barabási–Albert (a few hub nodes) or
   Watts–Strogatz (small-world). Some tasks need a special shape, for example
   several components, or a 50/50 mix of graphs with and without a cycle.
2. **Hide shortcuts:** node ids are relabeled with random integers and the edge
   order is shuffled, so "the answer is nodes 0..5" can't be learned.
3. **Write the question** and compute the **exact answer** with NetworkX (for max clique, its exact
   branch-and-bound solver).
4. **Fixed seeds and checks:** every split is rebuilt from a seed and checked
   against a sha256 manifest. The newer splits are also checked to share no
   graph (even up to isomorphism) with any earlier split.

**Tasks.** Five main tasks: shortest path, connected components, cycle detection,
diameter and max clique (NP-hard). Reachability was added in the `*30` splits.

**Splits.** Train and validation use small graphs only. The test splits grow in
size:

| Split | Nodes per graph | Problems | Used for |
|---|---|---|---|
| train | 4–50 | 300 (60/task) | optimizer: finding failures |
| val | 4–50 | 150 (30/task) | optimizer: accepting edits |
| val_medium | 100–300 | 100 (20/task) | optimizer: the "medium validation" variant |
| test_small (and test_small_fresh) | 4–50 | 150 (30/task) | test |
| test_medium | 100–300 | 150 (30/task) | test |
| test_large | 500–1000 | 100 (20/task) | test |
| test_stress | 2000 | 50 (10/task) | test (noisy: only 10/task) |
| test_large30 / test_stress30 | 500–1000 / 2000 | 180 (30/task, 6 tasks) | test, the more reliable large splits |
| proxy_large (Bikash, C6) | 500–994 | 50 (10/task) | label for the proxy study; no overlap with test |
| train/val _sparse, _dense (Bikash, C7) | as train/val/val_medium | split by graph class | training class specialists |
| disconnected120 | 400–2000, 5–20 components | 120 | decomposition test |

**gh3 data (no-library study).** The same 5 tasks are the *seen* tasks
(training pool of 1,429 small problems). **10 unseen tasks** are used only for
the final test: reachability, common neighbors, triangle counting, node degree,
edge existence, edge count, disconnected nodes, and three NP-hard ones (max
independent set, min vertex cover, Hamiltonian path). Unseen splits: small
(200 problems, 4–50 nodes; one Gemma run scored only 189 of them), medium (140),
large (70, 500–1000 nodes) and NP-hard medium (60, 61–100 nodes).

**HDA data (program writing).** Phase 1: 10 polynomial tasks with 5 examples for
the model, tested on graphs from small up to 10k–20k nodes. Phase 2: max clique,
max independent set, min vertex cover, scored as quality = value / best known.

**Public benchmarks** (converted, full test sets, no sampling): GraphArena easy
(1,000) and hard (998), and GraphQA (1,500). Their graphs have at most 50 nodes,
so they only check that our harnesses are not broken on standard data.

## 3. Models

| Role | Model | Used in |
|---|---|---|
| Actor (solves problems) | **Qwen3-4B-Instruct-2507** | Samin's first experiments, HDA 4B, the 4B GEPA rerun |
| Critic (proposes edits) | Qwen2.5-7B-Instruct | 4B optimizer runs |
| Actor and critic | **Qwen3-14B** | all 14B and gh3 experiments (the critic is the same model) |
| Actor | **Qwen3-32B** | scaling check (Bikash, C4) |
| Actor | **gpt-oss-120b** | HDA program writing (Bikash, C5) |
| Actor (and critic when optimizing on it) | **Gemma-4-12B-it** | cross-model check, Gemma optimizer runs |

- All models are open-weight and run locally, with **no API calls**.
- Settings: temperature 0, 32k-token context, Qwen "thinking" mode **off**
  unless a result says otherwise.

## 4. How we run things

**One evaluation run** = one harness × one split × one repeat. For each problem
the agent loop of Figure 1 runs; then the scorer compares the answer with the
exact solution and writes per-problem scores.

**Compute.** Everything runs on Virginia Tech's ARC cluster as Slurm jobs, one
GPU per job (an L40S on *falcon* or an A100 on *tinkercliffs*; 32B and
gpt-oss-120b use 2–4 GPUs with tensor parallelism). Each job starts
its own vLLM server for the model, then runs the harnesses against it. Jobs are
resumable after a timeout.

**Safety and fairness.**
- Model-written code runs in a sandbox with **no internet access** (14B and
  gh3), so nothing can be looked up.
- Every test graph is freshly generated, so it can't have been memorized.
- Harnesses and optimizer choices are picked on validation data only, never on
  test data.

**Harnesses we compare.** Hand-written baselines (A, B, B v2), the scale-aware
harness, tool variants (no tools, Python without NetworkX, full NetworkX), and
harnesses produced by the optimizers.

**Optimizers.** All five are our own lightweight implementations of the
published ideas, so they share one evaluation loop:

| Optimizer | What the critic is allowed to change |
|---|---|
| SkillOpt | system prompt and rule list, based on failures from train |
| GEPA | only the system prompt (several candidates per round, keep the best) |
| RRSI | only the rules, one edit per round. Kept only if validation improves *and* neither half of the validation set drops by more than 5 points, to avoid lucky edits |
| Meta-Harness-lite | can also add Python helper code that runs in the sandbox |
| EvoSkill | grows a small library of "skills" (trigger + instruction + optional helper code) |

**How we measure.**
- **Accuracy** = % of problems answered exactly right. For paths, cycles and
  cliques the answer must be valid *and* optimal.
- Results are the **mean of 3 repeats** unless marked "single run".
- "5-task" numbers leave out reachability, so the old and new splits compare.

## 5. Results

### 5.1 Qwen3-4B (Samin)
- **The hand-written harness is strong on small graphs:** about 96% on held-out
  small graphs. It drops to about **73–75% on stress graphs**.
- **Tools matter enormously.** With NetworkX, large graphs score 84–92%; without
  tools, 0–11%.
- **The optimizers barely changed anything** (0–1 accepted edits). Two reasons:
  validation was already at ~100%, and GEPA had a bug. The bug is fixed and the
  4B GEPA run was redone (§5.12).
- **Overfitting probe:** with a 10-problem acceptance batch, validation rose
  92.7 → 98.7% while large-graph accuracy *fell* 95.0 → 90.0%.
- **HDA (C++ programs):** 8 of 10 easy tasks were perfect at every size. Max flow
  was perfect up to 2,000 nodes and dropped to 30% at 10–20k nodes. NP-hard tasks
  lose quality at scale.

### 5.2 Qwen3-14B: a bigger model alone does not fix big graphs
- **Better on small and medium graphs:** the best baseline goes from 95.8% to
  99.8% on small.
- **Stress graphs stay around 63–67%** for all three baselines, the same as or
  lower than with 4B.

![Figure 2. Accuracy by graph size for the best hand-written baseline (B v2), 3 repeats. The stress split here has only 10 problems per task, so the 4B-vs-14B gap at 2000 nodes may be noise.](figures/fig2_size.png)

### 5.3 Why large graphs fail, and the fix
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

![Figure 3. Scale-aware harness and its ablation on 2000-node graphs (14B, stress30, 3 repeats; "− check helpers" is 6 runs). Removing the size-aware rules (orange) is the only change that hurts a lot.](figures/fig3_ablation.png)

An earlier version of this table showed the check helpers *hurting* (91.8 with
them, 98.9 without), and the answer file looking more important (82.9 without
it). Both came from two bugs in the helpers, not real effects (see §6).

### 5.4 Optimizers work once they can *see* the large-graph problems
- **Small-graph validation:** 14B already scores ~94–97%, so there is nothing
  to improve. SkillOpt, GEPA, RRSI and Meta-Harness each accepted only 0–2 edits.
- **Medium-graph validation** (100–300 nodes, still smaller than the test
  graphs): all three optimizers we tried, started from baseline_a (full
  NetworkX), improved stress accuracy by a similar amount:

  | Harness (14B) | Edits accepted | stress30 (2000 nodes) | max clique on stress30 | old stress split |
  |---|---|---|---|---|
  | start: baseline_a | – | 77.6 | 29 | 66.7 |
  | SkillOpt | 1/10 | **90.4** | 94 | **81.3** |
  | GEPA | 3/10 | 88.0 | 94 | 78.0 |
  | RRSI | 4/10 | 89.6 | 92 | 80.0 |

  All numbers are test accuracy, mean of 3 repeats; the optimizers only saw
  medium validation graphs. On stress30 all three gain **10–13 points**, and
  max clique jumps from 29% to 92–94%. No optimizer clearly beats the others,
  and each is a single optimizer run (one seed).

![Figure 4. Accuracy on 2000-node graphs (stress30, 3 repeats) after optimizing with medium-graph validation (14B, start baseline_a, one optimizer run each).](figures/fig4_optimizers.png)

- **Optimizers can also overfit to small graphs.** SkillOpt, started from the
  no-NetworkX harness, switched the prompt to a full edge list. That helped on
  small graphs and failed on every stress graph (0%), because the prompt no
  longer fit in the model's context.

### 5.5 How much does the graph library do? (14B, small graphs)

| Tools | Accuracy |
|---|---|
| none | 38% |
| Python, no NetworkX | 77% |
| NetworkX with solver functions blocked | 72% |
| full NetworkX | 93% |

The model can write the algorithms itself; the library adds 10–15 points.
Without tools, accuracy collapses as graphs grow: 8% on medium.

![Figure 5. The tool ladder on small graphs (14B). Writing Python is the big step (38 → 77); the NetworkX library adds the rest.](figures/fig5_tools.png)

### 5.6 Breaking big graphs into smaller pieces (no tools)
The harness first shrinks the graph, for example to the part that contains the
two query nodes, or by repeatedly removing nodes that can't be in the answer.
- **Raw accuracy goes up** (medium 8% → 30%).
- **Most of that gain comes from cases where the shrinking itself gives away the
  answer.** Excluding those cases, the gain is only 1–3 points.
- 62% of stress problems still don't fit in the model's context.

### 5.7 Public benchmarks are too easy for this question
On the full GraphArena (easy and hard) and GraphQA test sets, all baselines
score **96–99%** with tools. Their graphs have at most 50 nodes, so they don't
test scaling.

### 5.8 gh3: a general harness without a graph library (14B)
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
- **On unseen tasks, the graph library doesn't help.** The bare starting point
  (no library, no recipes) is about as good as full NetworkX: 71 vs 75 on unseen
  small, 82 vs 81 on unseen large. The model writes the algorithms itself.
- **The 99% on seen tasks is mostly the recipes.** `t1_s3` spells out how to
  solve each of the 5 seen tasks, so it shows the model follows a given recipe
  well, not that it solves new problems on its own.
- **Recipes help less on new tasks.** On unseen small graphs they add 6 points
  over the starting point (77 vs 71), while the optimizer's harness adds 15 (86).
  On unseen large graphs the two tie on 6 of the 7 tasks (all 100%). The recipes
  harness leads (90 vs 86) only because of "disconnected nodes" (30% vs 0%), a
  task whose answer lists hundreds of nodes. That comes from t1_s3's general rule
  "save the answer to a file, never type a long node list", not from a task recipe.
- **Unseen NP-hard tasks stay hard for everyone** (21–40%). Most other unseen
  tasks are simple (degree, edge count, triangles), so hard new tasks remain open.
- **The scale-aware harness doesn't port directly to no-library mode:** that
  variant (`baseline_c_scale_nolib`) scores only 56% on stress30.
- **Code-skill tier:** this harness preloads algorithm code, so it is
  reported separately from rules-only harnesses.

![Figure 6. gh3 on Qwen3-14B: seen tasks on 2000-node graphs, unseen tasks on small and large graphs, and unseen NP-hard tasks (3 repeats).](figures/fig6_gh3.png)

Full table: run `python analysis/scripts/gh3_aggregate.py results/qwen3-14b/gh3/final/runs`.

### 5.9 Other models: do these harnesses work on Gemma-4-12B?
We took gh3 harnesses that were built and tuned on Qwen3-14B and ran them
unchanged on a different model, **Gemma-4-12B-it**. Rows marked * are 3-run
averages on Gemma; the others are single runs (Qwen numbers are 3-run averages).
Accuracy in %:

| Harness (built on Qwen3-14B) | Qwen small | Gemma small | Qwen stress30 | Gemma stress30 | Gemma unseen small | Gemma GraphArena hard |
|---|---|---|---|---|---|---|
| starting point (Python, no NetworkX)* | 78 | 50 | 71 | 54 | 61 | 53 |
| hand-engineered rules (t1_s3) | 99 | 65 | **99** | 61 | 69 | 89 |
| optimizer output, SkillOpt (a_so_train6) | 99 | 79 | 89 | **74** | 76 | 87 |
| optimizer output, SkillOpt (a_so_big6)* | 98 | 79 | 89 | 72 | 71 | 86 |
| *code-skill tier:* hand-written solvers (t2_solvers) | 100 | 63 | 93 | **80** | 61 | 59 |
| *reference:* full NetworkX + scale-aware | 100 | 69 | 100 | 69 | 62 | 77 |

What this shows:
- **Every harness helps Gemma compared with its own starting point,** but Gemma
  is 13–38 points below Qwen with the same harness.
- **Hand-engineered rules transfer worst.** They give 99% on Qwen but only 61%
  on Gemma on stress30, because they were tuned to Qwen's behaviour.
- **The optimizer's harnesses transfer best among rules-only harnesses**
  (73–74% on Gemma stress30). Preloaded solvers do best on stress30 (80%) but
  poorly on the public benchmarks.
- **Even full NetworkX doesn't rescue Gemma** (69%). The weak point is how the
  model uses the tools, not the tools themselves.

**Optimizing directly on Gemma.** We then ran SkillOpt with Gemma as both actor
and critic (same setup as a_so_big6, 2 seeds). Seed 2 was picked on validation
only (98% vs 76%). It changed only the rules; NetworkX stayed blocked. Test
results on Gemma, 3-run averages, accuracy in %:

| Harness, run on Gemma | small | medium | large30 | stress30 | unseen small | unseen medium | unseen large | unseen NP-hard |
|---|---|---|---|---|---|---|---|---|
| starting point (no NetworkX) | 50 | 59 | 56 | 54 | 61 | 76 | 71 | 16 |
| tuned on Qwen (a_so_big6) | 79 | 82 | 79 | **72** | 71 | 79 | 79 | **42** |
| **tuned on Gemma** (gemma_opt_so_big6_s2) | **96** | **94** | **84** | **72** | **78** | **81** | **80** | 24 |

- **Tuning on the target model helps a lot on seen tasks at small and medium
  size** (+18 and +11 points over the Qwen-tuned harness), and a little on
  unseen small tasks (+7).
- **The gain shrinks with graph size:** +4 on large30 and none on stress30. The
  same pattern as Finding 3: the validation graphs were small to medium.
- **It is worse on unseen NP-hard tasks** (24% vs 42%), so some of the new rules
  are tuned to the training tasks.

**More Gemma repeats (Bikash, C3).** Three rows that were single runs are now
multi-run:

| Harness on Gemma (runs) | small | medium | large30 | stress30 | unseen small | unseen NP-hard |
|---|---|---|---|---|---|---|
| hand-engineered rules `t1_s3` (2) | 63.0 | 67.0 | 61.7 | 61.2 | 67.9 | 18.4 |
| full NetworkX + scale-aware (3) | 70.9 | 72.2 | 66.1 | 65.0 | 63.8 | 31.1 |
| scale-aware without library (3) | 80.4 | 66.4 | 63.0 | 64.6 | 71.3 | 28.9 |

The conclusions above do not change. The added repeats used the check helpers
before the fix, which changes Gemma results by about one problem.

![Figure 7. The same harnesses on Qwen3-14B (where they were built) and on Gemma-4-12B, 2000-node graphs. Gemma numbers for the starting point and a_so_big6 are 3-run averages, the others single runs.](figures/fig7_gemma.png)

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

### 5.10 Qwen3-32B: does an even bigger model fix large graphs? (Bikash, C4)
Same harnesses and splits, 3 repeats, 5 tasks:

| Harness | small fresh (32B) | medium (32B) | large30 14B → 32B | stress30 14B → 32B |
|---|---|---|---|---|
| A | 82.2 | 85.1 | 84.0 → 87.3 | 77.6 → 75.6 |
| B | 84.7 | 84.2 | 78.9 → 76.2 | 74.7 → 71.3 |
| B v2 | 96.2 | 92.9 | 92.9 → 90.9 | 76.7 → **83.6** |
| RRSI (optimized on 14B, medium validation) | 92.4 | 86.2 | 95.8 → 85.3 | 89.6 → 72.7 |
| scale-aware, no check helpers | **99.6** | **99.3** | 99.6 → **93.6** | 98.1 → **93.3** |
| scale-aware, full | 97.6 | 87.1 | rerun pending | rerun pending |

- **32B does not fix large graphs on its own:** with hand-written harnesses it is
  within −3 to +7 points of 14B at 2000 nodes.
- **The scale-aware design carries over (93% at 2000 nodes),** but harnesses tuned
  on 14B lose some of their gain on 32B: the RRSI harness drops 17 points.
- The full scale-aware row used the buggy check helpers and is being rerun.

![Figure 8. Qwen3-14B vs Qwen3-32B on the same harnesses (large30 and stress30, 5 tasks, 3 repeats).](figures_all/figA_14b_vs_32b.png)

### 5.11 Picking the best harness on dev data only (Bikash, C1)
"Scale-aware without check helpers" had first been chosen on test data. Checked
again on dev splits only (val, val_medium, a 500–1000-node dev split; 14B, 3 repeats):

| Variant | dev mean |
|---|---|
| without check helpers | 99.7 |
| full scale-aware | 99.2 (buggy helpers; rerun pending) |
| without "never return nothing" | 92.8 |
| without answer file | 86.0 |
| without size-aware rules | 72.4 |

The ranking of the parts matches the test ranking: size-aware rules matter most.

### 5.12 The 4B GEPA rerun (Bikash, C2)
Rerun with the fixed GEPA and **Samin's exact model** (Qwen3-4B-Instruct-2507,
critic Qwen2.5-7B), 10 rounds, small-graph validation, 3 test repeats:

| Harness (4B) | small fresh | medium | large | stress |
|---|---|---|---|---|
| baseline A | 88.4 | 86.2 | 84.3 | 66.0 |
| GEPA from A (2 edits, val 92 → 96) | 84.4 | 85.6 | 80.3 | 66.7 |
| baseline B | 93.8 | 92.0 | 90.7 | 74.5 |
| GEPA from B (1 edit, val 96 → 98) | 91.8 | 90.7 | 85.7 | 68.7 |

- GEPA now accepts edits that raise validation accuracy, but **test accuracy goes
  down on almost every split**, most on large graphs (−4 to −5 points): the same
  overfitting pattern as the probe in §5.1.
- Our earlier rerun (`results/qwen3-4b/gepa_rerun/`) used the wrong checkpoint
  (`Qwen3-4B`, the thinking model), which explains its 48% start. Use this one.

### 5.13 Cheap proxies for large-graph accuracy (Bikash, C6)
Can we rank harnesses for large graphs without testing on large graphs? 170
candidate harnesses (all from the 14B optimizers), labeled by accuracy on 50 new
500–994-node problems:

| Proxy | Spearman (all 170) | cost per candidate |
|---|---|---|
| 10 medium-graph problems | **0.57** | ~70k tokens (with 10 small) |
| static harness features | 0.45 | none |
| optimizer's own validation score | 0.33 | already paid |
| LLM rubric, evolved (SkillLift-style) | 0.29 | ~0.8k tokens per judgment + training |
| LLM rubric, zero-shot | 0.24 | ~0.8k tokens per judgment |
| 10 small-graph problems | 0.18 | (in the 70k above) |
| full large-graph test (the label) | 1 | 496k tokens |

- **A few medium-graph problems are the best cheap signal,** at 1/7 of the cost.
- The LLM judge (14B) rewards long, careful-sounding harnesses, which often do
  worse on large graphs.

![Figure 9. How well each cheap signal ranks 170 candidate harnesses by large-graph accuracy (Spearman, 95% bootstrap interval).](figures_all/figC_proxies.png)

### 5.14 Specialists, routers and decomposition (Bikash, C7)
**Specialists** = SkillOpt run on one graph class (sparse, dense, max clique).
**Routers** pick one harness per problem from cheap features; fitted on dev data,
tested on large30/stress30 (14B, 3 repeats):

| Router (14B) | large30 | stress30 |
|---|---|---|
| best single harness on dev (scale-aware, buggy helpers) | 98.9 | 93.1 |
| rule router with small-graph specialists | 90.2 | 25.4 |
| rule router with medium-validated specialists | 97.0 | 92.0 |
| **learned router** | 98.7 | **97.6** |
| oracle (upper bound, not a method) | 100 | 99.8 |

- Specialists validated on small graphs switched to a full edge-list view and
  score **0%** on 2000-node graphs (the prompt no longer fits).
- The medium-validated max-clique specialist gets **93%** on 2000-node max clique
  (baseline A: 37%).
- The router's gain came from moving cycle detection away from the scale-aware
  harness. With the helper fix that harness alone gets 100% on stress30, so the
  gain will likely disappear; it is being recomputed.
- **Decomposition** (each connected component solved separately): max clique with
  the scale-aware harness goes 91 → **100%**; max independent set and min vertex
  cover stay near 0%, because each component is still NP-hard.

### 5.15 Python vs C, with and without a library (Bikash, C8)
Does NetworkX make the tasks trivial? 14B, harness B v2, 3 repeats:

| Language / library | small fresh | medium | large30 |
|---|---|---|---|
| Python + NetworkX | 99.3 | 96.2 | 96.5 |
| Python, no library | 79.6 | 72.2 | 71.5 |
| C, no library | 13.1 | 13.3 | 19.1 |
| C + small C graph library | rerun pending | | |

- Without a library Python loses 20–25 points; in C the model rarely gets it right.
  Main C failures: answers with node ids that don't exist (array index instead of
  the real id) and empty answers.
- The first C-with-library numbers came from a broken C interface; it is fixed and
  the rerun is queued.

### 5.16 Writing programs across models (HDA, Bikash, C5)
The model writes one C++ program per task from 5 examples; the frozen program
then runs on graphs up to 10k–20k nodes with no LLM. Accuracy, mean of 10 tasks,
3 seeds, 5 sizes:

| Model | task statement given | task statement hidden |
|---|---|---|
| Qwen3-4B (Samin) | 96 | 57 |
| Qwen3-14B | 95 | 41 |
| gpt-oss-120b | **99** | **99** |

- **Correct programs scale:** given the statement, accuracy hardly changes from
  small graphs to 10k–20k nodes.
- **Guessing the task from examples is the hard part** for the Qwen models.
- **NP-hard tasks stay hard:** even gpt-oss-120b's max independent set programs
  drop to 0.18 quality at 2000 nodes.
- **The compiler tool matters (4B):** without it, failed submissions rise 4 → 17 of 60.

![Figure 10. HDA: test accuracy of the frozen programs by model, task statement given vs hidden.](figures_all/figB_hda_models.png)

### 5.17 Cost and graph characteristics
- **Optimizer cost:** one 10-round run is 0.5–4 M tokens on 4B (4–24 min) and
  0.5–12.9 M on 14B (9–54 min). A full large-graph check of one candidate is
  ~0.5 M tokens.
- **Size is the main driver of errors:** across all harnesses, 4B goes 93 → 72%
  and 14B 97 → 65% from small to 2000-node graphs. Max clique is the hardest task
  at scale. Details: `analysis/compare_4b_14b/SUMMARY.md` §6.

## 6. Things to be careful about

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
  fixed in `src/graphharness/gepa.py`. Use Bikash's rerun (§5.12). Our earlier rerun in
  `results/qwen3-4b/gepa_rerun/` used `Qwen3-4B` (the thinking model) instead of
  Samin's `Qwen3-4B-Instruct-2507`, so it started at 48% and is **not comparable**.
- **Some runs still use the buggy check helpers** and are being rerun by Bikash:
  full scale-aware on 32B (§5.10), on dev splits (§5.11), in the router and in
  decomposition (§5.14).
- **The 4B "decomposition + repair 12/12" used the exact solution** to repair
  components; do not report it. §5.14 has the version without it.
- **disconnected120 node ids are contiguous per component**, so id ranges hint at
  the components.
- **The first C results came from a broken C interface** (§5.15).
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

## 7. Open decisions for the team

1. **Which story is the paper?** Options:
   - (a) "harnesses tuned on small graphs vs large graphs": 4B → 14B → scale-aware
     harness → medium-graph validation;
   - (b) the HDA program-synthesis direction;
   - (c) the gh3 "general harness without a library" study;
   - or (a) as the main story with (b) and (c) as extensions.
2. **Which "best harness" to report.** With the helper bugs fixed, the full
   scale-aware harness is best (100% on stress30), and the check helpers no
   longer look harmful.
3. **Combining branches.** Done by Bikash: this branch now holds `master`,
   Samin's branch and C1–C8. It is still to be merged into `master`.
4. **Report writing.** The AI-DRAFT sections in `report/` need to be rewritten.
   Bikash's `report/REPORT_SCAFFOLD.md` gives the structure (no prose).

**Instructor feedback, where it is answered:**

| Feedback | Where |
|---|---|
| Proxies for large-graph generalization (SkillLift) | §5.13 |
| Python/NetworkX may make the tasks trivial | §5.5, §5.8, §5.15, §5.16 |
| Performance by graph characteristics | §5.17 |
| GEPA / SkillOpt / EvoSkill baselines | §5.1, §5.4, §5.12 |
| Report optimization costs | §5.17 |
| Specialized harnesses + router; per-subgraph harness | §5.14 |
| RRSI for overfitting | §5.1 probe, §5.4, §5.12 |
| Proposal partly detected as AI-written | team writes all report text |

## 8. Dec 1 talk and the plan to Dec 11

**Suggested talk outline (about 10 slides):**
1. The question and what a harness is (Figure 1).
2. Data and models: random graphs up to 2000 nodes, exact answers; Qwen3 4B/14B/32B, Gemma, gpt-oss.
3. Bigger model ≠ fix: 4B → 14B (Figure 2) → 32B (Figure 8).
4. The failures are the harness's fault; the scale-aware fix (Figure 3).
5. Optimizers need to see hard cases: small validation overfits (4B GEPA), medium validation works (Figure 4).
6. Cheap proxies: what predicts large-graph accuracy (Figure 9).
7. Specialists, routers and decomposition (§5.14).
8. Does the library make it trivial? tool ladder, unseen tasks, Python vs C (Figures 5–6, §5.15).
9. Harnesses are model-specific (Figure 7); program writing scales when the program is right (Figure 10).
10. Lessons, caveats and the plan below.

**Status Nov 30:** all of Zarzees's runs are done and none are running.
Bikash's reruns with the fixed check helpers (32B scale-aware, dev choice, router,
decomposition, C with library) were queued for Nov 30.

**To finish by Dec 11:**
- Fold in Bikash's reruns and decide the final "best" harness.
- Decide the paper's main story (§7). Suggested: "harnesses tuned on small graphs
  vs large graphs" as the main line (4B → 14B → 32B, scale-aware harness,
  medium-graph validation, proxies), with gh3 and HDA as extensions.
- Merge into `master`, and write the report text following `report/REPORT_SCAFFOLD.md`.

## 9. Glossary

| Term | Meaning |
|---|---|
| harness | everything around the frozen model: prompt, rules, tools, limits, answer reading |
| actor / critic | the model that solves problems / the model that proposes harness edits |
| validation set | problems used to decide whether to keep an edit; never used for the final numbers |
| seen / unseen tasks | tasks used during development / tasks only used for the final test (gh3) |
| stress30 | the 2000-node test split with 30 problems per task |
| scale-aware harness | our harness with answer file, size-aware rules, "never return nothing" and check helpers |
| check helpers | sandbox functions that test whether an answer is valid (not whether it is optimal) |
| HDA | "harness-developing agent": the model writes a program per task, which is then run without the LLM |
| dev splits | val, val_medium and a 500–1000-node dev split: data allowed for choosing harnesses |
| proxy | a cheap signal used to rank harnesses instead of a full large-graph test |
| specialist / router | a harness optimized on one graph class / picks one harness per problem |
| decomposition | solving each connected component separately and combining the answers |
| NP-hard tasks | max clique, max independent set, min vertex cover, Hamiltonian path: no known fast exact method |

## 10. Where to find things

This branch is organized by model: `results/qwen3-14b/`, `results/qwen3-32b/`,
`results/gemma-4-12b/`, `experiments/final/` (4B), and `analysis/` for everything
that combines them (including this report).

| What | Where |
|---|---|
| 4B results and paper draft (Samin) | `experiments/final/RESULTS_INDEX.md`, `report/` |
| HDA (4B) and HDA paper | `experiments/hda/`, `hda_pipeline/`, `report/hda_paper.tex` |
| Bikash's combined report | `analysis/progress_report_all.md`, `analysis/PROGRESS_REPORT_ALL.pdf` |
| 32B | `results/qwen3-32b/RESULTS.md` |
| HDA across models | `analysis/C5_HDA_MODELS.md` |
| best harness on dev | `results/qwen3-14b/harness_study/E19_scale_dev/RESULTS.md` |
| proxies | `results/qwen3-14b/harness_study/E20_proxy/results.md` |
| specialists, router, decomposition | `results/qwen3-14b/harness_study/E21_router/RESULTS.md` |
| Python vs C | `results/qwen3-14b/harness_study/E22_lang_lib/` |
| 4B GEPA rerun (use this one) | `experiments/final/E3_optimizers_gepafix/RESULTS.md` |
| known problems and fixes | `analysis/CONSISTENCY_FIXES.md` |
| final-report outline | `report/REPORT_SCAFFOLD.md` |
| 14B results, start page | `results/qwen3-14b/harness_study/README.md` |
| 4B vs 14B tables and figures | `analysis/compare_4b_14b/SUMMARY.md` |
| Newer 14B experiments | `analysis/compare_4b_14b/NEW_EXPERIMENTS.md` |
| gh3 plan and per-track notes | `results/qwen3-14b/gh3/PLAN.md`, `results/qwen3-14b/gh3/*/STATUS.md` |
| Our earlier 4B GEPA rerun (wrong checkpoint, superseded) | `results/qwen3-4b/gepa_rerun/JOBS.md` |
| Gemma-4-12B cross-model results | `results/gemma-4-12b/gh3_crossmodel/runs/` (summarize with `analysis/scripts/gh3_aggregate.py`) |
| How to run jobs on VT ARC | `scripts/qwen14b/README.md` |
| Benchmark contents | `data/bench/README.md` |
| Report figures (regenerate) | `analysis/figures/` (`make_report_figures.py`), Figures 8–10 in `analysis/figures_all/` (`make_all_report_figures.py`) |

Large files (step-by-step transcripts, caches, logs) are kept on VT ARC in
`/home/zarzees5075/cs5624-zarzees/results/` and are not in git.
