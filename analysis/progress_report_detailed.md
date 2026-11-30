# Detailed progress report: Harness Optimization for Graph Reasoning

*CS 5624 project. Status as of 2026-11-30, for the Dec 1 presentation (final deadline Dec 11).
Team: Zarzees, Samin, Bikash. Everything here is on branch `zarzees/experiments`.*

*This is the detailed, self-contained version of the progress report. It has every number we
plan to show, the exact text of the harnesses, per-task results, and a slide-by-slide guide
(Appendix D) for building the 12-slide presentation. Appendix E has instructions for an AI
assistant that edits the slides from this document.*

## At a glance

**Question.** An LLM agent solves graph problems by writing code. If we tune the
instructions and tools around the model (its *harness*) on small graphs, does the
tuned harness still work on large graphs (up to 2,000 nodes)?

**Main findings so far:**

1. **A bigger model is not the fix.** Qwen3-4B, 14B and 32B all score 95–100% on
   small graphs with a good hand-written harness and drop to 63–84% on 2,000-node
   graphs.
2. **Most large-graph failures come from the harness.** A harness that is aware of
   graph size (our *scale-aware* harness, S) takes Qwen3-14B to **100%** on
   2,000-node graphs, with the same step and time budget.
3. **Optimizers only help at scale if they validate on bigger graphs.** Validated
   on small graphs, they change almost nothing, or they overfit: validation goes
   up while test accuracy on large graphs goes down. Validated on medium graphs
   (100–300 nodes), all three optimizers we tried raise 2,000-node accuracy from
   78% to 88–90%.
4. **Small-graph scores are a poor guide for large graphs.** Across 170 candidate
   harnesses, the optimizer's own validation score barely predicts large-graph
   accuracy (rank correlation 0.33). Ten medium-graph problems predict it better
   (0.57) at 1/7 of the cost of a large-graph test.
5. **The graph library is not the whole story.** On 10 tasks we never developed
   for, a harness without a graph library does as well as one with NetworkX.
6. **Harnesses are model-specific.** The same harnesses lose 17–38 points on
   Gemma-4-12B. Optimizing on Gemma itself recovers most of the gap on small and
   medium graphs.
7. **Writing one program per task scales, if the program is right.** Programs
   written from a task statement stay at 95–99% accuracy up to 20,000 nodes.

## 1. The problem

An LLM can answer questions such as "what is the shortest path from node 3 to
node 7?" on small graphs. Real graphs are large. We study two questions:

- **Scale:** does an LLM agent that works on small graphs keep working on large
  ones?
- **Tuning:** harness tuning is cheap (no training) but is usually done on small,
  cheap examples. Does that tuning carry over to large inputs, or does it fail
  quietly?

**Harness** = everything around the frozen model: the system prompt, the rules,
the tools (a Python sandbox, with or without the NetworkX graph library), the step
and time limits, and how the final answer is read. The model weights never change.

![Figure 1. How one problem is solved. The harness gives the model the question and a short graph summary (not the edge list). The model writes Python code that runs on the graph in a sandbox with no internet, reads the output, and repeats for up to 8 steps. The final answer is checked against an exact solver.](figures/fig1_agent_loop.png)

## 2. Method

### 2.1 Data

**Graphs.** We generate every problem ourselves (`src/graphharness/generators.py`):

1. Draw a random graph from a standard family: Erdős–Rényi (random edges),
   Barabási–Albert (a few hub nodes) or Watts–Strogatz (small-world), plus trees
   and special shapes where a task needs them.
2. Relabel nodes with random integers and shuffle the edges, so node ids carry no
   hint.
3. Compute the exact answer with NetworkX (exact branch-and-bound for max clique).
4. Fix all seeds and check every split against a sha256 manifest. Newer splits
   share no graph (even up to isomorphism) with older ones.

**Tasks.** Five main tasks: shortest path, connected components, cycle detection,
diameter and maximum clique (NP-hard). The newer `*30` splits also include
reachability. Numbers marked "5 tasks" leave it out so that splits compare.

**Splits.** Optimizers only see train and validation data. Test splits are only
used for final numbers.

| Split | Nodes per graph | Problems | Role |
|---|---|---|---|
| train | 4–50 | 300 | optimizer: find failures |
| val (small) | 4–50 | 150 | optimizer: accept or reject an edit |
| val_medium | 100–300 | 100 | optimizer: the "medium validation" setting |
| test small | 4–50 | 150 | test |
| test medium | 100–300 | 150 | test |
| test large / **large30** | 500–1,000 | 100 / 180 | test |
| test stress / **stress30** | 2,000 | 50 / 180 | test |

`large30` and `stress30` have 30 problems per task. They replaced the first large
and stress splits (10–20 per task), which were too small to be reliable. **Large-graph
claims in this report use stress30 unless noted.**

**Other data.**
- **Unseen tasks (gh3 study):** 10 tasks never used during development, used only
  for testing: reachability, common neighbors, triangle count, node degree, edge
  existence, edge count, disconnected nodes, and three NP-hard ones (max
  independent set, min vertex cover, Hamiltonian path). Graphs from 4 to 1,000 nodes.
- **Program-writing data (HDA):** 10 polynomial tasks plus 3 NP-hard ones, 5
  examples each, tested on graphs up to 10,000–20,000 nodes.
- **Public benchmarks:** GraphArena (easy 1,000, hard 998) and GraphQA (1,500),
  full test sets. Their graphs have at most 50 nodes.

### 2.2 Models

