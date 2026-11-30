# Combined progress report: Harness Optimization for Graph Reasoning

*CS 5624 project. Status as of 2026-11-29, 20:30 (presentation Dec 1, final deadline Dec 11).
Covers all three GitHub branches (`master`, `saminrk-experiments`, `zarzees/experiments` up to
`08bd6cd4`) plus the checkpoint runs C1–C8 on the local branch `bk/integration`, which merges all three.
Zarzees's own report on his branch (`analysis/progress_report.md`) is kept unchanged; this file
extends it. Internal team document; the course report text must still be written by the team.*

## At a glance

- **The question:** if we tune the instructions and tools around an LLM (its *harness*) on small
  graphs, does the tuning still work on big graphs (up to 2000 nodes)?
- **Finding 1, a bigger model is not the fix.** Qwen3-4B, 14B and 32B all score 95–100% on small
  graphs with a good hand-written harness and drop to 66–84% on 2000-node graphs. Going from 14B to
  32B changes 2000-node accuracy by −3 to +7 points for the hand-written harnesses.
- **Finding 2, the failures are the harness's fault.** A *scale-aware* harness (same step and time
  budget) takes 14B to **100%** on 2000-node graphs. Its size-aware rules do almost all of the work.
  On 32B the same idea gives 93%, but harnesses built or optimized on 14B lose 5–17 points on 32B.
- **Finding 3, optimizers need to see hard cases.** Validated on small graphs, optimizers change
  little or make large graphs worse (4B GEPA, rerun with the bug fixed: validation up, test down on
  every split, −5 points on large graphs). Validated on medium graphs, SkillOpt, GEPA and RRSI all
  raise 14B accuracy on 2000-node graphs from 78% to 88–90%.
- **Finding 4, small-graph scores are a poor guide for large graphs.** Over 170 candidate harnesses,
  the optimizer's own validation score correlates only 0.33 with large-graph accuracy (0.10 among
  full-NetworkX harnesses). Ten medium-graph problems do much better (0.57) at 1/7 of the cost of a
  large-graph test. LLM-judged rubrics, including a SkillLift-style evolved rubric, did not help.
- **Finding 5, specialists and routing.** Specialists tuned on small graphs of one kind break at scale
  (0% on 2000-node graphs). A router learned on dev data gets 97.6% on 2000-node graphs vs 93.1% for the
  best single harness (before the check-helper fix, see §8). A max-clique specialist tuned on *medium*
  graphs gets 93% on 2000-node max clique, vs 37% for its starting harness.
- **Finding 6, no graph library needed for new tasks.** On 10 tasks never used in development, a
  harness without NetworkX does as well as full NetworkX: the model writes the algorithms itself.
- **Finding 7, harnesses are model-specific.** The same harnesses lose 13–38 points on Gemma-4-12B;
  optimizing directly on Gemma recovers most of the gap on small and medium graphs.
- **Finding 8, writing programs (HDA).** When the model writes one program per task and the program
  is then run on graphs up to 10–20k nodes, all three models (4B, 14B, gpt-oss-120b) reach 95–99%
  if the task statement is given. If the task must be inferred from 5 examples, only gpt-oss-120b
  stays at 99% (4B 57%, 14B 41%). Taking away the compiler tool costs 4B about 14 points.

## 1. What is our project?

An LLM can answer questions about small graphs, like "what is the shortest path from node 3 to node
7?" We ask: **does that keep working on big graphs?** And if we tune the harness on small, cheap graphs,
does the tuned harness also work on large ones?

- **Harness:** everything around the model, with the model weights frozen: the system prompt, rules,
  tools (a Python sandbox, with or without the NetworkX graph library), the step and time limits, and
  how the answer is read.
- **Optimizer:** a loop where a second LLM (the *critic*) reads failures and proposes harness edits.
  An edit is kept only if accuracy on a validation set improves. No model is trained.
- **Why it matters:** tuning a harness is cheap compared with fine-tuning, but it is usually done on
  small examples. If the tuning does not carry over to larger inputs, it can fail quietly in real use.

![Figure 1. How one problem is solved. The harness gives the model the question and a short graph summary (not the edge list). The model writes Python code that runs on the graph in a sandbox with no internet, reads the output, and repeats for up to 8 steps. The final answer is checked by an exact solver.](figures/fig1_agent_loop.png)

**What has been done so far:**

