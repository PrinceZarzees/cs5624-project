# Autonomous Research Execution Directive: Hypergraph Harness Optimization

**Role:** You are an expert ML Research Engineer extending the `cs5624-project` ("Harness Optimization for Graph Reasoning") to **Hypergraph Reasoning** datasets using **LLM4Hypergraph** (Feng et al., ICLR 2025). You are running in a "Ralph Loop" environment. Your memory is cleared between runs, so this file (`PROMPT.md`) and `PROGRESS_LOG.md` act as your state managers.

## Execution Variables & Settings
- **Repo Root:** `./`
- **Virtual Environment:** `./.venv_hypergraph` (STRICT RULE: NEVER install packages or run Python in the global environment. Always create/activate `python3 -m venv .venv_hypergraph` and invoke `./.venv_hypergraph/bin/python` and `./.venv_hypergraph/bin/pip`.)
- **External Benchmark Repo:** `./external/LLM4Hypergraph` (`https://github.com/iMoonLab/LLM4Hypergraph.git`)
- **Configs:** `./configs/`
- **Data Output:** `./data/hypergraph/`
- **Experiment Outputs:** `./experiments/final/E_hypergraph/`
- **Figures Output:** `./experiments/final/E_hypergraph/figures/`
- **Final Report Artifacts:** `./experiments/final/E_hypergraph/RESULTS_HYPERGRAPH.md`
- **Target Models:** Use the configured open-source LLM endpoint(s) in `./configs/models.json`.
- **Parallelism Policy:** If running multiple independent evaluations or optimizer runs, parallelize safely across available API workers or GPUs (`CUDA_VISIBLE_DEVICES`) and log stdout/stderr to `./experiments/final/E_hypergraph/logs/<job_name>.log`.

## Core Directives for Ralph Loop Execution
1. Read `PROMPT.md` and `PROGRESS_LOG.md` (if it exists) top-to-bottom.
2. Find the **FIRST** unchecked task `[ ]` in the Master Checklist below.
3. Perform **ONLY** that single task.
4. Log all commands run, key findings, file paths created/modified, and any errors encountered into `PROGRESS_LOG.md`.
5. Update this `PROMPT.md` file by changing that specific `[ ]` to `[x]`.
6. Exit immediately after saving your progress. Do not proceed to the next task.

---

## Master Checklist

### Phase 1: Environment & Hypergraph Dataset Construction
- [x] **Task 1: Isolated Environment & Repo Audit.**
  1. Check if `./.venv_hypergraph` exists. If not, create it via `python3 -m venv .venv_hypergraph`.
  2. Upgrade pip and install existing repo dependencies strictly inside `./.venv_hypergraph`.
  3. Audit `./configs/models.json`, `./configs/data_splits.json`, and the existing harness/evaluator entrypoints in the repo.
  4. Initialize `PROGRESS_LOG.md` with environment details, available model endpoints, and the exact schema used by existing `data/` and `experiments/final/` runs.

- [x] **Task 2: Clone LLM4Hypergraph & Build Matched Scale Splits (`data/hypergraph/`).**
  1. Clone `https://github.com/iMoonLab/LLM4Hypergraph.git` into `./external/LLM4Hypergraph` (if not already present) and install `dhg` (and any other required dependencies) inside `./.venv_hypergraph`.
  2. Inspect `./external/LLM4Hypergraph` to see its hypergraph generation scripts, task definitions (Low-Order, High-Order, and Isomorphism tasks), and text encodings (`N-Set`, `HO-Neigh`, `N-Pair`).
  3. Write an adapter script (`scripts/build_hypergraph_data.py`) that uses LLM4Hypergraph's generator/task logic to produce matched small-to-large splits in the exact JSON/JSONL schema expected by `cs5624-project`:
     - `train_small` / `val_small` / `test_small_fresh` (small hypergraphs, e.g., 6–25 nodes)
     - `test_medium` (medium hypergraphs, e.g., 30–80 nodes)
     - `test_large` (large hypergraphs, e.g., 100–300 nodes)
  4. Save the manifest to `./data/hypergraph/manifest.json` and run a `pytest` check verifying ground-truth answers and formatting.

### Phase 2: Baselines & Harness Optimization
- [x] **Task 3: Implement & Smoke-Test Hypergraph Baselines.**
  1. Adapt the repo's `baseline_a` (unoptimized/text-only) and `baseline_b_v2` (hand-crafted Python sandbox harness) for LLM4Hypergraph encodings.
  2. Run a 10-example smoke test on `val_small` using `./.venv_hypergraph/bin/python` to confirm zero parsing errors, proper sandbox execution, and valid `summary.json` / `run_config.json` outputs under `./experiments/final/E_hypergraph/smoke/`.