| Model | Role |
|---|---|
| Qwen3-4B-Instruct-2507 | actor (first study); critic is Qwen2.5-7B-Instruct |
| **Qwen3-14B** | actor and critic (main study) |
| Qwen3-32B | actor (does a bigger model help?) |
| Gemma-4-12B-it | actor and critic (does a harness transfer to another model?) |
| gpt-oss-120b | actor for program writing only |

All models are open-weight and run locally with vLLM on Virginia Tech's ARC
cluster. Temperature 0, 32k-token context, Qwen "thinking" mode off unless noted.

### 2.3 The harnesses we compare

Every harness uses the agent loop of Figure 1 with 8 steps and a 30-second tool
time limit. They differ only in prompt, rules and tools:

| Name | What it is |
|---|---|
| **A, minimal** | one-sentence prompt, NetworkX available, no rules |
| **B, expert rules** | A plus 7 hand-written rules: use exact library routines, check the answer, keep output short, etc. Includes "on large graphs, use a heuristic for max clique" |
| **B v2** | B plus 7 more task-specific rules (components, diameter, printing, node ids) |
| **S, scale-aware** | our fix for large graphs (§3.2): answers saved to a file, size-aware rules, a "never return nothing" fallback, and answer-check helpers ("S" for scale-aware) |
| **no-library variants** | the same harness with NetworkX blocked, so the model must write the algorithms in plain Python |
| **optimized harnesses** | the output of an optimizer, named *optimizer (start harness, validation set)*, e.g. *SkillOpt (A, medium val)* |

A, B and B v2 were written by hand before we looked at large graphs. S was
written after studying the large-graph failures.

The exact text of each harness is in Appendix C. In short: B's rules are generic good
practice, B v2 adds task-specific tips, and S replaces four B v2 rules that break on big
graphs with fast recipes for each task.

### 2.4 Optimizers

An optimizer runs 10 rounds. In each round a *critic* model reads failures on
train problems and proposes a harness edit. **An edit is kept only if accuracy on
the validation set goes up.** All five optimizers are our own lightweight
implementations of the published ideas and share one evaluation loop:

| Optimizer | What the critic may change |
|---|---|
| SkillOpt | the system prompt and the rule list |
| GEPA | the system prompt only (2 candidates per round, keep the best) |
| RRSI | the rules only, one edit per round; kept only if neither half of validation drops by more than 5 points |
| Meta-Harness | also Python helper code that runs in the sandbox |
| EvoSkill | a growing library of "skills" (trigger + instruction + optional code) |

We run each optimizer in two settings that differ only in the validation set:
**small val** (4–50 nodes) and **medium val** (100–300 nodes). Neither one ever
sees a test graph.

### 2.5 How we measure

- **Accuracy** = % of problems answered exactly right. Paths, cycles and cliques
  must be valid *and* optimal.
- **Mean of 3 repeats** of the test run unless marked "single run". Optimizer
  searches themselves are one run (one seed) each.
- Harness choices are made on train and validation data only.
- Model-written code runs in a sandbox with no internet, and every test graph is
  freshly generated, so answers cannot be looked up or memorized.

## 3. Results

### 3.1 Does a bigger model fix large graphs? No.

**4B vs 14B** (first test splits; the stress split here has 10 problems per task):

| Harness | 4B small | 4B stress | 14B small | 14B stress |
|---|---|---|---|---|
| A | 89.3 | 66.0 | 92.9 | 66.7 |
| B | 94.4 | 74.5 | 97.6 | 63.3 |
| B v2 | 95.8 | 73.3 | **99.8** | 66.0 |

All four test sizes (Qwen3 4B → 14B, 3 repeats):

| Harness | small | medium | large | stress (2,000) |
|---|---|---|---|---|
| A | 89.3 → 92.9 | 86.2 → 88.2 | 84.3 → 87.7 | 66.0 → 66.7 |
| B | 94.4 → 97.6 | 92.0 → 94.2 | 90.7 → 82.0 | 74.5 → 63.3 |
| B v2 | 95.8 → 99.8 | 90.7 → 94.7 | 85.3 → 96.0 | 73.3 → 66.0 |

14B is significantly better on small graphs for B and B v2 (paired McNemar test, p < 0.05),
but B gets significantly *worse* on large and stress graphs (−8.7 and −11.2 points), mostly on
max clique, the task where B's "use a heuristic on large graphs" rule applies.

![Figure 2. Accuracy by graph size for harness B v2, Qwen3-4B vs Qwen3-14B, 3 repeats. Both models fall at 2,000 nodes.](figures/fig2_size.png)

**14B vs 32B** (large30 and stress30, 5 tasks):

| Harness | large30 14B → 32B | stress30 14B → 32B |
|---|---|---|
| A | 84.0 → 87.3 | 77.6 → 75.6 |
| B | 78.9 → 76.2 | 74.7 → 71.3 |
| B v2 | 92.9 → 90.9 | 76.7 → 83.6 |
| S, scale-aware (without check helpers) | 99.6 → 93.6 | 98.1 → 93.3 |

![Figure 3. Qwen3-14B vs Qwen3-32B with the same harnesses (5 tasks, 3 repeats). *S without check helpers.](figures_all/figA_14b_vs_32b.png)

- 14B is better than 4B on small graphs, but not at 2,000 nodes.
- 32B is within −3 to +7 points of 14B at 2,000 nodes with the hand-written
  harnesses. The harness matters more than the model size.

- On small and medium graphs 32B scores 82–96% with A, B and B v2, and 99.6% / 99.3%
  with S (without check helpers).