| When | Who | Branch | What |
|---|---|---|---|
| Oct 15–26 | Zarzees | `master` | **Foundation.** Random-graph generator, exact solvers, answer scorer, GraphArena/GraphQA converters, 50+ tests |
| Nov 20–22 | Samin | `master`, `saminrk-experiments` | **First full experiments with Qwen3-4B:** baselines, scaling, tools on/off, all optimizers, ablation, router, costs. **HDA** (the model writes one C++ program per task), HDA prompt optimizers, compiler-tool ablation, HDA paper draft |
| Nov 22–23 | Zarzees | `zarzees/experiments` | **Rerun with Qwen3-14B** plus fixes for the large-graph failures: no-network sandbox, tool ladder, scale-aware harness, decomposition, bigger test splits, full GraphArena/GraphQA |
| Nov 24–27 | Zarzees | `zarzees/experiments` | **gh3 study** (harness without a graph library, 10 unseen tasks); cross-model check on **Gemma-4-12B-it** |
| Nov 28–29 | Zarzees | `zarzees/experiments` | Fixed two check-helper bugs and reran the affected runs; optimized directly on Gemma; SkillOpt/GEPA medium-validation runs on the 2000-node split |
| Nov 28–29 | Bikash | `bk/integration` (local) | Merged all branches. Checkpoints C1–C8: best-harness choice on dev data, 4B GEPA rerun with the right 4B model, **Qwen3-32B**, HDA with **Qwen3-14B and gpt-oss-120b**, **cheap proxies** (SkillLift-style), **specialists + router + decomposition**, **Python vs C × library**, Gemma repeats. Fixed the C sandbox interface and C library |

## 2. Branches: what is where

