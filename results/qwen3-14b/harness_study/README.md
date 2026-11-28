# Qwen3-14B rerun: start here

This folder repeats the project's (non-HDA) experiments with a larger model,
**Qwen3-14B**, and adds experiments aimed at the main weakness found so far:
accuracy on large graphs. Earlier results (on the `master` branch, `experiments/final/`) used
Qwen3-4B-Instruct-2507 as the model and Qwen2.5-7B as the optimizer critic.

- **Model:** Qwen3-14B, BF16, thinking mode off, served with vLLM (32k context) on
  one A100 per job (VT ARC Tinkercliffs). The same model is also the optimizer critic.
- **Sandbox:** model-written Python runs with **no network access** in every
  run started after the first batch; each run's `summary.json` records
  `sandbox_network_isolated`.
- **Tasks:** shortest path, connected components, cycle detection, diameter,
  max clique; plus reachability in the newer `*30` splits.
- **Graph sizes:** small (4–50 nodes), medium (100–300), large (500–1000),
  stress (2000).

## Where to look

| File | What it contains |
|---|---|
| [`analysis/compare_4b_14b/SUMMARY.md`](../../../analysis/compare_4b_14b/SUMMARY.md) | 4B vs 14B on the original experiments: scaling, per task, tools on/off, optimizers, ablation, graph characteristics, cost. Tables are in `analysis/compare_4b_14b/tables/` (LaTeX) and `.../csv/`; figures are in `.../figures/` |
| [`analysis/compare_4b_14b/NEW_EXPERIMENTS.md`](../../../analysis/compare_4b_14b/NEW_EXPERIMENTS.md) | The newer 14B-only experiments: big splits (E18), scale-aware harness (E16), decomposition (E17), tool ladder (E15), optimizers started with headroom (E3), full GraphArena/GraphQA (E6) |
| [`PLAN.md`](PLAN.md) | Every experiment: purpose, size, job script, dependencies |
| [`LAYOUT.md`](LAYOUT.md) | Which folder holds which run |
| [`../../scripts/qwen14b/README.md`](../../../scripts/qwen14b/README.md) | How to set up vLLM and submit jobs on ARC |
| [`../../data/bench/README.md`](../../../data/bench/README.md) | Exactly which GraphArena/GraphQA problems are included |