- 32B's typical large-graph errors: cycles that do not close, and paths that miss the
  requested end points. With A it uses the sandbox less on small graphs (82% vs 93% for 14B).

### 3.2 Why large graphs fail, and the scale-aware fix

Exact answers take under a second even on 2,000-node graphs, so the problems are
not computationally hard. Reading the failed transcripts showed three
harness-related causes:

1. **Re-typing long answers.** The model copied 200–500-node paths into its reply
   and ran out of output length.
2. **A rule that backfired.** B's rule "use a heuristic on large graphs" made the
   model return small, non-maximum cliques.
3. **Slow code.** Diameter code compared all pairs of nodes and timed out.

**Harness S (scale-aware)** addresses these with the same 8 steps and time limit:
- **answer file:** the answer is saved to a file and read from there, so nothing is re-typed;
- **size-aware rules:** fast methods for big graphs, exact search for max clique;
- **"never return nothing":** if time runs out, return the best answer found so far;
- **check helpers:** sandbox functions that test whether an answer is valid.

**Ablation** (remove one part at a time; 14B, stress30, 5 tasks, 3 repeats):

| Harness (14B) | stress30 |
|---|---|
| B v2 (best hand-written) | 76.7 |
| **S, scale-aware** | **100.0** |
| S without size-aware rules | 68.2 |
| S without answer file | 97.6 |
| S without "never return nothing" | 99.8 |
| S without check helpers | 98.1 (6 runs) |

![Figure 4. Scale-aware harness S and its ablation on 2,000-node graphs (14B, stress30). Removing the size-aware rules is the only change that hurts a lot.](figures/fig3_ablation.png)

- **The size-aware rules do almost all of the work** (100 → 68 without them).
  The other parts add 0–2 points each.
- **The result holds when the harness is chosen without test data.** On
  development splits only (validation plus a separate 500–1,000-node dev split),
  the ranking of the parts is the same: without size-aware rules 72.4, without
  answer file 86.0, without "never return nothing" 92.8, without check helpers 99.7.
- S also reaches 100% on all 6 tasks of stress30 and 99.8% on small graphs, so it
  does not trade small-graph accuracy for large-graph accuracy.
- **S relies on NetworkX.** Its size-aware rules are short recipes for the 5 tasks
  that call fast NetworkX routines (for example `nx.k_core` before exact max-clique
  search). With NetworkX blocked, only the general rule "use scalable algorithms,
  print summaries" can remain, and S scores just **56%** on stress30. On unseen
  tasks, where its recipes do not apply, full NetworkX + S is no better than the
  no-library start (§3.6).

**Per task** (14B, stress30, 3 repeats, accuracy %; tokens = mean tokens per problem):

| Harness | shortest path | components | cycle | diameter | max clique | 5-task mean | tokens |
|---|---|---|---|---|---|---|---|
| A | 93 | 100 | 92 | 73 | 29 | 77.6 | 7.1k |
| B | 93 | 100 | 88 | 64 | 28 | 74.7 | 6.9k |
| B v2 | 93 | 93 | 89 | 62 | 46 | 76.7 | 8.4k |
| **S** | **100** | **100** | **100** | **100** | **100** | **100.0** | **5.7k** |
| S without size-aware rules | 100 | 100 | 67 | 48 | 27 | 68.2 | 9.3k |
| S without answer file | 99 | 97 | 97 | 97 | 99 | 97.6 | 10.3k |

- **Max clique and diameter are where the hand-written harnesses fail** at 2,000 nodes. These
  are exactly the two tasks the size-aware recipes fix (k-core pruning before exact clique
  search; a two-BFS diameter instead of all-pairs distances).
- **S is also cheaper:** 5.7k tokens per problem vs 8.4k for B v2. Without the answer file,
  token use almost doubles (10.3k), because long answers are typed out.

### 3.3 Do optimizers tuned on small graphs carry over? Only with medium validation.

**Small validation: little change, or overfitting.**
- On 14B, validation is already 94–97%, so SkillOpt, GEPA, RRSI and Meta-Harness
  accept only 0–2 edits each.
- **4B GEPA** (Qwen3-4B, after fixing a bug that had made it reject everything;
  small = the fresh small test split):

  | Harness (4B) | val | small | medium | large | stress |
  |---|---|---|---|---|---|
  | A | 92 | 88.4 | 86.2 | 84.3 | 66.0 |
  | GEPA (A, small val), 2 edits | 96 | 84.4 | 85.6 | 80.3 | 66.7 |
  | B | 96 | 93.8 | 92.0 | 90.7 | 74.5 |
  | GEPA (B, small val), 1 edit | 98 | 91.8 | 90.7 | 85.7 | 68.7 |

  **Validation goes up, test accuracy goes down**, most on the largest graphs.
- A probe on 4B with a 10-problem acceptance set shows the same thing: validation
  92.7 → 98.7%, large-graph accuracy 95.0 → 90.0%.
- **An extreme case:** SkillOpt, started from the no-library harness, switched the
  prompt to show the full edge list. That helped on small graphs and gave 0% on
  every 2,000-node graph, because the prompt no longer fit in the context.

**Medium validation: real gains at 2,000 nodes** (14B, start harness A, test on stress30, 5 tasks):

| Harness (14B) | edits accepted | stress30 | max clique on stress30 |
|---|---|---|---|
| A (start) | – | 77.6 | 29 |
| SkillOpt (A, medium val) | 1 of 10 | **90.4** | 94 |
| GEPA (A, medium val) | 3 of 10 | 88.0 | 94 |
| RRSI (A, medium val) | 4 of 10 | 89.6 | 92 |