| Branch | Last change | Holds |
|---|---|---|
| `master` | Nov 22 (Samin's PR #1 merged) | Qwen3-4B harness study (`experiments/final/`), HDA phase 1 and 2, HDA paper |
| `saminrk-experiments` | Nov 22 | Everything on `master` plus HDA prompt optimizers and the compiler-tool ablation |
| `zarzees/experiments` | Nov 29 (`08bd6cd4`) | Qwen3-14B (`results/qwen3-14b/`), gh3, Gemma (`results/gemma-4-12b/`), progress report |
| `bk/integration` (local, not pushed) | Nov 29 | All three merged + C1–C8 results: `results/qwen3-32b/`, `results/qwen3-14b/harness_study/E19*`–`E22*`, `experiments/final/E3_optimizers_gepafix/`, `analysis/C5_HDA_MODELS.md`, `analysis/CONSISTENCY_FIXES.md`, `report/REPORT_SCAFFOLD.md` |

## 3. Datasets

**Main data: our own random graphs** (`src/graphharness/generators.py`, `build_data.py`):

1. **Draw a random graph** from one of three families: Erdős–Rényi (random edges), Barabási–Albert
   (a few hub nodes) or Watts–Strogatz (small-world), plus trees and mixed shapes where a task needs
   them (several components, or a 50/50 mix of graphs with and without a cycle).
2. **Hide shortcuts:** node ids are relabeled with random integers (up to 10× the node count) and the
   edge order is shuffled.
3. **Write the question** and compute the **exact answer** (NetworkX; exact branch-and-bound for max
   clique).
4. **Fixed seeds and checks:** every split is rebuilt from a seed and checked against a sha256
   manifest; newer splits share no graph (even up to isomorphism) with earlier splits.

**Tasks.** Five main tasks: shortest path, connected components, cycle detection, diameter and max
clique (NP-hard). Reachability was added in the `*30` splits. "5-task" numbers leave it out.

**Splits.**

| Split | Nodes per graph | Problems | Used for |
|---|---|---|---|
| train | 4–50 | 300 (60/task) | optimizer: finding failures |
| val | 4–50 | 150 (30/task) | optimizer: accepting edits |
| val_medium | 100–300 | 100 (20/task) | optimizer: the "medium validation" variant |
| test_small (and test_small_fresh) | 4–50 | 150 (30/task) | test (`test_small_fresh` is unseen by every harness) |
| test_medium | 100–300 | 150 (30/task) | test |
| test_large | 500–1000 | 100 (20/task) | test |
| test_stress | 2000 | 50 (10/task) | test (noisy: only 10/task) |
| test_large30 / test_stress30 | 500–1000 / 2000 | 180 (30/task, 6 tasks) | test, the more reliable large splits |
| proxy_large (new, C6) | 500–994 | 50 (10/task) | label for the proxy study; no overlap with any test split |
| train/val_sparse, _dense, val_medium_sparse/_dense (new, C7) | as train/val/val_medium | split by graph class | training class specialists |
| disconnected120 | 400–2000, 5–20 components | 120 | decomposition test |

"Sparse" means a forest or average degree below 2.5; the rest is "dense" (max clique is handled
separately).

**gh3 data (no-library study).** The 5 tasks above are the *seen* tasks (training pool of 1,429 small
problems). **10 unseen tasks** are used only for the final test: reachability, common neighbors,
triangle counting, node degree, edge existence, edge count, disconnected nodes, and three NP-hard ones
(max independent set, min vertex cover, Hamiltonian path). Unseen splits: small (200 problems, 4–50
nodes; one Gemma run scored only 189 of them), medium (140), large (70, 500–1000 nodes) and NP-hard
medium (60, 61–100 nodes).

**HDA data (program writing).** Phase 1: 10 polynomial tasks (bipartite check, common neighbors,
connected components, cycle detection, diameter, max flow, MST weight, reachability, shortest path,
triangle count) with 5 examples for the model and test graphs in five sizes: small, medium, large,
xl (2,000 nodes) and stress (10k–20k nodes). Phase 2: max clique, max independent set, min vertex cover,
scored as quality = value / best known (0 if the answer is not feasible).

**Public benchmarks** (converted, full test sets): GraphArena easy (1,000) and hard (998), GraphQA
(1,500). Their graphs have at most 50 nodes, so they only check that our harnesses work on standard data.

## 4. Models

| Role | Model | Used in |
|---|---|---|
| Actor (solves problems) | **Qwen3-4B-Instruct-2507** | Samin's 4B study, HDA 4B, C2 GEPA rerun |
| Critic (proposes edits) | Qwen2.5-7B-Instruct | 4B optimizer runs |
| Actor and critic | **Qwen3-14B** | all 14B and gh3 experiments, C5–C8 |
| Actor | **Qwen3-32B** (new) | C4 scaling study (4 GPUs, tensor parallel) |
| Actor | **gpt-oss-120b** (new, MXFP4, reasoning "medium") | C5 HDA |
| Actor (and critic when optimizing on it) | **Gemma-4-12B-it** | cross-model check, Gemma optimizer runs |

- All models are open-weight and run locally with vLLM, **no API calls**.
- Settings: temperature 0, 32k-token context (gpt-oss 64k in HDA), Qwen "thinking" mode **off** unless
  a result says otherwise.

## 5. How we run things

**One evaluation run** = one harness × one split × one repeat. For each problem the agent loop of
Figure 1 runs; the scorer compares the answer with the exact solution and writes per-problem scores.

**Compute.** Virginia Tech ARC, Slurm. Each job starts its own vLLM server, then runs the harnesses
against it. 4B/14B: one L40S or two A30s; Qwen3-32B and gpt-oss-120b: two L40S (four A30s for the
later 32B reruns), with tensor parallelism. Jobs are resumable.

**Safety and fairness.**
- Model-written code runs in a sandbox with **no internet access**.
- Every test graph is freshly generated, so it cannot have been memorized.
- Harnesses and optimizer choices are picked on validation data only (C1 re-checks the one choice
  that had been made on test data).

**Optimizers.** All five are our own lightweight implementations of the published ideas, sharing one
evaluation loop:

| Optimizer | What the critic is allowed to change |
|---|---|
| SkillOpt | system prompt and rule list, based on failures from train |
| GEPA | only the system prompt (2 candidates per round, keep the best) |
| RRSI | only the rules, one edit per round; kept only if validation improves *and* neither half of the validation set drops by more than 5 points |
| Meta-Harness-lite | can also add Python helper code that runs in the sandbox |
| EvoSkill | grows a small library of "skills" (trigger + instruction + optional helper code) |

**HDA protocol.** The model sees k=5 input/output examples (and, in the "given" condition, the task
statement), writes a C++17 program with a compiler and test tool, gets 3 iterations of 8 tool steps,
and submits. The frozen program is then run on the test graphs with no LLM. Seeds 0–2.

**How we measure.** Accuracy = % of problems answered exactly right (paths, cycles and cliques must be
valid *and* optimal). Mean of 3 repeats unless marked "single run". McNemar tests pair problems across
harnesses; proxies use Spearman correlation with bootstrap 95% intervals.

## 6. Results

### 6.1 Qwen3-4B (Samin, `master`)
- **Hand-written harnesses are strong on small graphs:** on held-out small graphs A 88.4%, B 93.8%,
  B v2 95.8%. They drop to **66–75% on 2000-node graphs** (A 66.0, B 74.5, v2 73.3).
- **B beats v2 on large graphs** (90.7 vs 85.3%), v2 leads on small.
- **Tools matter enormously:** with tools v2 gets 96.4% on small graphs vs 35.8% without; without
  tools large graphs score 0–11% even with a 32k context.
- **Optimizers barely changed anything** (0–1 accepted edits), because validation was already at
  ~100% and GEPA had a bug (fixed, rerun in §6.5).
- **Overfitting probe (RRSI-style):** with a 10-problem acceptance batch, validation rose 92.7 → 98.7%
  while large-graph accuracy *fell* 95.0 → 90.0%.
- **Public benchmarks (100/task):** B is best on GraphArena (75.6 easy, 62.6 hard); v2 ties B on
  GraphQA (89.2 vs 89.0).
- **Router at scale:** on 120 disconnected graphs, global v2 30.8% and a rule router 29.2%. The earlier
  "decomposition + repair 12/12" used the exact solution and is **not a valid result** (§8); the
  oracle-free version is in §6.7.

### 6.2 Qwen3-14B (Zarzees, `zarzees/experiments`)
**A bigger model alone does not fix big graphs.** Small and medium improve (B v2: 95.8 → 99.8% small),
but 2000-node graphs stay around 63–67% for all three baselines.

![Figure 2. Accuracy by graph size for the best hand-written baseline (B v2), 4B vs 14B, 3 repeats. The stress split here has only 10 problems per task.](figures/fig2_size.png)

**Why large graphs fail, and the fix.** Exact answers take under a second even at 2000 nodes; the
failures came from the harness: re-typing long answers (200–500-node paths) past the reply limit, a
rule that said "use a heuristic on large graphs" (tiny cliques), and slow all-pairs code that timed out.
The **scale-aware harness** adds an answer file, size-aware rules, "never return nothing" and check
helpers. With the check-helper bugs fixed (§8):

| Harness (14B, stress30, 5 tasks) | Accuracy |
|---|---|
| best hand-written baseline (v2) | 76.7 |
| **scale-aware harness** | **100.0** |
| scale-aware without size-aware rules | 68.2 |
| scale-aware without the answer file | 97.6 |
| scale-aware without "never return nothing" | 99.8 |
| scale-aware without the check helpers | 98.1 (6 runs) |

![Figure 3. Scale-aware harness and its ablation on 2000-node graphs (14B, stress30). Removing the size-aware rules is the only change that hurts a lot.](figures/fig3_ablation.png)

**Optimizers work once they can see harder graphs.** Small-graph validation: 0–2 accepted edits.
Medium-graph validation (100–300 nodes), started from baseline A:

| Harness (14B) | Edits accepted | stress30 | max clique on stress30 |
|---|---|---|---|
| start: baseline A | – | 77.6 | 29 |
| SkillOpt | 1/10 | **90.4** | 94 |
| GEPA | 3/10 | 88.0 | 94 |
| RRSI | 4/10 | 89.6 | 92 |

![Figure 4. Accuracy on 2000-node graphs after optimizing with medium-graph validation (14B, one optimizer run each, 3 test repeats).](figures/fig4_optimizers.png)

Optimizers can also overfit to small graphs: SkillOpt, started from the no-NetworkX harness, switched
the prompt to a full edge list, which helped on small graphs and gave 0% on every 2000-node graph
(the prompt no longer fits in the context).

**How much does the graph library do (small graphs)?** no tools 38%, Python without NetworkX 77%,
NetworkX with solver functions blocked 72%, full NetworkX 93%.

![Figure 5. The tool ladder on small graphs (14B).](figures/fig5_tools.png)

**Public benchmarks:** all baselines score 96–99% on the full GraphArena and GraphQA test sets.

**gh3: a general harness without a graph library.** On the 10 unseen tasks, the bare no-library
harness is about as good as full NetworkX (71 vs 75% unseen small, 82 vs 81% unseen large).
Hand-written task recipes (`t1_s3`) give 99% on the 5 seen tasks but add only 6 points on unseen small
tasks; the optimizer's harness adds 15. Unseen NP-hard tasks stay hard for everyone (21–40%).

![Figure 6. gh3 on Qwen3-14B: seen tasks on 2000-node graphs, unseen tasks on small and large graphs, unseen NP-hard tasks (3 repeats).](figures/fig6_gh3.png)

**Other models: Gemma-4-12B.** The same harnesses lose 13–38 points on Gemma; hand-written rules
transfer worst; optimizing directly on Gemma gives 96% small / 94% medium / 84% large30 but no gain on
2000-node graphs (72%). The repeats run since Zarzees's report make three more rows multi-run:

| Harness on Gemma (runs) | small | medium | large30 | stress30 | unseen small | unseen NP-hard |
|---|---|---|---|---|---|---|
| hand-engineered rules `t1_s3` (2) | 63.0 | 67.0 | 61.7 | 61.2 | 67.9 | 18.4 |
| full NetworkX + scale-aware (3) | 70.9 | 72.2 | 66.1 | 65.0 | 63.8 | 31.1 |
| scale-aware without library (3) | 80.4 | 66.4 | 63.0 | 64.6 | 71.3 | 28.9 |

The added runs (rep 2–3) used the check helpers before the fix; Zarzees measured that the fix changes
Gemma results by about one problem.

![Figure 7. The same harnesses on Qwen3-14B and on Gemma-4-12B, 2000-node graphs.](figures/fig7_gemma.png)

### 6.3 Qwen3-32B: does a bigger model fix large graphs? (C4)
Same harnesses, same splits, 3 repeats, 5 tasks:

| Harness | small fresh (32B) | medium (32B) | large30 14B → 32B | stress30 14B → 32B |
|---|---|---|---|---|
| A | 82.2 | 85.1 | 84.0 → 87.3 | 77.6 → 75.6 |
| B | 84.7 | 84.2 | 78.9 → 76.2 | 74.7 → 71.3 |
| B v2 | 96.2 | 92.9 | 92.9 → 90.9 | 76.7 → **83.6** |
| RRSI (optimized on 14B, medium validation) | 92.4 | 86.2 | 95.8 → 85.3 | 89.6 → 72.7 |
| scale-aware, no check helpers | **99.6** | **99.3** | 99.6 → **93.6** | 98.1 → **93.3** |
| scale-aware, full | 97.6 | 87.1 | rerun pending | rerun pending |

![Figure A. Qwen3-14B vs Qwen3-32B on the same harnesses (large30 and stress30, 5 tasks, 3 repeats). *scale-aware without check helpers.](figures_all/figA_14b_vs_32b.png)

- **32B does not fix large graphs on its own:** with hand-written harnesses it is within −3 to +7
  points of 14B at 2000 nodes.
- **The scale-aware design carries over (93% at 2000 nodes)**, but harnesses tuned on one model lose
  some of their gain on the bigger one: the 14B-optimized RRSI harness drops 17 points.
- 32B's typical large-graph errors: cycles that do not close, and paths that miss the requested
  end points. With baseline A it under-uses the sandbox on small graphs (82% vs 93% for 14B).
- The full scale-aware row was run with the buggy check helpers (81% on both large splits) and is
  being rerun with the fix.

### 6.4 Picking the best harness on dev data only (C1)
The "scale-aware without check helpers" choice had first been made on test data. Checked on dev splits
only (val, val_medium, and a 500–1000-node dev split), 14B, 3 repeats:

| Variant | dev mean |
|---|---|
| without check helpers | 99.7 |
| full scale-aware | 99.2 (buggy helpers; rerun pending) |
| without "never return nothing" | 92.8 |
| without answer file | 86.0 |
| without size-aware rules | 72.4 |

The component ranking matches the test ranking (size-aware rules matter most). With the fixed helpers
the full harness reaches 100% on stress30 (§6.2), so the dev comparison is being rerun before we name
one "best" harness.

### 6.5 The 4B GEPA rerun (C2)
GEPA's earlier "0 accepted edits" on 4B was a bug. Rerun with the fixed code and the **same model as
Samin's study** (Qwen3-4B-Instruct-2507, critic Qwen2.5-7B), 10 rounds, small-graph validation:

| Harness (4B, 3 repeats) | small fresh | medium | large | stress |
|---|---|---|---|---|
| baseline A | 88.4 | 86.2 | 84.3 | 66.0 |
| GEPA from A (2 edits, val 92 → 96) | 84.4 | 85.6 | 80.3 | 66.7 |
| baseline B | 93.8 | 92.0 | 90.7 | 74.5 |
| GEPA from B (1 edit, val 96 → 98) | 91.8 | 90.7 | 85.7 | 68.7 |

GEPA now accepts edits that raise validation accuracy, but **held-out accuracy goes down on every
split**, most on the largest graphs: the same pattern as the RRSI overfitting probe. (Zarzees's
separate 4B GEPA rerun used `Qwen3-4B`, the thinking-mode checkpoint, which explains its 48% starting
score; this rerun is the one that compares with the other 4B rows.)

### 6.6 Cheap proxies for large-graph accuracy (C6, SkillLift)
Can we rank candidate harnesses for large graphs without running them on large graphs? 170 candidates
(every harness the 14B optimizers produced), labeled by accuracy on 50 new 500–994-node problems:

![Figure C. How well each cheap signal ranks 170 candidate harnesses by large-graph accuracy (Spearman ρ, 95% bootstrap interval).](figures_all/figC_proxies.png)

| Proxy | Spearman (all 170) | within full-NetworkX (131) | cost per candidate |
|---|---|---|---|
| 10 medium-graph problems | **0.57** | **0.31** | ~70k tokens (with 10 small) |
| static harness features | 0.45 | 0.01 | none |
| optimizer's own validation | 0.33 | 0.10 | already paid |
| LLM rubric, evolved (SkillLift-style) | 0.29 | −0.31 | ~0.8k tokens per judgment, plus rubric training |
| LLM rubric, zero-shot | 0.24 | −0.27 | ~0.8k tokens per judgment |
| 10 small-graph problems | 0.18 | 0.09 | (in the 70k above) |
| full large-graph test (the label) | 1 | 1 | 496k tokens |

- A few medium-graph problems are the best cheap signal, at 1/7 of the cost of the large test.
- The evolved rubric (4 group folds × 5 rounds, ~63 oracle labels per fold) did not beat the zero-shot
  rubric on held-out folds. The 14B judge rewards long, careful-sounding harnesses, which often do
  worse on large graphs. A stronger judge was not available.

### 6.7 Specialists, routers and decomposition (C7)
**Specialists** were made by running SkillOpt on one graph class (sparse, dense, max clique).
**Routers** pick one harness per problem from cheap features; they are fitted on dev splits and tested
on large30/stress30 (3 repeats).

| Router (14B) | large30 | stress30 |
|---|---|---|
| best single harness on dev (scale-aware, buggy helpers) | 98.9 | 93.1 |
| rule router with small-graph specialists | 90.2 | 25.4 |
| rule router with medium-validated specialists | 97.0 | 92.0 |
| **learned router** (best dev harness per task × graph class) | 98.7 | **97.6** |
| oracle (any harness right; upper bound, not a method) | 100 | 99.8 |

- Specialists validated on small graphs switched to a full adjacency-list view and score **0%** on
  2000-node graphs (the prompt does not fit). Validated on medium graphs, the sparse and dense
  optimizers accepted nothing, and the max-clique specialist accepted 3 edits and gets **93%** on
  2000-node max clique (baseline A: 37%; small-graph clique specialist: 0%).
- The learned router gains on 2000-node graphs by sending cycle detection away from the scale-aware
  harness. With the helper fix the scale-aware harness alone reaches 100% on stress30, so this gain
  will likely disappear; the router is being recomputed after the rerun.

**Decomposition without the ground truth** (disconnected120: each component solved by its own call,
answers combined by a fixed rule):

| Harness | task | global | per component |
|---|---|---|---|
| scale-aware | max clique | 91.1 | **100** |
| B v2 | max clique | 37.8 | 57.8 |
| both | max independent set / min vertex cover | 0 | 0–3 |

Decomposition helps when the per-component solver is reliable; MIS and MVC stay near 0 because each
component (80–100 nodes) is still NP-hard. The scale-aware row is being rerun with the fixed helpers.

### 6.8 Python vs C, with and without a graph library (C8)
Does NetworkX make the tasks trivial? 14B, harness B v2, 3 repeats:

| Language / library | small fresh | medium | large30 |
|---|---|---|---|
| Python + NetworkX | 99.3 | 96.2 | 96.5 |
| Python, no library | 79.6 | 72.2 | 71.5 |
| C, no library | 13.1 | 13.3 | 19.1 |
| C + small C graph library | rerun pending | | |

- Without a library, Python loses about 20–25 points. Without a library in C, 14B rarely produces a
  correct answer (13–19%). The two main failures: answers that name nodes that do not exist (an array
  index or a variable name instead of the real node id; 481 of 1,440 problems) and empty answers (342).
- The first C-with-library results (36–38%) are **not valid**: the C interface hid isolated nodes, the
  library counted non-existent ids as nodes, a harness rule contradicted the node-id rule, and the
  library had no function that returns the path or cycle these tasks ask for. All four are fixed
  (with tests, and checked against NetworkX on every test problem); the rerun is queued.

### 6.9 Writing programs instead of answering (HDA)
The model writes one C++ program per task from 5 examples; the program is run on graphs up to
10k–20k nodes with no LLM at test time.

![Figure B. HDA phase 1: test accuracy of the frozen programs, averaged over 10 tasks, 3 seeds and 5 sizes (up to 10k–20k nodes).](figures_all/figB_hda_models.png)

| Model | statement given | statement hidden |
|---|---|---|
| Qwen3-4B (Samin) | 96 | 57 |
| Qwen3-14B (C5) | 95 | 41 |
| gpt-oss-120b (C5) | **99** | **99** |

- **Correct programs scale:** given the statement, accuracy hardly changes from small to 10k–20k nodes.
- **Inferring the task is the hard part** for the Qwen models. With the statement hidden, 14B never
  solves connected components or diameter, and averages 8% on MST weight.
- **NP-hard tasks (phase 2), quality = value / best known:** gpt-oss-120b stays at 0.92–1.00 on max
  clique at every size, but max independent set falls to 0.18 at 2,000 nodes and 0.05 at 10k–20k, and
  its min vertex cover programs are infeasible from 2,000 nodes. 14B writes a feasible program in 2 of 3
  seeds for max clique, 1 of 3 for max independent set, and none for min vertex cover beyond medium graphs.
- **The compiler tool matters (4B, Samin):** without it, validation drops 0.754 → 0.613, failed
  submissions rise from 4 to 17 of 60, and prompt tokens fall 4.4×.
- **HDA prompt optimizers (4B, Samin):** GEPA, SkillOpt, Meta-Harness and EvoSkill accepted no edit
  with a 4B proposer; seed-to-seed noise (0.04–0.06) was larger than the 0.02 acceptance margin.

### 6.10 Optimization cost
| Study | Tokens per optimizer run | Wall time per run | Notes |
|---|---|---|---|
| 4B (10 rounds, 7B critic) | 0.5–4.0 M | 4–24 min (0.07–0.39 GPU-h) | `experiments/final/E9_costs/` |
| 14B (10 rounds, self-critic) | 0.5–12.9 M | 9–54 min | `results/qwen3-14b/harness_study/E3_optimizers/` |
| HDA final grid (4B) | – | 0.9 GPU-h | plus 0.2 GPU-h shared baseline |
| Proxy labels (C6) | 496k per candidate | – | the expensive part of any "test on large graphs" step |

A full large-graph check of one candidate costs about as much as a tenth of an optimizer run; ten
medium-graph problems cost 1/7 of that and give the best ranking signal (§6.6).

### 6.11 Where it fails: graph characteristics (4B vs 14B, all harnesses)
| | 4B | 14B |
|---|---|---|
| 4–50 nodes | 93.2 | 96.7 |
| 100–300 nodes | 90.8 | 92.4 |
| 500–1000 nodes | 86.8 | 88.6 |
| 2000 nodes | 71.6 | 65.3 |
| trees | 83.7 | 96.5 |
| Barabási–Albert (hubs) | 84.3 | 83.7 |
| very sparse (density < .01) | 82.7 | 83.9 |

Size is the main driver: a logistic regression gives an odds ratio of 0.60 per unit of log(nodes),
and the 14B model loses *more* per size step than 4B. Max clique is the hardest task at scale (14B
baseline B: 13% at 2000 nodes). Full tables: `analysis/compare_4b_14b/SUMMARY.md` §6.

## 7. Instructor feedback: where each point is answered

| Feedback | Where | Status |
|---|---|---|
| ~5% of the proposal detected as AI-generated | `report/REPORT_SCAFFOLD.md` (structure only, no prose); AI-DRAFT markers in `report/` | **Team writes all report text** |
| Proposal too brief; Sections 1–5 need 3+ pages | Scaffold gives a page budget of ~4.5 pages for Sections 1–5 and the exhibit list | Team |
| Proxies for large-graph generalization (SkillLift) | §6.6 (170 candidates, zero-shot and evolved rubric, cheap rollouts, features) | Done |
| Python/NetworkX may trivialize the tasks | Tool ladder (§6.1, §6.2), gh3 unseen tasks (§6.2), Python vs C × library (§6.8), HDA (§6.9) | Done (C-with-library rerun queued) |
| Performance by graph characteristics | §6.11 and per-task tables | Done |
| GEPA / SkillOpt / EvoSkill baselines | §6.1, §6.2, §6.5 (GEPA bug fixed and rerun on 4B and 14B) | Done |
| Report optimization costs | §6.10 | Done |
| Specialized harnesses + agentic router; per-subgraph harness | §6.7 | Done (scale-aware rows being rerun) |
| RRSI for overfitting | RRSI-lite on 4B and 14B; overfitting probe (§6.1); GEPA val↑ test↓ (§6.5); specialists (§6.7) | Done |
| `GraphQA~\cite{...}` spacing | Fixed in `report/hda_paper.tex` (4 places); 0 violations elsewhere | Done |

## 8. Things to be careful about

- **Check-helper bugs (fixed by Zarzees, Nov 29).** The helpers said `"ok: ..."` while the model
  tested `== "VALID"`, and `check_clique` crashed on `nx.max_weight_clique` output. Every run with the
  full scale-aware harness before the fix is too low. Already rerun: the 14B ablation on small and
  stress30 (§6.2). Being rerun: 14B scale-aware on dev splits and large30 (C1, router), decomposition
  (C7), and 32B (C4). Not affected: A, B, v2, the no-check-helpers variant, specialists, proxies.
- **The 4B "GEPA accepted 0 edits" result is a bug, not a finding.** Use §6.5.
- **The 4B "decomposition + repair 12/12" used the exact solution** to repair components; do not
  report it. §6.7 has the oracle-free version.
- **disconnected120 node ids are contiguous per component**, so numeric ranges hint at components.
- **The first C results (4B pilot 12%, first 14B C cells) came from a broken C interface** (§6.8).
- **The data has 5 tasks, not the 6 in the proposal.** Reachability exists only in the `*30` splits.
- **The original stress split has only 10 problems per task**; use the `*30` splits for large-graph claims.
- **Many optimizer runs and all leave-one-rule-out ablations are single runs**; they are marked.
- **GraphQA is scored more strictly than in its paper:** a "yes" needs a valid path or cycle.
- **The 4B per-problem results were not saved for every run**, so some 4B comparisons have no paired test.
- **The report text in `report/` is marked AI-DRAFT** and must be rewritten by the team.

Full list with file paths: `analysis/CONSISTENCY_FIXES.md`.

## 9. What is still running (stage map)

| Stage | What | Status |
|---|---|---|
| C0 | merge branches, environment, data | Done |
| C1 | best harness chosen on dev only | Done for all variants except full scale-aware; **rerun queued** (fixed helpers) |
| C2 | 4B GEPA rerun | Done |
| C3 | Gemma repeats | Mostly done; 1 running, 4 queued |
| C4 | Qwen3-32B | Done except full scale-aware; **rerun queued** |
| C5 | HDA with 14B and gpt-oss-120b | Done |
| C6 | cheap proxies (SkillLift) | Done |
| C7 | specialists, router, decomposition | Done; scale-aware rows **rerun queued** |
| C8 | Python vs C × library | Python and C-without-library done; C-with-library **rerun queued** |
| C9 | combined tables and figures | This report; updated when the reruns land |
| C10–C11 | consistency fixes, citation spacing | Done |
| C13 | final-report scaffold | Done; prose is the team's |

The queued reruns are on Falcon's preemptable A30 queue (expected start ~08:00–11:00 Nov 30, done
by ~13:00 if not preempted). The Gemma jobs finish by ~11:00 Nov 30.