Each run folder has `summary.json` (accuracy, per task, per size, tokens),
`scores.jsonl` (one line per problem: correct or not, plus why it failed) and
`predictions.jsonl` (the model's final answers). Full step-by-step trajectories,
response caches and logs are kept on ARC under
`/home/zarzees5075/cs5624-zarzees/results/qwen3-14b/harness_study/` but are not in git
because of their size.

## Key findings

Accuracy in %, mean over 3 repeats unless noted. "Stress30" = 30 problems per
task on 2000-node graphs, 5 original tasks.

1. **A bigger model alone does not fix large graphs.** 14B beats 4B on small and
   medium graphs (baseline_b_v2: 95.8 → 99.8 on small), but stress accuracy stays
   around 63–67 for all three baselines, the same as or lower than 4B
   (`SUMMARY.md` §1). The small-to-stress gap grows with 14B.

2. **Most large-graph failures come from the harness, not from compute limits.**
   Exact max clique takes under 0.3 s and exact diameter under 1 s on stress
   graphs. The failures came from three things:
   - the model re-typing long answers (200–500-node paths) and hitting the
     768-token reply limit;
   - baseline_b_v2's rule "on large graphs use a heuristic", which made it
     return tiny cliques;
   - all-pairs diameter code that times out.

3. **A scale-aware harness fixes most of it** (E16). Stress30 rises from
   **76.7 (baseline_b_v2) to 91.8**. It uses the same step and time budget and
   adds four parts:
   - answers saved to a file;
   - size-aware rules;
   - a "never return nothing" fallback;
   - check helpers.

   The ablation shows the size-aware rules matter most (−21 points without them)
   and the answer file next (−9). **Removing the check helpers *raises* stress30
   to 98.9**, because they hurt cycle detection (63%). That variant was picked on
   test data, so confirm it on validation before calling it "best".

4. **Optimizing on small graphs cannot see large-graph failures; optimizing on
   medium graphs can.**
   - With small-graph validation, 14B's baselines are already ~94–97%, so
     optimizers accepted few or no edits.
   - With **medium-graph validation** (100–300 nodes, still never the test
     sizes), RRSI started from baseline_a raised stress from 66.7 to 80.0 on the
     old split, and from 77.6 to **89.6** on stress30 (E18). Max clique on
     stress30 went from 29 to 92 (`NEW_EXPERIMENTS.md`, E3 and E18).

5. **Optimizers can overfit to small graphs.** SkillOpt, started from the
   no-NetworkX harness, switched the prompt to a full edge list. That helped on
   small graphs, then overflowed the 32k context on every stress graph (0%).

6. **The 4B GEPA result was a bug, not a finding.** The 4B GEPA critic never
   changed the system prompt, so every proposal was discarded ("0 accepted").
   This is fixed in `src/graphharness/gepa.py`. With the fix, GEPA accepts edits.
   The 4B report should not present "GEPA: 0 accepted" as evidence about GEPA.

7. **Tools do most of the work, but 14B can still write the algorithms itself**
   (E15, small graphs, baseline_a):
   - no tools: 38%;
   - Python without NetworkX: 77%;
   - NetworkX with solver functions blocked: 72%;
   - full NetworkX: 93%.

   Without tools, accuracy collapses with size (8% on medium).

8. **Decomposition (shrinking the graph before showing it, no tools) gives little
   real gain** (E17). Raw accuracy rises (medium 8 → 30). But once problems
   where the reduction itself reveals the answer are excluded (empty 2-core;
   k-core equal to the clique), the gain is only 1–3 points. Even reduced,
   62% of stress30 prompts don't fit in 32k.

9. **Public benchmarks are near the ceiling with tools** (E6, full test sets,
   no sampling): 96–99% on GraphArena easy/hard and GraphQA. Their graphs are
   small (≤ 50 nodes), so they don't test scaling.

## Caveats

- **Optimizer runs and ablations are single runs** (the evaluations of their
  resulting harnesses use 3 repeats). Leave-one-rule-out ablations are single
  runs too. `SUMMARY.md` tags each observation with its significance or
  "[single run]".
- **The original stress split has only 10 problems per task**, so per-task
  stress numbers from E1–E12 are noisy. Prefer the E18/E16 `*30` splits for
  claims about large graphs.
- **Two baselines lose accuracy with 14B on large/stress graphs.** For
  baseline_b this is significant (large −8.7, stress −11.2); for baseline_b_v2
  on stress it is borderline (p = 0.052). This interacts with finding 2 and is
  worth discussing, not hiding.
- **GraphQA is scored more strictly than in its paper:** a "yes" needs a valid
  path or cycle as proof.
- **The "never return nothing" fallback** can use the last node list printed by
  successful code. Those answers are logged (`answer_source` in `scores.jsonl`),
  so they can be counted separately.
- **4B per-problem results don't exist for every run** (the team `.gitignore`
  dropped `scores.jsonl`). Some paired 4B-vs-14B tests are therefore missing
  (`SUMMARY.md`, provenance section).
- **One run had a single infrastructure error** (E18 rep1 baseline_b
  stress30: 1 of 180 problems).

## Reproducing

```bash
cd /home/zarzees5075/cs5624-zarzees                      # or your clone
bash scripts/qwen14b/build_data.sh                         # rebuild all splits (CPU, seconds)
sbatch -M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short \
  --export=ALL,REPS=1 scripts/qwen14b/run_e16_scale.sbatch # any run_*.sbatch; see PLAN.md
PYTHONPATH=src python analysis/scripts/compare_4b_14b/run_all.py \
  --new results/qwen3-14b/harness_study --out analysis/compare_4b_14b   # SUMMARY.md
python analysis/scripts/summarize_new.py                    # NEW_EXPERIMENTS.md
```

Jobs are resumable: resubmitting the same command skips finished work.
