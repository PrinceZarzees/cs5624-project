# Progress report: Harness Optimization for Graph Reasoning

*CS 5624 project. Status as of 2026-11-30, for the Dec 1 presentation (final deadline Dec 11).
Team: Zarzees, Samin, Bikash. Everything here is on branch `zarzees/experiments`.*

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

**Decomposition** (solve each connected component separately, then combine;
graphs with 5–20 components, 400–2,000 nodes):
- Max clique: B v2 goes 38 → 58%, and S (older version) goes 91 → **100%**.
- Max independent set and min vertex cover stay near 0%, because each component
  (80–100 nodes) is still NP-hard for the model.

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

### 3.9 Other results

- **Public benchmarks are too easy for this question:** all hand-written harnesses
  score 96–99% on the full GraphArena and GraphQA test sets (graphs ≤ 50 nodes).
- **Cost:** one 10-round optimizer run uses 0.5–4 M tokens on 4B (4–24 min) and
  0.5–13 M on 14B (9–54 min). Testing one harness on large graphs costs ~0.5 M tokens.
- **What makes a problem hard:** graph size is the main driver (4B 93 → 72%, 14B
  97 → 65% from small to 2,000 nodes across all harnesses). Max clique is the
  hardest task at scale.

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

## Appendix B. Where to find things

| What | Where |
|---|---|
| 4B results | `experiments/final/RESULTS_INDEX.md` |
| 14B results | `results/qwen3-14b/harness_study/README.md` |
| 4B vs 14B tables | `analysis/compare_4b_14b/SUMMARY.md` |
| 32B | `results/qwen3-32b/RESULTS.md` |
| dev-only choice, proxies, router, Python vs C language | `results/qwen3-14b/harness_study/E19_scale_dev/`, `E20_proxy/`, `E21_router/`, `E22_lang_lib/` |
| 4B GEPA rerun | `experiments/final/E3_optimizers_gepafix/RESULTS.md` |
| unseen-task study | `results/qwen3-14b/gh3/PLAN.md` |
| Gemma | `results/gemma-4-12b/gh3_crossmodel/` |
| HDA | `experiments/hda/`, `analysis/C5_HDA_MODELS.md`, `report/hda_paper.tex` |
| harness files (A, B, B v2) | `experiments/final/E5_proxy/pool/baseline_*.json` |
| harness S and its ablations | `results/qwen3-14b/harness_study/harnesses/scale/` |
| known problems and fixes | `analysis/CONSISTENCY_FIXES.md` |
| Bikash's longer combined report | `analysis/progress_report_all.md` |
| figures | `analysis/figures/`, `analysis/figures_all/` |