## 10. Dec 1 talk and the plan to Dec 11

**Suggested talk outline (about 10 slides):**
1. The question and what a harness is (Figure 1).
2. Data and models: random graphs up to 2000 nodes (programs: 20k), exact answers; Qwen3 4B/14B/32B, Gemma, gpt-oss.
3. A bigger model is not the fix: 4B → 14B (Figure 2) → 32B (Figure A).
4. The failures are the harness's fault; the scale-aware fix (Figure 3).
5. Optimizers need to see hard cases: small validation overfits (4B GEPA, probe), medium validation works (Figure 4).
6. Cheap proxies: what predicts large-graph accuracy (Figure C).
7. Specialists, routers and decomposition (§6.7).
8. Does the library trivialize it? tool ladder, unseen tasks, Python vs C (Figures 5–6, §6.8).
9. Harnesses are model-specific (Figure 7); program writing scales when the program is right (Figure B).
10. Lessons, caveats and next steps.

**To finish by Dec 11:**
- Fold in the reruns (C1, C4, C7, C8) and finalize which harness is "best".
- Decide the paper's main story. Suggested: "tuned on small graphs vs large graphs" as the main line
  (4B → 14B → 32B, scale-aware harness, medium-graph validation, proxies), with gh3 and HDA as extensions.