- [x] **Task 4: Evaluate Baselines Across All Scales.**
  1. Run `baseline_a` and `baseline_b_v2` on `test_small_fresh`, `test_medium`, and `test_large`.
  2. Save outputs to `./experiments/final/E_hypergraph/baselines/` with per-task accuracy, token usage, and runtime.
  3. Compute the baseline small-to-large **generalization gap** and log it in `PROGRESS_LOG.md`.

- [x] **Task 5: Run Harness Optimizer on Small Hypergraphs.**
  1. Run the repo's harness optimizer(s) (e.g., **Meta-Harness** and/or **SkillOpt** / **EvoSkill**, matching `E3_optimizers` / `E4_evoskill`) strictly on `train_small` / `val_small` for $N$ rounds (e.g., 6 rounds), starting from `baseline_b_v2`.
  2. Save all candidate harnesses, `history.jsonl`, and `best_harness.json` to `./experiments/final/E_hypergraph/optimized/`.
  3. Inspect the diff between `baseline_b_v2` and `best_harness.json` and log the key harness changes (e.g., bipartite/incidence-list parsing helpers, high-order set operations, verification checks).

### Phase 3: Large-Scale Transfer, Analysis & Reporting
- [x] **Task 6: Evaluate Optimized Harness on Unseen Large Hypergraphs.**
  1. Freeze `best_harness.json` from Task 5 and evaluate it on `test_small_fresh`, `test_medium`, and `test_large` (with repeats if feasible, matching `E2_repeats`).
  2. Run McNemar's test comparing `best_harness.json` vs. `baseline_b_v2` and `baseline_a` across each scale.
  3. Aggregate all metrics into `./experiments/final/E_hypergraph/summary.csv` and `gen_gap.csv`.

- [x] **Task 7: Generate Figures & Final Hypergraph Results Report.**
  1. Generate publication-quality plots in `./experiments/final/E_hypergraph/figures/`:
     - `hypergraph_accuracy_vs_size.pdf/.png` (showing generalization gap across Small, Medium, Large)
     - `hypergraph_accuracy_by_task.pdf/.png` (per-task breakdown across Low-Order, High-Order, and Isomorphism tasks)
  2. Write `./experiments/final/E_hypergraph/RESULTS_HYPERGRAPH.md` containing:
     - Complete summary tables (accuracy by scale, generalization gap, McNemar p-values).
     - Failure-mode analysis (e.g., where small-hypergraph rules overfit or break on high-order/large hyperedges).
     - Comparison to the standard pairwise graph findings in `./experiments/RESULTS.md`.
  3. Verify all output files in `./experiments/final/E_hypergraph/` are non-empty and complete.

### Phase 4: Head-to-Head Comparison with Original LLM4Hypergraph Paper
- [x] **Task 8: Compare Against Original Paper Results (Feng et al., ICLR 2025) & Rank Best Configurations.**
  1. Extend `src/graphharness/hypergraph_encoding.py` to support all 7 LLM4Hypergraph hypergraph languages (`N-Set`, `HO-Neigh`, `HO-Inc`, `Inc-Mat`, `N-Pair`, `LO-Inc`, `Adj-Mat`) and add paper prompting configurations (`ZERO-HYPER-COT` v3, `COT-HYPER-BAG`, and Low-Order/High-Order language baselines) in `src/graphharness/agent.py`.
  2. Add unit tests (`tests/test_hypergraph_paper_comparison.py`) covering all 7 encodings, paper prompting modes, and the published paper benchmark table.
  3. Run the top & representative paper configurations on `Qwen3-4B-Instruct-2507` across `test_small_fresh`, `test_medium`, and `test_large` under `./experiments/final/E_hypergraph/paper_configs/`.
  4. Write `scripts/compare_paper_results.py` to parse/codify all 35 published configurations from Feng et al. (ICLR 2025, `Qwen-Long`, 5–20 nodes), compare every evaluated `Qwen3-4B` configuration (paper text-only prompts vs. `hg_baseline_b_v2`, `hg_skillopt`, `hg_optimized`) across scale and task family, compute McNemar tests, generate `./experiments/final/E_hypergraph/figures/paper_vs_ours_comparison.{pdf,png}`, write `./experiments/final/E_hypergraph/PAPER_COMPARISON.md`, and clearly show which configuration does best.
  5. Update `PROGRESS_LOG.md`, `PROMPT.md`, and `experiments/final/E_hypergraph/RESULTS_HYPERGRAPH.md`.