![Figure 5. Accuracy on 2,000-node graphs after optimizing with medium validation (14B, start harness A, 3 test repeats).](figures/fig4_optimizers.png)

- All three gain 10–13 points, mostly on max clique (29 → 92–94%).
- No optimizer clearly beats the others. Each is a single optimizer run.
- Hand-written S (100%) is still better than any optimized harness.

**Per task** (14B, stress30, 3 repeats, accuracy %):

| Harness | shortest path | components | cycle | diameter | max clique |
|---|---|---|---|---|---|
| A (start) | 93 | 100 | 92 | 73 | 29 |
| SkillOpt (A, medium val) | 93 | 100 | 96 | 69 | 94 |
| GEPA (A, medium val) | 93 | 100 | 79 | 73 | 94 |
| RRSI (A, medium val) | 88 | 100 | 96 | 72 | 92 |

**What the optimizers actually changed** (excerpts of the accepted edits):
- *SkillOpt* rewrote the prompt to "apply general graph algorithms and verification principles"
  and added two rules: "For maximum clique, use efficient algorithms and verify that every pair
  in the proposed clique is connected" and a diameter rule.
- *RRSI* added four rules, three about max clique ("ensure the solution includes all nodes in
  the clique, not just a subset"; "verify every pair is connected"; "if incomplete, use a more
  exhaustive algorithm").
- *GEPA* rewrote the system prompt into a longer list of per-task checks ("when finding a
  maximum clique, confirm that your answer is the largest possible set...").

All three found the same weakness (max clique), which medium graphs are big enough to show.
None improved diameter at 2,000 nodes (69–73%), likely because on medium graphs the slow
all-pairs method still finishes in time.

**Optimized harnesses are model-specific too.** RRSI (A, medium val), optimized on
14B, drops from 89.6 to 72.7 on stress30 when run on 32B.

### 3.4 Can we predict large-graph accuracy cheaply?

Testing every candidate on large graphs is expensive. We took 170 candidate
harnesses (everything the 14B optimizers produced) and measured how well cheap
signals rank them by accuracy on 50 new 500–1,000-node problems:

| Cheap signal | rank correlation with large-graph accuracy | cost per candidate |
|---|---|---|
| 10 medium-graph problems | **0.57** | ~70k tokens (with 10 small) |
| static harness features (length, rules, tools) | 0.45 | none |
| the optimizer's own validation score | 0.33 | already paid |
| LLM judge with a learned rubric | 0.29 | ~0.8k tokens per judgment, plus training |
| LLM judge, zero-shot rubric | 0.24 | ~0.8k tokens per judgment |
| 10 small-graph problems | 0.18 | (included above) |
| full large-graph test (the target) | 1 | ~496k tokens |

![Figure 6. How well each cheap signal ranks 170 candidate harnesses by large-graph accuracy (Spearman correlation, 95% bootstrap interval).](figures_all/figC_proxies.png)

- **A few medium-graph problems are the best cheap signal,** at 1/7 of the cost
  of a full large-graph test. This matches §3.3: validate on medium graphs.
- The LLM judge (Qwen3-14B) prefers long, careful-sounding harnesses, which often
  do worse on large graphs.

**How this was measured.** Each of the 170 candidates was run once on 50 new problems with
500–994 nodes (10 per task, no overlap with any test split); that accuracy is the target.
Each cheap signal gives a score per candidate; we report the Spearman rank correlation with
the target, with 95% bootstrap intervals. Within the 131 candidates that all use full
NetworkX (so they differ only in prompt and rules), every signal is weaker: medium problems
0.31, the optimizer's validation score 0.10, small problems 0.09, static features 0.01, and
both LLM-judge rubrics are negative (−0.27 and −0.31). The learned rubric was trained
SkillLift-style (4 folds × 5 rounds, about 63 labeled candidates per fold) and did not beat
the zero-shot rubric on held-out folds.

### 3.5 Specialists, routing and decomposition

**Specialists** are harnesses optimized (SkillOpt) on one graph class: sparse,
dense, or max clique. **A router** picks one harness per problem from cheap
features (task and graph class). 14B, 3 repeats, stress30 (6 tasks):

| Approach | stress30 |
|---|---|
| A | 80.6 |
| rule router over small-val specialists | 25.4 |
| rule router over medium-val specialists | 92.0 |
| learned router (best harness per task × class on dev data) | 97.6 |
| **S, scale-aware (single harness)** | **100.0** |

- **Specialists tuned on small graphs break at scale:** the dense and max-clique
  specialists switched to a full edge list and score **0%** on 2,000-node graphs.
- **Tuned on medium graphs**, the max-clique specialist gets **93%** on 2,000-node
  max clique (A: 37%).
- **The router helped against an older version of S** (93.1 → 97.6), but the final
  S alone reaches 100%, so for these tasks one good harness is enough.

Full router table (14B, 3 repeats; "older S" = before the check-helper fix):

| Approach | large30 | stress30 |
|---|---|---|
| A | 86.7 | 80.6 |
| best single harness on dev (older S) | 98.9 | 93.1 |
| rule router over small-val specialists | 90.2 | 25.4 |
| rule router over medium-val specialists | 97.0 | 92.0 |
| learned router | 98.7 | 97.6 |
| oracle (any harness right; upper bound) | 100 | 99.8 |
| **S, fixed (single harness)** | – | **100.0** |

The learned router sends each (task, graph class) pair to the harness that was best on dev
data: A for most tasks, S for max clique and for diameter on sparse graphs.

**Decomposition** (solve each connected component separately, then combine;
graphs with 5–20 components, 400–2,000 nodes):
- Max clique: B v2 goes 38 → 58%, and S (older version) goes 91 → **100%**.
- Max independent set and min vertex cover stay near 0%, because each component
  (80–100 nodes) is still NP-hard for the model.

| Harness | task | whole graph | per component |
|---|---|---|---|
| S (older version) | max clique | 91.1 | **100** |
| B v2 | max clique | 37.8 | 57.8 |
| both | max independent set / min vertex cover | 0 | 0–3 |

The per-component answers are combined by a fixed rule, and no exact solution is used anywhere.

### 3.6 Does the graph library make the tasks trivial?

**Tool ladder** (14B, small graphs, harness A):

| Tools | Accuracy |
|---|---|
| no tools (answer from text) | 38 |
| Python, NetworkX blocked | 77 |
| NetworkX with its solver functions blocked | 72 |
| full NetworkX | 93 |

![Figure 7. Tool ladder on small graphs (14B). Writing code is the big step (38 → 77); the library adds the rest.](figures/fig5_tools.png)

- Without tools, accuracy collapses as graphs grow (8% on medium graphs).
- **Python vs the C language** (14B, harness B v2; the model writes its code in C): Python with NetworkX 99/96/97% (small,
  medium, large30); Python without a library 80/72/72%; C without a library
  13/13/19%. In C the model mostly returns array indices instead of real node ids,
  or empty answers.

Tool ladder by graph size (14B, harness A, 3 repeats, %):

| Tools | small | medium | large | stress |
|---|---|---|---|---|
| no tools | 38 | 8 | 8 | – |
| NetworkX with solver functions blocked | 72 | 64 | 59 | 48 |
| Python, NetworkX blocked | 77 | 75 | 71 | 61 |
| full NetworkX | 93 | 88 | 80 | – |

"Solvers blocked" keeps the NetworkX graph object but removes its algorithm functions. It
scores below plain Python at every size.

Python vs the C language (14B, harness B v2, 3 repeats, %):

| Language / library | small | medium | large30 |
|---|---|---|---|
| Python + NetworkX | 99.3 | 96.2 | 96.5 |
| Python, no library | 79.6 | 72.2 | 71.5 |
| C, no library | 13.1 | 13.3 | 19.1 |

In C, 481 of 1,440 answers named nodes that do not exist (an array index or variable instead
of the real node id) and 342 were empty.

**Unseen tasks** (gh3 study, 14B, all without NetworkX unless noted). Harnesses:
- **no-library start:** harness A with NetworkX blocked;
- **hand-written recipes:** step-by-step solutions for the 5 main tasks;
- **SkillOpt output:** SkillOpt started from the no-library harness;
- **full NetworkX + S:** for reference.

| Harness | main tasks, small | main tasks, stress30 | unseen, small | unseen, large | unseen NP-hard |
|---|---|---|---|---|---|
| no-library start | 78 | 71 | 71 | 82 | 24 |
| hand-written recipes | 99 | **99** | 77 | **90** | 21 |
| SkillOpt output | 98 | 89 | **86** | 86 | 35 |
| thinking mode on (single run) | 95 | 89 | 85 | 89 | **40** |
| *reference:* full NetworkX + S | 100 | 100 | 75 | 81 | 32 |

![Figure 8. Main tasks on 2,000-node graphs, unseen tasks on small and large graphs, and unseen NP-hard tasks (14B, 3 repeats).](figures/fig6_gh3.png)

- **On unseen tasks the library does not help:** the no-library start matches full
  NetworkX (71 vs 75 small, 82 vs 81 large). The model writes the algorithms itself.
- **Recipes help mainly where they were written:** 99% on the main tasks, only +6
  on unseen small tasks. The optimizer's harness adds +15 there.
- **Unseen NP-hard tasks stay hard for every harness** (21–40%).

### 3.7 Do harnesses transfer to another model? Only partly.

Harnesses built on Qwen3-14B, run unchanged on **Gemma-4-12B-it** (2–3 repeats):

| Harness (built on Qwen3-14B) | Qwen small | Gemma small | Qwen stress30 | Gemma stress30 |
|---|---|---|---|---|
| no-library start | 78 | 50 | 71 | 54 |
| hand-written recipes | 99 | 63 | 99 | 61 |
| SkillOpt output | 98 | 79 | 89 | **72** |
| full NetworkX + S | 100 | 71 | 100 | 65 |

![Figure 9. The same harnesses on Qwen3-14B (where they were built) and on Gemma-4-12B, 2,000-node graphs.](figures/fig7_gemma.png)

- Gemma is **17–38 points below Qwen** with the same harness.
- **Hand-written recipes transfer worst** (99 → 61 at 2,000 nodes); the
  optimizer's harness transfers best (72).
- **Optimizing on Gemma itself** (SkillOpt, Gemma as actor and critic) raises
  Gemma to 96% small and 94% medium (+18 and +11 over the Qwen-tuned harness), but
  not at 2,000 nodes (72%, a tie). It is also worse on unseen NP-hard tasks (24 vs
  42%). Its validation graphs were small to medium, the same pattern as §3.3.

Full Gemma optimization results (Gemma-4-12B, 3 repeats, %):

| Harness, run on Gemma | small | medium | large30 | stress30 | unseen small | unseen medium | unseen large | unseen NP-hard |
|---|---|---|---|---|---|---|---|---|
| no-library start | 50 | 59 | 56 | 54 | 61 | 76 | 71 | 16 |
| SkillOpt output, tuned on Qwen | 79 | 82 | 79 | **72** | 71 | 79 | 79 | **42** |
| SkillOpt, **tuned on Gemma** | **96** | **94** | **84** | **72** | **78** | **81** | **80** | 24 |

The Gemma-tuned harness was picked from 2 optimizer seeds on validation only (98% vs 76%).
It changed only the rules; NetworkX stayed blocked.

**Thinking mode.** In program writing, Gemma with thinking on used 10–60× more output tokens
and wrote *worse* programs (50–60% vs 100% with thinking off). Qwen3-14B: 90–100% on vs 100% off.

### 3.8 Writing programs instead of answering (HDA)

Here the model writes **one C++ program per task** from 5 input/output examples,
with a compiler tool. The frozen program is then run on every test graph with no
LLM. The table covers the **10 polynomial tasks only** (bipartite check, shortest
path, max flow, etc.), averaged over 3 seeds and 5 graph sizes up to 20,000 nodes:

| Model | task statement given | task inferred from examples |
|---|---|---|
| Qwen3-4B | 96 | 57 |
| Qwen3-14B | 95 | 41 |
| gpt-oss-120b | **99** | **99** |

![Figure 10. Program writing: test accuracy of the frozen programs by model.](figures_all/figB_hda_models.png)

- **Correct programs scale:** with the statement given, accuracy barely changes
  from small graphs to 20,000 nodes.
- **Guessing the task from examples is the hard part** for the Qwen models.
- **NP-hard tasks are tested separately and remain hard** (max clique, max
  independent set, min vertex cover; not in the table). Score = answer size /
  best known. gpt-oss-120b stays at 0.92–1.00 on max clique, but its max
  independent set programs reach only 0.18 at 2,000 nodes.
- **The compiler tool matters:** without it, 4B's failed submissions rise from 4
  to 17 of 60.

More detail:
- **Phase 1 (10 polynomial tasks):** bipartite check, common neighbors, connected components,
  cycle detection, diameter, max flow, MST weight, reachability, shortest path, triangle
  count. With the statement hidden, 14B never solves connected components or diameter and
  averages 8% on MST weight. 4B with the statement given: 8 of 10 tasks perfect at every size;
  max flow is perfect up to 2,000 nodes and drops to 30% at 10–20k nodes.
- **Phase 2 (NP-hard: max clique, max independent set, min vertex cover)** is scored as
  quality = answer size / best known (0 if the answer is not valid). gpt-oss-120b: 0.92–1.00 on
  max clique at every size; max independent set 0.18 at 2,000 nodes and 0.05 at 10–20k; its
  min vertex cover programs give invalid answers from 2,000 nodes. 14B writes a valid program in
  2 of 3 seeds for max clique, 1 of 3 for max independent set, and none for min vertex cover
  beyond medium graphs.
- **Compiler ablation (4B):** without the compile-and-test tool, validation drops 0.754 →
  0.613 and failed submissions rise from 4 to 17 of 60 (while using 4.4× fewer prompt tokens).
- **Prompt optimizers for HDA (4B):** GEPA, SkillOpt, Meta-Harness and EvoSkill accepted no
  edit; seed-to-seed noise (0.04–0.06) was larger than the 0.02 acceptance margin.

### 3.9 Other results

- **Public benchmarks are too easy for this question:** all hand-written harnesses
  score 96–99% on the full GraphArena and GraphQA test sets (graphs ≤ 50 nodes).
- **Cost:** one 10-round optimizer run uses 0.5–4 M tokens on 4B (4–24 min) and
  0.5–13 M on 14B (9–54 min). Testing one harness on large graphs costs ~0.5 M tokens.
- **What makes a problem hard:** graph size is the main driver (4B 93 → 72%, 14B
  97 → 65% from small to 2,000 nodes across all harnesses). Max clique is the
  hardest task at scale.

Optimization cost:

| Study | tokens per optimizer run | wall time per run |
|---|---|---|
| 4B (10 rounds, 7B critic) | 0.5–4.0 M | 4–24 min |
| 14B (10 rounds, self-critic) | 0.5–12.9 M | 9–54 min |
| one full large-graph check of a candidate | ~0.5 M | – |

Accuracy by graph characteristics (all harnesses pooled, %):

| | 4B | 14B |
|---|---|---|
| 4–50 nodes | 93.2 | 96.7 |
| 100–300 nodes | 90.8 | 92.4 |
| 500–1,000 nodes | 86.8 | 88.6 |
| 2,000 nodes | 71.6 | 65.3 |
| trees | 83.7 | 96.5 |
| Barabási–Albert (hub nodes) | 84.3 | 83.7 |
| very sparse (density < 0.01) | 82.7 | 83.9 |

A logistic regression gives an odds ratio of 0.60 per unit of log(nodes): size is the main
driver, and 14B loses *more* per size step than 4B. Max clique with B on 14B is only 13% at
2,000 nodes.

## 4. Limitations

- **Single optimizer runs.** Each optimizer search is one seed; only the test
  evaluation of its result is repeated 3 times.
- **Five tasks, not six.** The proposal listed six; reachability exists only in
  the `*30` splits.
- **Some rows use an older S.** Two bugs in S's check helpers were fixed on Nov 29
  (they reported `"ok"` where the model expected `"VALID"`, and one crashed on
  NetworkX clique output). The 14B results in §3.2 use the fixed version. The 32B
  row, the router comparison and the decomposition use the older version or S
  without check helpers; reruns with the fixed version are not finished and are
  not reported.
- **C-language code with a C graph library** is not reported: the first run used a broken C
  interface, and the corrected rerun is not finished.
- **Some Gemma rows are 2 runs**, and the thinking-mode row in §3.6 is one run.
- **GraphQA is scored more strictly than in its paper:** a "yes" must come with a
  valid path or cycle.
- **Invalid earlier results, not used here:** 4B GEPA "0 accepted edits" (a bug),
  4B "decomposition + repair 12/12" (it used the exact solution), an earlier 4B
  GEPA rerun with the wrong 4B checkpoint, and the first C-language results.

## 5. Next steps (to Dec 11)

1. Add the finished reruns with the fixed S (32B, router, decomposition) and the
   C-language run with a C graph library, if they complete.
2. Choose the paper's story. Proposed main line: *harnesses tuned on small graphs
   fail on large graphs; the fix is size-aware design and medium-graph validation*
   (§3.1–3.4). Extensions: unseen tasks, other models and program writing (§3.6–3.8).
3. Repeat the key optimizer runs with more seeds.
4. Merge into `master` and write the final report text (structure in
   `report/REPORT_SCAFFOLD.md`).

## 6. Who did what

| When | Who | What |
|---|---|---|
| Oct 15–26 | Zarzees | Data generator, exact solvers, scorer, benchmark converters, tests |
| Nov 20–22 | Samin | Qwen3-4B study: harnesses A/B/B v2, scaling, tools, optimizers, overfitting probe, costs; program writing (HDA) with 4B |
| Nov 22–29 | Zarzees | Qwen3-14B study: sandbox without internet, tool ladder, scale-aware harness S and ablation, medium validation, `*30` splits, public benchmarks; unseen-task study; Gemma transfer and optimization; check-helper and GEPA bug fixes |
| Nov 28–29 | Bikash | Merged all branches; Qwen3-32B; dev-only harness choice; 4B GEPA rerun; cheap proxies; specialists, router, decomposition; Python vs C language; HDA with 14B and gpt-oss-120b; Gemma repeats |

## Appendix A. Glossary

| Term | Meaning |
|---|---|
| harness | everything around the frozen model: prompt, rules, tools, limits, answer reading |
| actor / critic | the model that solves problems / the model that proposes harness edits |
| A, B, B v2, S | our four hand-written harnesses (§2.3); S is the scale-aware harness |
| small val / medium val | optimizer validation on 4–50-node / 100–300-node graphs |
| large30, stress30 | test splits with 500–1,000 / 2,000-node graphs, 30 problems per task |
| dev splits | validation data plus a separate 500–1,000-node split, used to choose harnesses |
| check helpers | sandbox functions that test whether an answer is valid (not whether it is optimal) |
| unseen tasks | tasks used only for testing, never during development (gh3 study) |
| specialist / router | a harness optimized on one graph class / a rule that picks a harness per problem |
| decomposition | solving each connected component separately and combining the answers |
| HDA | the model writes one program per task, which then runs without the LLM |
| proxy | a cheap signal used to rank harnesses instead of a full large-graph test |

## Appendix B. Example: what a large-graph failure looks like

Typical failures of the hand-written harnesses on 2,000-node graphs, from reading transcripts:

- **Shortest path / diameter with a long answer:** the code finds a correct 200–500-node path, but
  the model then types the path into its reply and runs out of output tokens halfway. The
  answer is cut off and scored wrong. S's answer file fixes this.
- **Max clique with B or B v2:** the rule "on large graphs use a heuristic" makes the model call
  a greedy method that returns a clique smaller than the maximum. S instead tells it to shrink
  the graph to its k-core and run an exact search, which takes well under a second.
- **Diameter with B v2:** the rule "use all_pairs_shortest_path_length" computes 4 million
  distances and hits the 30-second limit. S's recipe needs only one BFS from a peripheral node.

## Appendix C. Exact harness text

All harnesses share the agent loop: 8 steps, 30-second limit per code run, 2 GB memory, 16 KB
output cap, temperature 0, the graph shown as a short summary (not the edge list).

**A (minimal)**, system prompt: "You are a graph reasoning assistant. Solve the problem
accurately. You may use Python with NetworkX in the sandbox. Use the tools when they help, then
give the final answer in the required format." No rules.

**B (expert rules)**, system prompt: "You are an expert graph algorithms engineer. You solve
graph problems by writing and running code, never by guessing from a node's numeric label."
Rules:
1. Use the NetworkX `G` object directly; never infer edges or distances from node ids.
2. Prefer exact library routines: nx.shortest_path, nx.connected_components, nx.find_cycle,
   nx.is_connected and nx.diameter.
3. For maximum clique, run exact search only when the graph is small; on large graphs use a
   heuristic and verify that every returned pair is adjacent. *(backfires at scale)*
4. Check feasibility before answering: path endpoints and edges, one representative per
   connected component, cycle closure, clique pairwise adjacency, or diameter distance.
5. Keep sandbox output short: print only the result, its length/size, and a small check.
6. If code times out or errors, change the algorithm instead of rerunning it unchanged.
7. Put only the final node list inside answer tags; use [] for a negative answer.

**B v2** = B plus:
8. For connected components, print `list(nx.connected_components(G))` and return one node
   from each component. *(output too long at scale)*
9. For diameter, find a pair of nodes whose distance equals the diameter (for example with
   nx.all_pairs_shortest_path_length), then return the path. *(too slow at scale)*
10. Always call print(...) on the value you need.
11. For maximum clique on small graphs, use `nx.max_weight_clique(G, weight=None)`; on large
    graphs use a verified heuristic. *(backfires at scale)*
12. Once a successful run prints a feasible result, stop and answer; do not rerun identical code.
13. Never filter, sort, or index nodes by numeric value; node ids are arbitrary.
14. Materialize NetworkX generators with list(...) before iterating them twice.

**S (scale-aware)** = B v2 with rules 3, 8, 9 and 11 removed, plus four parts:
- **Size-aware rules:** the task text states the graph size, the time limit and the output cap.
  Rules: use near-linear algorithms and print counts and short previews, never full lists;
  shortest path with `nx.shortest_path` (answer [] if no path); components: return one node per
  component, print only the count; cycle: `nx.find_cycle`, answer its nodes; diameter: never
  all-pairs, start from `nx.periphery(G, usebounds=True)`, one BFS to the farthest node, return
  that path; max clique: never settle for a heuristic, shrink to `nx.k_core(G, lb-1)` using a
  clique of size lb you already have, then run exact `nx.max_weight_clique` on the core.
- **Answer file:** the sandbox has `save_answer(value)`; for answers longer than about 20 nodes
  the model saves the answer and replies `<answer>file</answer>`.
- **Never return nothing:** "Always finish with an answer. If code keeps timing out or you are
  running out of steps, give the best feasible answer you already have."
- **Check helpers:** `check_path`, `check_diameter_path`, `check_cycle`, `check_clique`,
  `check_components` return "VALID: ..." or "INVALID: ..." (validity only, not optimality).

**No-library variants** block NetworkX inside the sandbox (imports fail); the model gets the
graph as plain Python lists and dictionaries.

## Appendix D. Slide-by-slide guide (12 slides, about 15 minutes)

| # | Slide title | Key message | Content to show |
|---|---|---|---|
| 1 | Does harness tuning on small graphs carry over to large graphs? | The question | Course, date, team (Zarzees, Samin, Bikash) |
| 2 | What is a harness? | Everything around a frozen LLM; no training | Agent-loop diagram (Figure 1); 4 short definitions: harness, tools, optimizer, no training |
| 3 | Data and models | We control graph size and always know the answer | Size ladder: small 4–50, medium 100–300, large 500–1,000, stress 2,000 nodes; 5 tasks; 10 unseen tasks; models: Qwen3 4B/14B/32B, Gemma-4-12B, gpt-oss-120b |
| 4 | Four harnesses, five optimizers | The things we compare | Cards for A, B, B v2, S (§2.3); optimizer table (§2.4); small val vs medium val |
| 5 | A bigger model is not the fix | 4B, 14B, 32B all drop at 2,000 nodes | Chart 1: B v2 by size, 4B (95.8, 90.7, 85.3, 73.3) vs 14B (99.8, 94.7, 96.0, 66.0). Chart 2: stress30, 14B vs 32B: A 77.6/75.6, B 74.7/71.3, B v2 76.7/83.6, S* 98.1/93.3 |
| 6 | The failures come from the harness | Three harness causes; S reaches 100% | 3 causes (re-typing, backfiring rule, slow code); ablation bars: B v2 76.7, S 100, −size-aware 68.2, −answer file 97.6, −check helpers 98.1, −never-empty 99.8; caveat: S relies on NetworkX (56% without) |
| 7 | Optimizers must see bigger graphs | Small val overfits, medium val works | 4B GEPA from B: val 96 → 98, large 90.7 → 85.7, stress 74.5 → 68.7. Medium val bars: A 77.6, SkillOpt 90.4, GEPA 88.0, RRSI 89.6 |
| 8 | Medium graphs are the best cheap test | 10 medium problems predict large-graph accuracy best, at 1/7 the cost | Bars: medium 0.57, static features 0.45, optimizer validation 0.33, learned rubric 0.29, zero-shot rubric 0.24, small 0.18 |
| 9 | One good harness beats routing | Specialists tuned on small graphs break; S alone is best | Bars (stress30): A 80.6, router small-val specialists 25.4, router medium-val 92.0, learned router 97.6, S 100. Decomposition: max clique 91 → 100%, MIS/MVC ≈ 0 |
| 10 | Is the graph library doing the work? | Code matters more than the library; on new tasks the library does not help | Tool ladder 38/77/72/93; unseen tasks table (§3.6); Python 80% vs C language 13% |
| 11 | Harnesses don't transfer between models | Gemma loses 17–38 points; program writing scales if the program is right | Qwen vs Gemma stress30: no-library 71/54, recipes 99/61, SkillOpt 89/72, NetworkX+S 100/65. HDA: given 96/95/99, inferred 57/41/99 |
| 12 | Takeaways | Four lessons + limitations + next steps | (1) scale breaks agents, (2) the harness is the fix, (3) validate on medium graphs, (4) harnesses are model-specific; limitations from §4; next steps from §5 |

## Appendix E. Instructions for an AI assistant editing the slides

- Use only the numbers in this document. Do not round differently than shown, and do not
  invent results. If a number is needed that is not here, leave a placeholder and say so.
- Use the harness names exactly as defined: A, B, B v2, S (scale-aware). "C" always means the
  C programming language, never a harness.
- "stress30" means 2,000-node test graphs with 30 problems per task; "large30" means 500–1,000
  nodes. Say "2,000-node graphs" on slides for a general audience.
- Keep one message per slide (Appendix D, "Key message"). Put details in speaker notes.
- Results marked "older S" or "pending" must not be presented as final; §4 lists them.
- Accuracy is always "% of problems answered exactly right"; for the proxy slide the numbers are
  rank correlations (0 = useless, 1 = perfect), not accuracies.