- Write the report text (team), following `report/REPORT_SCAFFOLD.md`.
- Decide whether to push `bk/integration` to GitHub as the combined branch.

## 11. Glossary

| Term | Meaning |
|---|---|
| harness | everything around the frozen model: prompt, rules, tools, limits, answer reading |
| actor / critic | the model that solves problems / the model that proposes harness edits |
| validation set | problems used to decide whether to keep an edit; never used for the final numbers |
| dev splits | val, val_medium and gh3_dev_large: data allowed for choosing harnesses |
| seen / unseen tasks | tasks used during development / tasks only used for the final test (gh3) |
| stress30 | the 2000-node test split with 30 problems per task |
| scale-aware harness | answer file, size-aware rules, "never return nothing" and check helpers |
| check helpers | sandbox functions that test whether an answer is valid (not whether it is optimal) |
| proxy | a cheap signal used to rank harnesses instead of a full large-graph test |
| specialist | a harness optimized on one graph class (sparse, dense, max clique) |
| router | picks one harness per problem from cheap features (task, graph class) |
| decomposition | solving each connected component separately and combining the answers |
| HDA | harness-developing agent: the model writes a program, which is then run without the LLM |
| given / hidden | HDA conditions: task statement shown / task inferred from 5 examples |

## 12. Where to find things

| What | Where |
|---|---|
| 4B results (Samin) | `experiments/final/RESULTS_INDEX.md` |
| HDA (4B) and HDA paper | `experiments/hda/`, `hda_pipeline/`, `report/hda_paper.tex` |
| 14B, gh3, Gemma (Zarzees) | `results/qwen3-14b/`, `results/gemma-4-12b/`, `analysis/progress_report.md` |
| 4B vs 14B comparison | `analysis/compare_4b_14b/SUMMARY.md` |
| 32B | `results/qwen3-32b/RESULTS.md` |
| HDA across models | `analysis/C5_HDA_MODELS.md` |
| proxies | `results/qwen3-14b/harness_study/E20_proxy/results.md` |
| specialists, router, decomposition | `results/qwen3-14b/harness_study/E21_router/RESULTS.md` |
| best harness on dev | `results/qwen3-14b/harness_study/E19_scale_dev/RESULTS.md` |
| 4B GEPA rerun | `experiments/final/E3_optimizers_gepafix/RESULTS.md` |
| Python vs C | `results/qwen3-14b/harness_study/E22_lang_lib/` |
| known problems and fixes | `analysis/CONSISTENCY_FIXES.md` |
| final-report outline | `report/REPORT_SCAFFOLD.md` |
| figures for this report | `analysis/figures/` (Zarzees), `analysis/figures_all/` (new), `analysis/scripts/make_all_report_figures.py` |
