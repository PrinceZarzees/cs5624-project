# Hypergraph Harness Optimization — Progress Log

## Task 1: Isolated Environment & Repo Audit (2026-11-30)

### 1. Environment Details
- **Host / SLURM Node:** `fal016` (`falcon` cluster, partition `a30_normal_q`, SLURM Job ID `983350`, 4 CPUs, 1x NVIDIA A30 24576 MiB GPU, NVIDIA Driver `595.71.05`, CUDA `13.2`).
- **System Python:** `/apps/common/software/Miniforge3/25.11.0-1/bin/python3` (`Python 3.12.12`).
- **Virtual Environment:** `./.venv_hypergraph` (created via `python3 -m venv .venv_hypergraph`, `pip 26.3`).
- **Installed Packages in `./.venv_hypergraph`:**
  - `graphharness==0.2.0` (editable install from `.`)
  - `networkx==3.7`, `numpy==2.5.5`, `scipy==1.18.1`, `pandas==3.1.2`, `matplotlib==3.11.2`, `pytest==9.2.0` (plus transitive deps: `contourpy`, `cycler`, `fonttools`, `iniconfig`, `kiwisolver`, `packaging`, `pillow`, `pluggy`, `Pygments`, `pyparsing`, `python-dateutil`, `tzdata`).
- **Test Verification:** Initial `pytest -q` hit 2 `ModuleNotFoundError: No module named 'scipy'` failures in `tests/test_build_data.py::test_grapharena_ged_mcs_tsp_adapter` and `tests/test_tasks.py::test_ged_known_mapping` (`nx.optimal_edit_paths` requires `scipy`). After installing `scipy` inside `./.venv_hypergraph`, `./.venv_hypergraph/bin/pytest -q` reported **281 passed, 10 skipped in 51.12s**.

### 2. Commands Executed
- `python3 -m venv .venv_hypergraph`
- `./.venv_hypergraph/bin/pip install --upgrade pip`
- `./.venv_hypergraph/bin/pip install -e ".[dev,plot]"`
- `./.venv_hypergraph/bin/pip install pandas numpy`
- `./.venv_hypergraph/bin/pip install scipy`
- `./.venv_hypergraph/bin/pytest -q`
- `./.venv_hypergraph/bin/python -m graphharness.runner --list-harnesses`

### 3. Model Endpoints & Serving Audit (`configs/models.json` & Cluster)
- **`./configs/models.json`:**
  - `starting_model`: `Qwen/Qwen3-4B-Instruct-2507` (Apache-2.0, ~4.0B params, bfloat16, ~7.6 GB weights, `context_used: 8192`).
  - `fallbacks[0]`: `Qwen/Qwen2.5-7B-Instruct` (Apache-2.0; also used as the critic model in `E3_optimizers` / `E4_evoskill` with `Qwen3-4B` as actor, or `Qwen3-14B` in `results/qwen3-14b/`).
  - `serving`: `vllm 0.34.0`, Python 3.12, FlashInfer JIT requires `nvcc`/`CUDA_HOME` on `PATH` (or `module load vLLM/0.34.0`, which wraps `/common/containers/vllm/vllm-openai-0.34.0.sif` via Apptainer and binds `/common/data/models`, `$TMPDIR`, `$PWD`, `/projects`).
- **Currently Running Servers:** None (`nvidia-smi` shows 0 MiB used on the 24 GB A30 GPU; no `vllm`/`llama_cpp` process running).
- **Local Model Weights Available in `/common/data/models/` (readable):**
  - Actor candidates fitting comfortably on 1x A30 (24 GB):
    - `/common/data/models/qwen--Qwen3-4B` (7.6 GB)
    - `/common/data/models/Qwen--Qwen3.5-4B`
    - `/common/data/models/qwen--Qwen3-8B` (16 GB)
    - `/common/data/models/qwen--Qwen2.5-7B-Instruct` (15 GB)
  - Larger models (for reference; may require quantization or larger GPU if used): `/common/data/models/qwen--Qwen3-14B` (~28 GB BF16), `/common/data/models/qwen--Qwen2.5-14B-Instruct`.
  - Note: `/projects/psgroup/saminrk/gh-qwen` (referenced in `scripts/final/*.sbatch`) is `Permission denied` for user `noman`, whereas `/common/data/models/*` and `module load vLLM/0.34.0` are accessible.
- **Client Interface (`src/graphharness/models.py` & `cli_common.py`):**
  - OpenAI-compatible `/chat/completions` via `OpenAIModel` (`--model`, `--base-url`, `--api-key-env` defaulting to `GRAPH_HARNESS_API_KEY`, `--temperature`, `--max-tokens`, `--request-timeout`, `--retries`, `--cache <sqlite_path>`). Local `localhost`/`127.0.0.1` URLs default API key to `"EMPTY"`.

### 4. Repo Entrypoints & Harness Audit
- **Built-in Harnesses (`src/graphharness/agent.py`, `--list-harnesses`):**
  - `baseline_a`: 0 rules, `graph_view="summary"`, `allow_tools=True`, `tool_backend="python"`, `max_steps=8`, `temperature=0.0`.
  - `baseline_b`: 7 rules, human expert harness.
  - `baseline_b_v2`: 14 rules (`baseline_b` + connected-components, diameter-witness, print, max_weight_clique, no-numeric-id-indexing, materialize-generators rules).
  - `baseline_c_scale`: 14 rules + scale flags (`context_guard`, `answer_file`, `size_aware`, `never_empty`, `verify_helpers`).
- **Evaluation Runner (`python -m graphharness.runner`):**
  - Flags: `--harness`, `--split`, `--data-dir`, `--out`, `--tasks`, `--ids`, `--limit`, `--limit-per-task`, `--workers`, `--max-steps`, `--no-resume`, `--no-trajectories`, `--quiet`, plus model flags.
  - Resumable via `predictions.jsonl`.
- **Optimizers:**
  - `python -m graphharness.optimizer` (SkillOpt; `--rrs` enables RRSI mode with edit budget & multi-view validation).
  - `python -m graphharness.gepa` (GEPA-style system prompt evolution with rules frozen).
  - `python -m graphharness.meta_harness` (Meta-Harness-lite: evolves `system_prompt`, `rules`, `graph_view`, `tool_backend`, and `tool_preamble`).
  - `python -m graphharness.evoskill` (EvoSkill-style skill library population evolution: `name`, `trigger`, `instruction`, `preamble`).
- **Sandbox (`src/graphharness/sandbox.py`):**
  - Subprocess-isolated Python execution with `SandboxLimits(timeout_s=30.0, cpu_seconds=30, memory_mb=2048, max_output_bytes=16000)`.
  - Writes `graph.json` (`{"graph": ..., "params": ...}`) and injects a preamble defining `G` (NetworkX graph), `params`, and `nodes`.
- **Scoring (`src/graphharness/evaluate_answer.py` & `tasks.py`):**
  - Extracts last `<answer>...</answer>` tag (or full text) and parses last `[...]` list (or scalar/boolean/string/mapping/two_lists depending on `task.answer_kind`).
  - Returns `Check(feasible, correct, value, note)`.

### 5. Exact Data & Experiment Schemas
- **Config (`configs/data_splits.json` & `configs/final_test_small_fresh.json`):**
  - `seed`, `tasks` (list of task names), `splits` mapping split name -> `{"n_range": [lo, hi], "per_task": N}`.
- **Dataset JSONL (`data/<split>.jsonl`, see `src/graphharness/data_loader.py` & `build_data.py`):**
  ```json
  {
    "id": "<task>/<split>/<index:05d>",
    "source": "synthetic",
    "task": "<task_name>",
    "split": "<split_name>",
    "graph": {"directed": false, "nodes": [...], "edges": [[u, v], ...]},
    "params": {...},
    "question": "<question text without graph>",
    "answer": {...},
    "meta": {"n_nodes": 150, "n_edges": 301, "task_kind": "P|NP", ...}
  }
  ```
- **Dataset Manifest (`data/manifest.json`, `data/manifest_final.json`):**
  - Top-level keys: `seed`, `tasks`, `files` mapping `<split>.jsonl` -> `{"n_range": [lo, hi], "count": N, "per_task": {<task>: N}, "min_nodes": int, "max_nodes": int, "sha256": "<hex>"}`.
- **Evaluation Run Outputs (`experiments/final/<exp>/...`):**
  - `run_config.json`: `harness`, `harness_hash`, `harness_config`, `model`, `split`, `tasks`, `graphharness_version`.
  - `summary.json`: `harness`, `harness_config`, `model`, `split`, `started_at`, `finished_at`, `duration_s`, `n`, `overall` (`split`, `task`, `n`, `parsed`, `feasible`, `accuracy`, `mean_nodes`), `by_task` (list of per-task dicts), `by_size` (list of size-bin dicts), `tokens` (`prompt`, `completion`, `total`, `mean_total_per_problem`), `tool_calls`, `mean_agent_duration_s`, `errors`, `failures`, `rows`.
  - `summary.txt`: human-readable summary table.
  - `predictions.jsonl` (per-problem): `{"id": ..., "response": ...}`.
  - `scores.jsonl` (per-problem): `{"id": ..., "task": ..., "split": ..., "n_nodes": ..., "parsed": bool, "feasible": bool, "correct": bool, "value": ..., "note": ..., "answer_nodes": [...]}`.
- **Optimizer Outputs (`experiments/final/E3_optimizers/<opt>/`):**
  - `best_harness.json`, `candidates/round_XX.json`, `checkpoints/round_XX.json`, `history.jsonl` (round-by-round `round`, `train_accuracy`, `val_accuracy`, `best_val_accuracy`, `accepted`, `reason`, `proposal`, `tokens`, `candidate_hash`, `candidate_prompt_chars`, `total_tokens`), `optimization_summary.json`.
- **Aggregated Experiment CSVs (`experiments/final/E1_heldout/` & `E2_repeats/`):**
  - `summary.csv`: `harness,split,repeats,mean,std,min,max,n,wilson_lo,wilson_hi,flagged_runs` (or without `split,n,flagged_runs` in `E1_heldout`).
  - `summary_long.csv`: `harness,repeat,split,n,accuracy,parsed,feasible,errors,agent_error_rate,tokens`.
  - `gen_gap.csv`: `harness,repeat,delta_gen,std,small_mean,large_mean,n_small_runs,n_large_runs`.
  - `mcnemar.csv`: `harness_x,harness_y,split,repeat,n,acc_x,acc_y,a_only,b_only,p_value`.

### 6. Files Created / Modified in Task 1
- Created `./.venv_hypergraph/` (Python 3.12.12 isolated venv).
- Created `./PROGRESS_LOG.md`.
- Updated `./PROMPT.md` (marked Task 1 `[x]`).


---

## Task 2: Clone LLM4Hypergraph & Build Matched Scale Splits (2026-11-30)

### 1. Commands Executed
- `mkdir -p external && git clone https://github.com/iMoonLab/LLM4Hypergraph.git external/LLM4Hypergraph` (commit `1b1e123`)
- `./.venv_hypergraph/bin/pip install dhg` (installed `dhg==0.9.7`, `torch==2.15.0`, `scikit-learn==1.9.1`, `optuna==5.1.0`, etc. inside `./.venv_hypergraph`)
- `./.venv_hypergraph/bin/python scripts/build_hypergraph_data.py`
- `./.venv_hypergraph/bin/python -m graphharness.verify_data --data-dir data/hypergraph`
- `./.venv_hypergraph/bin/pytest tests/test_hypergraph_data.py -v` -> **7 passed in 13.77s**
- `./.venv_hypergraph/bin/pytest -q` -> **288 passed, 10 skipped in 68.62s**

### 2. Key Findings from LLM4Hypergraph Audit
- **Generators (`external/LLM4Hypergraph/hypergraph_generator_utils.py`, `hyper_graph.py`):**
  - Uses `dhg.random.hypergraph_Gnm(num_v, num_e, method="custom", prob_k_list=[2**(-k) for k in range(num_v - 1)])` (`hypergraph_high`) so hyperedge arities follow a realistic decaying high-order distribution (e.g., sizes 2–17 even at 300 nodes, avoiding uniform $n/2$-sized cliques).
  - `HyperGraph` wraps `dhg.Hypergraph` and provides `neighbor()`, `edges()`, `short_path()` (hyperedge-hop BFS/Dijkstra), `has_path()`, and `shuffleNode()`.
- **Task Definitions (`hypergraph_task.py`, `hypergraph_task_generator.py`):**
  - 14 core tasks across three families:
    - **Low-Order (8):** `hg_hyperedge_count`, `hg_vertex_count`, `hg_vertex_degree`, `hg_vertex_connection`, `hg_connected_vertices`, `hg_disconnected_vertices`, `hg_shortest_path`, `hg_reachability`.
    - **High-Order (5):** `hg_hyperedge_degree`, `hg_vertexset_connection`, `hg_vertexset_in_hyperedge`, `hg_hyperedge_in_hyperedge`, `hg_shared_vertices`.
    - **Isomorphism (1):** `hg_isomorphism` (note: upstream `IsomorphismRecognition` references a missing `test_isomo.HGSCKernel` module; our adapter verifies exact hypergraph isomorphism via bipartite vertex-hyperedge incidence graph isomorphism `nx.is_isomorphic` with vertex/hyperedge partition matching).
  - Note: `hypershape_tasks/RHG-data/RHG_10.txt` only contains 0–2 examples >=100 nodes for shape classes 2/4/6, so `hg_isomorphism` provides the scalable isomorphism benchmark across small/medium/large splits.
- **Text Encodings (`hypergraph_text_encoder.py`, `name_dictionaries.py`):**
  - Upstream `name_dictionaries.py` hardcodes `_INTEGER_NAMES = [str(i) for i in range(200)]`, which fails for >200 nodes (`test_large` up to 300 nodes).
  - Implemented `src/graphharness/hypergraph_encoding.py` supporting `N-Set`, `HO-Neigh`, and `N-Pair` cleanly for arbitrary vertex/hyperedge counts (`v0..v{n-1}`, `e0..e{m-1}`), including two-hypergraph `H`/`G` formatting for `hg_isomorphism`.
- **Schema Compatibility with `cs5624-project`:**
  - `record["graph"]` stores `"nodes"` (`["v0", ...]`), `"edges"` (pairwise clique expansion for NetworkX compatibility in `data_loader.to_graph` / `sandbox.py`), `"hyperedges"` (`[["v0", "v1", ...], ...]`), and `"hyperedge_names"` (`["e0", ...]`).
  - Two-hypergraph isomorphism records also set `"graphs": [H, G]` and `"graph_labels": ["H", "G"]`.
  - `HYPERGRAPH_TASKS` lives in `src/graphharness/hypergraph_tasks.py` and `tasks.get_task()` falls back to it, preserving `TASKS` / `SYNTHETIC_TASKS` unchanged so all 281 existing tests continue passing.

### 3. Dataset Splits Built (`./data/hypergraph/`)
Configured via `configs/hypergraph_splits.json` (`seed: 562410`, 14 tasks):
- `train_small.jsonl`: 210 problems (15/task), nodes 6–25, hyperedges 3–28, max arity 14
- `val_small.jsonl`: 140 problems (10/task), nodes 6–25, hyperedges 3–26, max arity 14
- `test_small_fresh.jsonl`: 140 problems (10/task), nodes 6–25, hyperedges 3–28, max arity 13
- `test_medium.jsonl`: 140 problems (10/task), nodes 30–80, hyperedges 14–87, max arity 17
- `test_large.jsonl`: 140 problems (10/task), nodes 100–292, hyperedges 52–290, max arity 15
- `manifest.json`: written with per-split counts, node ranges, and SHA-256 checksums; verified clean via `graphharness.verify_data`.

### 4. Files Created / Modified in Task 2
- Cloned `./external/LLM4Hypergraph/` (commit `1b1e123`).
- Created `./configs/hypergraph_splits.json`.
- Created `./src/graphharness/hypergraph_tasks.py`.
- Created `./src/graphharness/hypergraph_encoding.py`.
- Created `./scripts/build_hypergraph_data.py`.
- Created `./tests/test_hypergraph_data.py`.
- Created `./data/hypergraph/{train_small,val_small,test_small_fresh,test_medium,test_large}.jsonl` and `./data/hypergraph/manifest.json`.
- Modified `./src/graphharness/tasks.py` (`get_task` fallback to `HYPERGRAPH_TASKS`).
- Modified `./src/graphharness/verify_data.py` (`truth_text` support for hypergraph node-list tasks and `"length"` key).
- Updated `./PROGRESS_LOG.md` and `./PROMPT.md` (marked Task 2 `[x]`).


---

## Task 3: Implement & Smoke-Test Hypergraph Baselines (2026-11-30)

### 1. Implementation Summary
- **Sandbox Hypergraph Support (`src/graphharness/sandbox.py`):**
  - Updated `_PREAMBLE` (inherited by `_PREAMBLE_GRAPH_ONLY`) and `_PREAMBLE_NOLIB` to automatically expose `hyperedges`, `hyperedge_names`, and `hyperedge_map` (and `hyperedges1`, `hyperedges2`, `hyperedge_names1`, `hyperedge_names2`, `hyperedge_map1`, `hyperedge_map2` for two-hypergraph tasks, plus `G.graph["hyperedges"]` / `G.graph["hyperedge_map"]`) whenever `"hyperedges"` is present in `graph.json`. Existing pairwise graph records remain 100% unchanged.
- **Hypergraph Rendering, Summaries, & Baselines (`src/graphharness/agent.py`):**
  - Registered LLM4Hypergraph encodings (`N-Set`, `HO-Neigh`, `N-Pair`) as valid `Harness.graph_view` options, wired `render_graph` to `encode_hypergraph_record`, and updated `view_for` for `text_view_max_nodes`.
  - Updated `_summary_from_graph_json` so hypergraph records report vertex count, hyperedge count, hyperedge arity distribution (min/median/mean/max), vertex hyperedge-degree distribution, and isolated vertices without leaking answers; pairwise summaries are unchanged.
  - Updated `Harness.user_message` to provide hypergraph-appropriate instructions for both tool-disabled (`Tools are disabled...`) and Python-sandbox modes (`hyperedges`, `hyperedge_map`, `hyperedges1`/`hyperedges2`).
  - Added two built-in hypergraph baselines in `HARNESSES`:
    - `hg_baseline_a`: text-only LLM4Hypergraph baseline (`allow_tools=False`, `graph_view="N-Set"`, `rules=[]`, `max_steps=2`, `context_guard=True`).
    - `hg_baseline_b_v2`: hand-crafted Python sandbox harness (`allow_tools=True`, `graph_view="summary"`, `max_steps=8`, 10 hypergraph-adapted rules covering `hyperedges`/`hyperedge_map` vs pairwise `G`, hyperedge-hop BFS, set operations, bipartite incidence isomorphism check, formatting, and print-and-stop rules).

### 2. Commands Executed & Verification
- `./.venv_hypergraph/bin/pytest tests/test_hypergraph_baselines.py -v` -> **4 passed in 1.37s**
- `./.venv_hypergraph/bin/pytest -q` -> **292 passed, 10 skipped in 64.59s**
- Served local `qwen3-4b` (`/common/data/models/qwen--Qwen3-4B`, BF16, `max_model_len=16384`, `--default-chat-template-kwargs '{"enable_thinking": false}'`) via `module load vLLM/0.34.0` on `127.0.0.1:8070` (1x A30 GPU, logged to `experiments/final/E_hypergraph/logs/vllm_smoke.log`), then stopped cleanly after smoke tests (`0 MiB` GPU memory used).
- Ran 10-example diverse `val_small` smoke tests (spanning Low-Order, High-Order, and Isomorphism tasks and number/boolean/nodes answer kinds) via `./.venv_hypergraph/bin/python -m graphharness.runner`:
  - `hg_baseline_a` (`experiments/final/E_hypergraph/smoke/hg_baseline_a`, log `experiments/final/E_hypergraph/logs/smoke_baseline_a.log`):
    - **10/10 parsed (100.0%)**, **100.0% feasible**, **70.0% accuracy (7/10)**, **0 errors**, duration **14.8s**, total tokens **8,082**.
    - Misses: `hg_hyperedge_degree` (answered 2 vs 5), `hg_hyperedge_in_hyperedge` (False vs True), `hg_isomorphism` (False vs True).
  - `hg_baseline_b_v2` (`experiments/final/E_hypergraph/smoke/hg_baseline_b_v2`, log `experiments/final/E_hypergraph/logs/smoke_baseline_b_v2.log`):
    - **10/10 parsed (100.0%)**, **100.0% feasible**, **100.0% accuracy (10/10)**, **0 errors**, **13 sandbox tool calls** (`sandbox_network_isolated: true`), duration **8.1s**, total tokens **27,479** (`26,004` prompt + `1,475` completion).
    - Notable observation in `trajectories/hg_isomorphism__val_small__00000.json`: `hg_baseline_b_v2` checked hyperedge count, arity multiset, and degree multiset and printed `"yes"` with a comment noting a full bipartite check was skipped—which succeeded on the isomorphic example `00000` but leaves room for Task 5's optimizer to synthesize an exact bipartite isomorphism helper for non-isomorphic degree-matched pairs.
  - Confirmed valid `summary.json`, `summary.txt`, `run_config.json`, `predictions.jsonl`, `scores.jsonl`, and `trajectories/` under `experiments/final/E_hypergraph/smoke/{hg_baseline_a,hg_baseline_b_v2}/`.

### 3. Errors Encountered
- Initial `vllm serve --help` grep exited 1 because `vllm 0.34.0` uses grouped help (`--help=Frontend`); verified `--default-chat-template-kwargs '{"enable_thinking": false}'` via `--help=Frontend`. No errors during `pytest` or smoke test runs.

### 4. Files Created / Modified in Task 3
- Modified `./src/graphharness/sandbox.py` (hyperedge variables in `_PREAMBLE` and `_PREAMBLE_NOLIB`).
- Modified `./src/graphharness/agent.py` (LLM4Hypergraph views, hypergraph `graph_summary` and `user_message`, `HG_BASELINE_A`, `HG_BASELINE_B_V2`).
- Created `./tests/test_hypergraph_baselines.py`.
- Created `./experiments/final/E_hypergraph/smoke/{hg_baseline_a,hg_baseline_b_v2}/` (`run_config.json`, `summary.json`, `summary.txt`, `predictions.jsonl`, `scores.jsonl`, `trajectories/`).
- Created `./experiments/final/E_hypergraph/logs/{vllm_smoke.log,smoke_baseline_a.log,smoke_baseline_b_v2.log}`.
- Updated `./PROGRESS_LOG.md` and `./PROMPT.md` (marked Task 3 `[x]`).


---

## Task 4: Evaluate Baselines Across All Scales (2026-11-30)

### 1. Commands Executed
- Served local `qwen3-4b` (`/common/data/models/qwen--Qwen3-4B`, BF16, `max_model_len=32768`, `--gpu-memory-utilization 0.85`, `--max-num-seqs 16`, `--default-chat-template-kwargs '{"enable_thinking": false}'`) via `module load vLLM/0.34.0` on `127.0.0.1:8070` (1x A30 GPU, logged to `experiments/final/E_hypergraph/logs/vllm_baselines.log`), then stopped cleanly after evaluations (`0 MiB` GPU memory used).
- Evaluated `hg_baseline_a` and `hg_baseline_b_v2` on `test_small_fresh` (n=140), `test_medium` (n=140), and `test_large` (n=140) with `MODEL_PATH=/common/data/models/qwen--Qwen3-4B`, `GRAPH_HARNESS_MAX_MODEL_LEN=32768`, `--workers 8`, `--max-tokens 1024`, `--request-timeout 180`:
  - `./.venv_hypergraph/bin/python -m graphharness.runner --harness <H> --split <S> --data-dir data/hypergraph --workers 8 --model qwen3-4b --base-url http://127.0.0.1:8070/v1 --max-tokens 1024 --request-timeout 180 --out experiments/final/E_hypergraph/baselines/<H>/<S>`
- Computed Wilson 95% CIs, per-task breakdowns, and generalization gaps, saving `summary.csv`, `summary_by_task.csv`, and `gen_gap.csv` under `experiments/final/E_hypergraph/baselines/`.

### 2. Baseline Results & Generalization Gap

| Harness | Split | n | Parsed | Feasible | Accuracy (95% CI) | Errors | Tool Calls | Runtime | Total Tokens (Mean/Prob) |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|
| `hg_baseline_a` | `test_small_fresh` | 140 | 100.0% | 99.3% | **81.43%** [74.2%, 87.0%] | 0 | 0 | 69.8s | 103,119 (736.6) |
| `hg_baseline_a` | `test_medium` | 140 | 100.0% | 97.9% | **57.86%** [49.6%, 65.7%] | 0 | 0 | 105.9s | 278,552 (1,989.7) |
| `hg_baseline_a` | `test_large` | 140 | 97.1% | 97.1% | **50.71%** [42.5%, 58.9%] | 0 | 0 | 194.9s | 906,166 (6,472.6) |
| `hg_baseline_b_v2` | `test_small_fresh` | 140 | 100.0% | 100.0% | **91.43%** [85.6%, 95.0%] | 0 | 225 | 65.2s | 478,350 (3,416.8) |
| `hg_baseline_b_v2` | `test_medium` | 140 | 100.0% | 100.0% | **90.71%** [84.8%, 94.5%] | 0 | 187 | 47.0s | 390,849 (2,791.8) |
| `hg_baseline_b_v2` | `test_large` | 140 | 96.4% | 96.4% | **83.57%** [76.6%, 88.8%] | 0 | 212 | 204.2s | 737,591 (5,268.5) |

- **Small-to-Large Generalization Gap ($\Delta_{\text{gen}} = \text{Acc}_{\text{small}} - \text{Acc}_{\text{large}}$):**
  - `hg_baseline_a`: **+30.71 pp** (`81.43%` $\to$ `50.71%`); Small $\to$ Medium gap: **+23.57 pp** (`81.43%` $\to$ `57.86%`).
  - `hg_baseline_b_v2`: **+7.86 pp** (`91.43%` $\to$ `83.57%`); Small $\to$ Medium gap: **+0.71 pp** (`91.43%` $\to$ `90.71%`).

### 3. Per-Task Accuracy & Key Failure Observations
- **`hg_baseline_a` (`N-Set`, text-only):** 0 context overflows (`context_fallback=0`, `context_overflow=0`, max heuristic prompt tokens 15,009 on `test_large` with 32,768 window). Degrades sharply on counting, set-comparison, and multi-hop tasks as size grows (`test_small_fresh` $\to$ `test_medium` $\to$ `test_large`):
  - `hg_hyperedge_count`: 70% $\to$ 30% $\to$ 10%
  - `hg_disconnected_vertices`: 80% $\to$ 10% $\to$ 0%
  - `hg_shortest_path`: 50% $\to$ 50% $\to$ 10%
  - `hg_hyperedge_in_hyperedge`: 80% $\to$ 50% $\to$ 20%
  - `hg_connected_vertices`: 70% $\to$ 50% $\to$ 30%
  - `hg_hyperedge_degree`: 70% $\to$ 50% $\to$ 40%
  - `hg_shared_vertices`: 70% $\to$ 40% $\to$ 40%
  - `hg_vertex_degree`: 100% $\to$ 60% $\to$ 50%
  - `hg_isomorphism`: 60% $\to$ 30% $\to$ 50%
- **`hg_baseline_b_v2` (Python sandbox + 10 hand-crafted rules):** Achieves 100% on 9/14 tasks on `test_small_fresh` and 10/14 tasks on `test_medium`, and 90–100% on 9/14 tasks on `test_large`, with clear remaining gaps for Task 5 optimization:
  - `hg_isomorphism`: **50% $\to$ 60% $\to$ 40%** (false positives/negatives when the model skips full bipartite vertex-hyperedge incidence isomorphism or writes incorrect graph construction).
  - `hg_vertexset_in_hyperedge`: **60% $\to$ 80% $\to$ 70%** and `hg_hyperedge_in_hyperedge`: **90% $\to$ 60% $\to$ 70%** (subset/containment check errors).
  - `hg_disconnected_vertices` on `test_large`: **40%** (parsed **50%**; 5/10 failures had `no prediction` because the sandbox printed the ~190-vertex list, then the model's `<answer>[...]</answer>` output hit the 1,024-token generation limit before closing `</answer>` and looped until `max_steps=8`, as observed in `trajectories/hg_disconnected_vertices__test_large__00000.json`; plus 1 off-by-1 error each on `test_small_fresh` and `test_large`, and 2 on `test_medium`).
  - `hg_vertex_connection` on `test_large`: **70%** (vs 100% on small and medium).

### 4. Errors Encountered
- No runtime or runner errors (`errors=0` across all 6 evaluation runs).

### 5. Files Created / Modified in Task 4
- Created `./experiments/final/E_hypergraph/baselines/hg_baseline_a/{test_small_fresh,test_medium,test_large}/` (`run_config.json`, `summary.json`, `summary.txt`, `predictions.jsonl`, `scores.jsonl`, `trajectories/`).
- Created `./experiments/final/E_hypergraph/baselines/hg_baseline_b_v2/{test_small_fresh,test_medium,test_large}/` (`run_config.json`, `summary.json`, `summary.txt`, `predictions.jsonl`, `scores.jsonl`, `trajectories/`).
- Created `./experiments/final/E_hypergraph/baselines/{summary.csv,summary_by_task.csv,gen_gap.csv}`.
- Created `./experiments/final/E_hypergraph/logs/vllm_baselines.log` and `baselines_{hg_baseline_a,hg_baseline_b_v2}_{test_small_fresh,test_medium,test_large}.log`.
- Updated `./PROGRESS_LOG.md` and `./PROMPT.md` (marked Task 4 `[x]`).


---

## Task 5: Run Harness Optimizer on Small Hypergraphs (2026-11-30)

### 1. Optimizer Hypergraph Compatibility Fixes
- Audited `src/graphharness/optimizer.py` and `src/graphharness/meta_harness.py` before launching optimization:
  - Fixed `format_example()` in `src/graphharness/optimizer.py` to preserve hypergraph answer keys (`"nodes"`, `"degree"`, `"exists"`) alongside existing pairwise keys (`"path"`, `"cycle"`, `"clique"`, `"representatives"`, `"length"`, `"size"`, `"count"`, `"diameter"`, `"reachable"`), preventing `EXPECTED: {}` in critic prompts on 11/14 hypergraph tasks.
  - Added `CRITIC_SYSTEM_HYPERGRAPH` and `--critic-style hypergraph` in `src/graphharness/optimizer.py` (showing per-task batch accuracy and allowing `"summary"`/`"N-Set"`/`"HO-Neigh"`/`"N-Pair"` views).
  - Added `META_SYSTEM_HYPERGRAPH`, `--critic-style`, `--freeze-graph-view`, `--example-select`, `--max-examples`, `--critic-max-tokens`, `--max-preamble-chars`, `--tasks`, `load_pool`, and Python `compile(...)` syntax validation for `tool_preamble` in `src/graphharness/meta_harness.py`.
  - Added `test_hypergraph_optimizer_format_and_meta_validation` in `tests/test_hypergraph_baselines.py` and ran `./.venv_hypergraph/bin/pytest tests/test_optimizer.py tests/test_hypergraph_baselines.py -v` -> **20 passed in 1.31s** (and re-verified **20 passed in 1.35s** post-optimization).

### 2. Commands Executed
- Served local `qwen3-4b` (`/common/data/models/qwen--Qwen3-4B`, BF16, `max_model_len=32768`, `--gpu-memory-utilization 0.85`, `--max-num-seqs 16`, `--default-chat-template-kwargs '{"enable_thinking": false}'`) via `module load vLLM/0.34.0` on `127.0.0.1:8070` (1x A30 GPU, logged to `experiments/final/E_hypergraph/logs/vllm_opt.log`), then stopped cleanly (`0 MiB` GPU memory used). Note: running separate `qwen2.5-7b` + `qwen3-4b` vLLM instances simultaneously exceeds 24 GB A30 VRAM, so `qwen3-4b` served as both actor and critic.
- Ran **Meta-Harness** (6 rounds strictly on `train_small` [4/task = 56/round] and `val_small` [10/task = 140], starting from `hg_baseline_b_v2`):
  - `./.venv_hypergraph/bin/python -m graphharness.meta_harness --start hg_baseline_b_v2 --train-split train_small --val-split val_small --data-dir data/hypergraph --rounds 6 --train-per-task 4 --val-per-task 10 --max-steps 8 --workers 8 --critic-style hypergraph --example-select balanced --max-examples 12 --freeze-graph-view --critic-max-tokens 2048 --max-preamble-chars 4000 --model qwen3-4b --base-url http://127.0.0.1:8070/v1 --max-tokens 1024 --request-timeout 180 --cache experiments/final/E_hypergraph/optimized/cache.sqlite --out experiments/final/E_hypergraph/optimized/meta_harness` (logged to `experiments/final/E_hypergraph/logs/opt_meta_harness.log`).
- Ran **SkillOpt** (6 rounds strictly on `train_small` / `val_small`, starting from `hg_baseline_b_v2`):
  - `./.venv_hypergraph/bin/python -m graphharness.optimizer --start hg_baseline_b_v2 --train-split train_small --val-split val_small --data-dir data/hypergraph --rounds 6 --train-per-task 4 --val-per-task 10 --max-steps 8 --workers 8 --critic-style hypergraph --example-select balanced --max-examples 12 --freeze-graph-view --critic-max-tokens 2048 --model qwen3-4b --base-url http://127.0.0.1:8070/v1 --max-tokens 1024 --request-timeout 180 --cache experiments/final/E_hypergraph/optimized/cache.sqlite --out experiments/final/E_hypergraph/optimized/skillopt` (logged to `experiments/final/E_hypergraph/logs/opt_skillopt.log`).
- Promoted the higher-scoring Meta-Harness outputs (`best_harness.json`, `history.jsonl`, `meta_summary.json`, `candidates/`, `checkpoints/`) to `./experiments/final/E_hypergraph/optimized/`.

### 3. Optimization Results & Diff Analysis
- **Meta-Harness (`optimized/meta_harness/` -> promoted to `optimized/`):**
  - `val_small` ($n=140$): **91.43%** (`0.9143`, Round 0) $\to$ **95.00%** (`0.9500`, Round 3 ACCEPT) $\to$ **96.43%** (`0.9643`, Round 6 ACCEPT, **+5.00 pp**).
  - Total tokens: **4,109,637**; wall-clock duration: **441.6s**.
  - Round summary:
    - Round 1: `train=0.875`, rejected (`tool_preamble syntax error` caught before val eval).
    - Round 2: `train=0.875`, `val=0.8714`, rejected (set-helper draft).
    - Round 3: `train=0.9286`, `val=0.9500` (**ACCEPT**; added `is_vertex_in_hyperedge_set`, `get_disconnected_vertices`, `check_vertexset_connection`).
    - Round 4: `train=0.9286`, `val=0.9429`, rejected.
    - Round 5: `train=0.9107`, `val=0.9357`, rejected.
    - Round 6: `train=0.9286`, `val=0.9643` (**ACCEPT**; appended `is_isomorphic`).
- **SkillOpt (`optimized/skillopt/`):**
  - `val_small` ($n=140$): **91.43%** (`0.9143`, Round 0) $\to$ **92.14%** (Round 1 ACCEPT) $\to$ **92.86%** (Round 2 ACCEPT) $\to$ **93.57%** (`0.9357`, Round 5 ACCEPT, **+2.14 pp**).
  - Total tokens: **4,556,917**; wall-clock duration: **552.8s**.
  - Edit: extended `system_prompt` with `"Focus on hyperedge-hop BFS, set containment, and bipartite isomorphism for large hypergraphs."`; kept all 10 rules unchanged (`tool_preamble=""`).
- **Diff (`hg_baseline_b_v2` vs. `experiments/final/E_hypergraph/optimized/best_harness.json`):**
  - `system_prompt`, `rules` (10 rules), `graph_view` (`"summary"`), `allow_tools` (`true`), `tool_backend` (`"python"`), and execution limits remain identical to `hg_baseline_b_v2`.
  - `tool_preamble` changed from `""` to a 4-function Python helper library injected into every sandbox execution (and shown to the agent under `Helper code already loaded in the sandbox:`):
    1. `is_vertex_in_hyperedge_set(vertex, hyperedges)` — membership scan across hyperedges.
    2. `get_disconnected_vertices(v, hyperedges, nodes)` — collects all vertices sharing a hyperedge with `v` and returns `sorted([node for node in nodes if node != v and node not in connected])`.
    3. `check_vertexset_connection(hyperedges, set1, set2)` — checks whether any hyperedge contains both `set1` and `set2` (`set1.issubset(hyperedge) and set2.issubset(hyperedge)`).
    4. `is_isomorphic(h1, h2)` — checks vertex/hyperedge counts, hyperedge size multiset, builds bipartite vertex-hyperedge incidence graphs `G1`, `G2` in `networkx`, and returns `nx.is_isomorphic(G1, G2)`. (Note for Task 6/7 evaluation: `is_isomorphic` passes `h1['nodes']`/`h1['hyperedges']` dicts, duplicates the `len(h)` check instead of checking vertex degrees explicitly, adds bipartite edges without `G1.add_nodes_from(nodes1)` or explicit `kind` node attribute, and `get_disconnected_vertices` uses lexicographic `sorted(...)`; Task 6 will test whether these evolved helpers transfer cleanly or exhibit edge-case gaps on medium/large hypergraphs.)

### 4. Errors Encountered
- Round 1 of Meta-Harness generated a syntax error in `tool_preamble` (`networkx.bipartite.convert Bipartite Graph`), which was cleanly caught by the new `compile(...)` validation in `validate_meta` without wasting a validation evaluation. No runtime or runner errors occurred.

### 5. Files Created / Modified in Task 5
- Modified `./src/graphharness/optimizer.py` (`format_example` hypergraph answer keys, `CRITIC_SYSTEM_HYPERGRAPH`, `--critic-style hypergraph`).
- Modified `./src/graphharness/meta_harness.py` (`META_SYSTEM_HYPERGRAPH`, `--critic-style`, `--freeze-graph-view`, `--example-select`, `--max-examples`, `--critic-max-tokens`, `--max-preamble-chars`, `--tasks`, `compile` syntax check in `validate_meta`).
- Modified `./tests/test_hypergraph_baselines.py` (added `test_hypergraph_optimizer_format_and_meta_validation`).
- Created `./experiments/final/E_hypergraph/optimized/` (`best_harness.json`, `history.jsonl`, `meta_summary.json`, `candidates/`, `checkpoints/`, `cache.sqlite`, `meta_harness/`, `skillopt/`).
- Created `./experiments/final/E_hypergraph/logs/{vllm_opt.log,opt_meta_harness.log,opt_skillopt.log}`.
- Updated `./PROGRESS_LOG.md` and `./PROMPT.md` (marked Task 5 `[x]`).


---

## Task 6: Evaluate Optimized Harness on Unseen Large Hypergraphs (2026-11-30)

### 1. Commands Executed
- Served local `qwen3-4b` (`/common/data/models/qwen--Qwen3-4B`, BF16, `max_model_len=32768`, `--gpu-memory-utilization 0.85`, `--max-num-seqs 16`, `--seed 31`, `--default-chat-template-kwargs '{"enable_thinking": false}'`) via `module load vLLM/0.34.0` on `127.0.0.1:8070` (1x A30 GPU, logged to `experiments/final/E_hypergraph/logs/vllm_eval.log`), then stopped cleanly (`0 MiB` GPU memory used).
- Evaluated the frozen Meta-Harness checkpoint (`experiments/final/E_hypergraph/optimized/best_harness.json`, `hg_baseline_b_v2-meta-meta`) across 3 repeats (`rep1`, `rep2`, `rep3`) on `test_small_fresh` ($n=140$), `test_medium` ($n=140$), and `test_large` ($n=140$):
  - `./.venv_hypergraph/bin/python -m graphharness.runner --harness experiments/final/E_hypergraph/optimized/best_harness.json --split <S> --data-dir data/hypergraph --workers 8 --model qwen3-4b --base-url http://127.0.0.1:8070/v1 --max-tokens 1024 --request-timeout 180 --no-resume --out experiments/final/E_hypergraph/eval_optimized/rep<R>/<S>`
- Evaluated `experiments/final/E_hypergraph/optimized/skillopt/best_harness.json` (`hg_skillopt`, `rep1`) on `test_small_fresh`, `test_medium`, and `test_large` with the identical runner flags under `experiments/final/E_hypergraph/eval_skillopt/rep1/<S>`.
- Ran `rep2` and `rep3` for `hg_baseline_b_v2` and `hg_baseline_a` under `experiments/final/E_hypergraph/repeats/<H>/rep<R>/<S>` (keeping Task 4's `baselines/<H>/<S>` untouched as `rep1`) so all three primary harnesses have matched $k=3$ repeats (matching `E2_repeats`).
- Wrote and ran `./.venv_hypergraph/bin/python scripts/aggregate_hypergraph.py` to compute Wilson 95% CIs, repeat mean/std/min/max, small-to-large generalization gaps, per-task breakdowns, and exact two-sided McNemar tests (`experiments/final/E_hypergraph/{summary.csv,summary_long.csv,summary_by_task.csv,gen_gap.csv,mcnemar.csv}`).

### 2. Multi-Scale Evaluation & Generalization Gap (`k=3` Repeats)

| Harness | `test_small_fresh` (Mean ± Std, 95% CI) | `test_medium` (Mean ± Std, 95% CI) | `test_large` (Mean ± Std, 95% CI) | $\Delta_{\text{gen}}$ (Small $-$ Large) | $\Delta_{\text{gen}}$ (Small $-$ Medium) |
|---|---|---|---|---:|---:|
| `hg_baseline_a` ($k=3$) | **81.90%** ± 0.67% [75.0%, 87.6%] | **57.62%** ± 0.34% [49.6%, 65.7%] | **51.19%** ± 0.67% [43.2%, 59.6%] | **+30.71 pp** ± 0.55 pp | +24.29 pp |
| `hg_baseline_b_v2` ($k=3$) | **90.71%** ± 1.01% [84.8%, 94.5%] | **90.71%** ± 0.00% [84.8%, 94.5%] | **81.67%** ± 1.78% [74.2%, 87.0%] | **+9.05 pp** ± 1.18 pp | 0.00 pp |
| `hg_skillopt` ($k=1$) | **92.86%** [87.4%, 96.1%] | **92.14%** [86.5%, 95.6%] | **82.14%** [75.0%, 87.6%] | **+10.71 pp** | +0.71 pp |
| `hg_optimized` ($k=3$) | **95.48%** ± 0.34% [91.0%, 98.0%] | **93.33%** ± 0.67% [88.2%, 96.6%] | **88.57%** ± 0.00% [82.2%, 92.8%] | **+6.90 pp** ± 0.19 pp | +2.14 pp |

- **Key Takeaways:**
  - `hg_optimized` outperforms both baselines at every scale (+4.76 pp / +2.62 pp / +6.90 pp over `hg_baseline_b_v2` on Small / Medium / Large; +13.57 pp / +35.71 pp / +37.38 pp over `hg_baseline_a`) with `errors=0` across all 9 runs and reduces the small-to-large generalization gap from **+9.05 pp** (`hg_baseline_b_v2`) and **+30.71 pp** (`hg_baseline_a`) down to **+6.90 pp**.
  - On `hg_isomorphism`, the Meta-Harness `is_isomorphic` helper lifts accuracy from **50.0% / 66.7% / 40.0%** (`hg_baseline_b_v2`) to **100.0% / 100.0% / 100.0%** (`hg_optimized`) across Small, Medium, and Large hypergraphs.
  - On `hg_disconnected_vertices`, `hg_optimized` reaches **100.0%** on Small and Medium (vs. 90.0% and 80.0% for `hg_baseline_b_v2`), while on `test_large` all three tool-using harnesses remain bottlenecked at **40–50%** (`parsed=50%` on `hg_disconnected_vertices` due to `max_tokens=1024` generation truncation when printing ~200 vertex IDs inside `<answer>[...]</answer>`).
  - `hg_vertexset_in_hyperedge` remains a notable failure mode even for `hg_optimized` (**50.0% / 80.0% / 60.0%** on Small / Medium / Large), slightly below `hg_baseline_b_v2` on Small/Large (`56.7% / 80.0% / 70.0%`) because `tool_preamble` provided `is_vertex_in_hyperedge_set` (single-vertex check) rather than a vertex-set containment helper.

### 3. McNemar's Test Summary (`experiments/final/E_hypergraph/mcnemar.csv`)
- **`hg_optimized` vs. `hg_baseline_a`:** Statistically significant across every scale and repeat ($p \le 0.0033$ on `test_small_fresh`, $p \le 1.9 \times 10^{-11}$ on `test_medium`, $p \le 2.2 \times 10^{-10}$ on `test_large`; across all 420 independent problems using 3-repeat majority vote: `a_only=141, b_only=18`, $p = 7.59 \times 10^{-25}$).
- **`hg_optimized` vs. `hg_baseline_b_v2`:**
  - `test_small_fresh` ($n=140$): `rep1` $p=0.1094$ (`8 vs 2`), `rep2` $p=0.2668$ (`9 vs 4`), `rep3` **$p=0.0039$** (`9 vs 0`), majority $p=0.1094$ (`8 vs 2`).
  - `test_medium` ($n=140$): `rep1` $p=0.1250$ (`6 vs 1`), `rep2` $p=0.5078$ (`6 vs 3`), `rep3` $p=0.5078$ (`6 vs 3`), majority $p=0.4531$ (`5 vs 2`).
  - `test_large` ($n=140$): `rep1` $p=0.1435$ (`12 vs 5`), `rep2` **$p=0.0072$** (`17 vs 4`), `rep3` $p=0.0636$ (`14 vs 5`), majority $p=0.0636$ (`14 vs 5`).
  - **`all_scales` majority vote ($n=420$):** `a_only=27, b_only=9`, **$p = 0.00393$**.

### 4. Errors Encountered
- Initial `vllm` daemon launch using `exec vllm ...` exited 127 because `module load vLLM/0.34.0` defines `vllm` as a bash function; resolved by invoking `vllm serve ...` directly. No runtime or evaluation errors occurred (`errors=0` across all 21 new evaluation runs).

### 5. Files Created / Modified in Task 6
- Created `./scripts/aggregate_hypergraph.py`.
- Created `./experiments/final/E_hypergraph/eval_optimized/rep{1,2,3}/{test_small_fresh,test_medium,test_large}/` (`run_config.json`, `summary.json`, `summary.txt`, `predictions.jsonl`, `scores.jsonl`, `trajectories/`).
- Created `./experiments/final/E_hypergraph/eval_skillopt/rep1/{test_small_fresh,test_medium,test_large}/`.
- Created `./experiments/final/E_hypergraph/repeats/{hg_baseline_a,hg_baseline_b_v2}/rep{2,3}/{test_small_fresh,test_medium,test_large}/`.
- Created `./experiments/final/E_hypergraph/{summary.csv,summary_long.csv,summary_by_task.csv,gen_gap.csv,mcnemar.csv}`.
- Created `./experiments/final/E_hypergraph/logs/vllm_eval.log`, `eval_optimized_rep*`, `eval_skillopt_rep1_*`, and `repeats_*` logs.
- Updated `./PROGRESS_LOG.md` and `./PROMPT.md` (marked Task 6 `[x]`).


---

## Task 7: Generate Figures & Final Hypergraph Results Report (2026-11-30)

### 1. Commands Executed
- Created and ran `./scripts/make_hypergraph_figures.py` via `./.venv_hypergraph/bin/python scripts/make_hypergraph_figures.py` to generate publication-quality `.pdf` and `.png` figures from `summary.csv`, `gen_gap.csv`, `summary_by_task.csv`, and split `summary.json` files.
- Inspected failure trajectories (`eval_optimized/rep1/*/trajectories/*.json` and `baselines/hg_baseline_b_v2/*/trajectories/*.json`) and `experiments/final/{E2_repeats,E3_optimizers}` / `experiments/RESULTS.md` to ground the failure-mode analysis and pairwise comparison.
- Verified non-empty completeness of all files and directories under `./experiments/final/E_hypergraph/` via Python assertion checks (16 top-level/figure/optimizer artifacts, 5 aggregated CSVs with exact row counts, and all 32 evaluation run directories containing `run_config.json`, `summary.json`, `summary.txt`, `predictions.jsonl`, `scores.jsonl`).

### 2. Key Findings Documented in `RESULTS_HYPERGRAPH.md`
- **Scaling & Generalization Gap:** `hg_optimized` (Meta-Harness `tool_preamble` evolution) reaches **95.48% ± 0.34%** (Small), **93.33% ± 0.67%** (Medium), and **88.57% ± 0.00%** (Large), reducing the Small-to-Large generalization gap $\Delta_{\text{gen}}$ from **+30.71 pp** (`hg_baseline_a`) and **+9.05 pp** (`hg_baseline_b_v2`) to **+6.90 pp ± 0.19 pp** (pooled 420-problem majority-vote McNemar $p = 0.00393$ vs. `hg_baseline_b_v2`, $p = 7.59 \times 10^{-25}$ vs. `hg_baseline_a`).
- **Observed Failure Modes:**
  1. `hg_baseline_b_v2` `hg_isomorphism` (`50.0% / 66.7% / 40.0%`) suffered from hallucinated `networkx.algorithms.bipartite` APIs and degree-only shortcuts, both eliminated (`100.0%` across all scales and repeats) by Meta-Harness's `is_isomorphic(h1, h2)` helper.
  2. `hg_vertexset_in_hyperedge` (`50.0% / 80.0% / 60.0%` for `hg_optimized`) and `hg_vertexset_connection` suffered `NameError` on unquoted vertex symbols (`{v3, v17, v18}`), followed by silent integer coercion (`{3, 17, 18}` vs. `'v3'` strings), because `tool_preamble` lacked a vertex-set containment helper.
  3. `hg_hyperedge_in_hyperedge` (`100.0% / 60.0% / 70.0%`) suffered from asymmetric `i < j` subset loops missing `E_j.issubset(E_i)`.
  4. `hg_disconnected_vertices` on `test_large` (`50.0%` acc / `50.0%` parsed) hit `max_tokens=1024` truncation while serializing ~190 vertex strings inside `<answer>[...]</answer>`, despite correct sandbox output.
- **Comparison to Pairwise Findings (`experiments/RESULTS.md` & `E2_repeats`/`E3_optimizers`):** Unlike pairwise optimization where prompt-only edits stalled or rejected all candidates, co-evolving executable `tool_preamble` helpers via Meta-Harness delivered significant cross-scale transfer on hypergraphs; meanwhile, large-scale failures shifted from NP-hard timeout/approximation collapse (`max_clique`, `diameter`) to $O(n)$ answer-token truncation and string-vs-int type mismatches.

### 3. Errors Encountered
- Initial figure layout had minor legend/error-bar text overlaps in `hypergraph_accuracy_vs_size.png` and `hypergraph_accuracy_by_task.png`; fixed legend positioning and bar text offset (`v + s + 1.4`) and re-verified both PNGs visually.

### 4. Files Created / Modified in Task 7
- Created `./scripts/make_hypergraph_figures.py`.
- Created `./experiments/final/E_hypergraph/figures/hypergraph_accuracy_vs_size.{pdf,png}` (33,437 / 254,603 bytes).
- Created `./experiments/final/E_hypergraph/figures/hypergraph_accuracy_by_task.{pdf,png}` (48,496 / 372,957 bytes).
- Created `./experiments/final/E_hypergraph/RESULTS_HYPERGRAPH.md` (20,873 bytes).
- Updated `./PROGRESS_LOG.md` and `./PROMPT.md` (marked Task 7 `[x]`).


---

## Task 8: Compare Against Original Paper Results (Feng et al., ICLR 2025) & Rank Best Configurations (2026-11-30)

### 1. Implementation & Verification
- Extended `./src/graphharness/hypergraph_encoding.py` to support **all 7 LLM4Hypergraph hypergraph languages** (`N-Set`, `HO-Neigh`, `HO-Inc`, `Inc-Mat`, `N-Pair`, `LO-Inc`, `Adj-Mat`) without the 200-node limit, handling both single- and two-hypergraph records (`H`/`G`).
- Created `./src/graphharness/paper_baselines.py` codifying:
  - All **35 published `(Framework, Language)` configurations** from Feng et al. (ICLR 2025, `arXiv:2410.10083`, Tables 2 & 3 on `Qwen-Long`, 5–20 vertex synthetic hypergraphs).
  - Faithful prompt-mode transforms (`zero_hyper_cot` using Hyper-COT v3, `few_shot`, `cot`, `cot_hyper_bag` using 2 deterministic task-matched toy 6–7 vertex demonstrations + Hyper-BAG construction cue).
- Wired `paper_prompt_mode` into `Harness` (`./src/graphharness/agent.py`, preserving backward compatibility for all existing harness hashes) and registered 6 paper comparison harnesses (`hg_paper_zero_hyper_cot_ho_inc`, `hg_paper_zero_hyper_cot_ho_neigh`, `hg_paper_zero_hyper_cot_n_set`, `hg_paper_cot_hyper_bag_ho_inc`, `hg_paper_cot_hyper_bag_n_set`, `hg_paper_zero_hyper_cot_lo_inc`).
- Added `./tests/test_hypergraph_paper_comparison.py` and verified `./.venv_hypergraph/bin/pytest tests/test_hypergraph_paper_comparison.py tests/test_hypergraph_baselines.py -v` -> **9 passed in 1.55s**.
- Updated `./run_ralph.sh` circuit breaker to halt cleanly only after Task 8 is checked `[x]` and no unchecked `- [ ]` tasks remain in `./PROMPT.md`.

### 2. Head-to-Head Evaluation Commands Executed
- Served local `qwen3-4b` (`/common/data/models/qwen--Qwen3-4B`, BF16, `max_model_len=32768`, `--gpu-memory-utilization 0.85`, `--max-num-seqs 16`, `--seed 31`, `--default-chat-template-kwargs '{"enable_thinking": false}'`) via `module load vLLM/0.34.0` on `127.0.0.1:8070` (logged to `experiments/final/E_hypergraph/logs/vllm_paper_cmp.log`), then stopped cleanly (`0 MiB` GPU memory used).
- Evaluated all 6 paper configurations across `test_small_fresh` ($n=140$), `test_medium` ($n=140$), and `test_large` ($n=140$) (18 runs = 2,520 problems, `errors=0` across every run):
  - `./.venv_hypergraph/bin/python -m graphharness.runner --harness <CFG> --split <S> --data-dir data/hypergraph --workers 8 --model qwen3-4b --base-url http://127.0.0.1:8070/v1 --max-tokens 1024 --request-timeout 180 --out experiments/final/E_hypergraph/paper_configs/<CFG>/<S>`
- Wrote and ran `./.venv_hypergraph/bin/python scripts/compare_paper_results.py` to rank all configurations, compute paired exact McNemar tests, and generate `PAPER_COMPARISON.md`, CSVs, and `figures/paper_vs_ours_comparison.{pdf,png}`.

### 3. Configuration Rankings & Paper Comparison Summary
- **Original Paper (`Qwen-Long`, 5–20 vertices, 35 text-only configs across 14 shared tasks):**
  - **#1 Paper Config:** `ZERO-HYPER-COT + HO-Inc` = **85.11%** (14-task avg; **81.50%** 15-task avg; Low-Order **87.28%**, High-Order **88.10%**, Isomorphism **52.8%**).
  - **#2 Paper Config:** `ZERO-HYPER-COT + HO-Neigh` = **80.64%** (14-task avg; **56.4%** Isomorphism).
  - **#3 Paper Config:** `COT-HYPER-BAG + HO-Inc` = **79.24%** (14-task avg); **#4:** `COT-HYPER-BAG + N-Set` = **78.80%** (**79.36%** 15-task avg).
  - **`ZERO-SHOT + N-Set`** (`hg_baseline_a` counterpart) = **74.26%** (14-task avg).
- **Head-to-Head on `Qwen3-4B-Instruct-2507` (All 10 Evaluated Configurations, 420 held-out problems across Small / Medium / Large):**
  1. **`hg_optimized` (Meta-Harness + Sandbox + `tool_preamble`):** **92.46%** overall (**95.48%** Small / **93.33%** Medium / **88.57%** Large, $\Delta_{\text{gen}} = +6.90$ pp, **5,150.4** mean tok/prob, **0** overflows, **100.0%** Isomorphism across all scales) — **BEST CONFIGURATION OVERALL AND AT EVERY SCALE**.
  2. `hg_skillopt` (SkillOpt + Sandbox): **89.05%** overall (**92.86%** / **92.14%** / **82.14%**).
  3. `hg_baseline_b_v2` (Sandbox + 10 rules): **87.70%** overall (**90.71%** / **90.71%** / **81.67%**).
  4. `hg_paper_zero_hyper_cot_ho_inc` (Paper #1 config on 4B): **73.57%** overall (**85.00%** / **74.29%** / **61.43%**, 4 context overflows on `test_large`, **6,989.1** mean tok/prob).
  5. `hg_paper_zero_hyper_cot_ho_neigh` (Paper #2 config on 4B): **71.43%** overall (**85.71%** / **67.14%** / **61.43%**, 2 overflows on `test_large`).
  6. `hg_paper_zero_hyper_cot_n_set`: **65.24%** overall (**80.00%** / **63.57%** / **52.14%**).
  7. `hg_paper_cot_hyper_bag_ho_inc`: **63.57%** overall (**75.00%** / **64.29%** / **51.43%**, 4 overflows on `test_large`).
  8. `hg_baseline_a` (`ZERO-SHOT + N-Set`, $k=3$): **63.57%** overall (**81.90%** / **57.62%** / **51.19%**).
  9. `hg_paper_zero_hyper_cot_lo_inc` (Low-Order language): **59.29%** overall (**61.43%** / **59.29%** / **57.14%**, 2 overflows on `test_large`).
  10. `hg_paper_cot_hyper_bag_n_set`: **57.62%** overall (**75.00%** / **55.00%** / **42.86%**).
- **Significance (`hg_optimized` vs. best paper config `hg_paper_zero_hyper_cot_ho_inc` on `Qwen3-4B`):**
  - Pooled across all 420 problems: **92.62%** majority vs. **73.57%** (`102 wins / 22 losses`, McNemar $p = 1.66 \times 10^{-13}$); `test_small_fresh`: $p = 5.93 \times 10^{-3}$; `test_large`: **88.57%** vs. **61.43%** (`48 wins / 10 losses`, $p = 4.52 \times 10^{-7}$).
  - Even on `Small` (6–25 vertices, larger than the paper's 5–20 vertex synthetic set), `hg_optimized` with a 4B model beats `Qwen-Long`'s published best (**95.48%** vs. **85.11%**, **+10.37 pp**) and resolves Isomorphism Recognition (**100.0%** vs. **52.8%**).

### 4. Errors Encountered
- Initial `compare_paper_results.py` draft hit a `KeyError: 'n'` when reading `mcnemar()` output; fixed to compute `n`, `acc_a`, `acc_b` directly from paired outcomes. Zero runner or vLLM errors across all 18 evaluation runs (`errors=0`).

### 5. Files Created / Modified in Task 8
- Modified `./src/graphharness/hypergraph_encoding.py` (added `HO-Inc`, `LO-Inc`, `Inc-Mat`, `Adj-Mat`).
- Created `./src/graphharness/paper_baselines.py`.
- Modified `./src/graphharness/agent.py` (added `paper_prompt_mode` and 6 `hg_paper_*` harnesses).
- Created `./tests/test_hypergraph_paper_comparison.py`.
- Created `./scripts/compare_paper_results.py`.
- Created `./experiments/final/E_hypergraph/paper_configs/<cfg>/<split>/` (18 evaluation directories).
- Created `./experiments/final/E_hypergraph/{PAPER_COMPARISON.md,paper_published_35configs.csv,paper_comparison_summary.csv,paper_comparison_by_split.csv,paper_comparison_by_task.csv,paper_comparison_mcnemar.csv}`.
- Created `./experiments/final/E_hypergraph/figures/paper_vs_ours_comparison.{pdf,png}`.
- Updated `./run_ralph.sh`, `./README.md`, `./experiments/README.md`, `./experiments/final/RESULTS_INDEX.md`, `./experiments/final/E_hypergraph/RESULTS_HYPERGRAPH.md`, `./PROGRESS_LOG.md`, and `./PROMPT.md` (marked Task 8 `[x]`).


---

## Task 8: Compare Against Original Paper Results (Feng et al., ICLR 2025) & Rank Best Configurations (2026-11-30)

### 1. Implementation & Verification
- **All 7 LLM4Hypergraph Languages (`src/graphharness/hypergraph_encoding.py`):**
  - Extended encoders to cover all 7 paper languages: High-Order (`N-Set`, `HO-Neigh`, `HO-Inc`, `Inc-Mat`) and Low-Order (`N-Pair`, `LO-Inc`, `Adj-Mat`) without the upstream 200-node limit.
- **Paper Prompting Modes & Harnesses (`src/graphharness/paper_baselines.py`, `src/graphharness/agent.py`):**
  - Added `paper_prompt_mode` (`""`, `"zero_hyper_cot"`, `"few_shot"`, `"cot"`, `"cot_hyper_bag"`), deterministic 2-shot toy hypergraph demonstrations disjoint from `data/hypergraph/*`, and built-in paper harnesses: `hg_paper_zero_hyper_cot_ho_inc`, `hg_paper_zero_hyper_cot_ho_neigh`, `hg_paper_zero_hyper_cot_n_set`, `hg_paper_cot_hyper_bag_ho_inc`, `hg_paper_cot_hyper_bag_n_set`, `hg_paper_zero_hyper_cot_lo_inc`.
  - Codified all 35 published `Qwen-Long` configurations (5 frameworks $\times$ 7 languages, 5–20 nodes, Tables 2 & 3 of Feng et al., ICLR 2025) in `PAPER_QWEN_LONG_RESULTS` and `summarize_paper_configs()`.
- **Unit Tests (`tests/test_hypergraph_paper_comparison.py`):**
  - `./.venv_hypergraph/bin/pytest tests/test_hypergraph_paper_comparison.py tests/test_hypergraph_baselines.py tests/test_hypergraph_data.py -v` -> **16 passed in 15.41s**.
  - `./.venv_hypergraph/bin/pytest -q` -> **297 passed, 10 skipped in 70.36s**.

### 2. Commands Executed
- Evaluated all 6 representative paper configurations on `Qwen3-4B-Instruct-2507` (`/common/data/models/qwen--Qwen3-4B`, BF16, `max_model_len=32768`, `--gpu-memory-utilization 0.85`, `--max-num-seqs 16`, `--seed 31`, `--default-chat-template-kwargs '{"enable_thinking": false}'`) across `test_small_fresh`, `test_medium`, and `test_large` (18 runs, `errors=0`, `0 MiB` GPU memory left after stopping vLLM):
  - `./.venv_hypergraph/bin/python -m graphharness.runner --harness <cfg> --split <sp> --data-dir data/hypergraph --workers 8 --model qwen3-4b --base-url http://127.0.0.1:8070/v1 --max-tokens 1024 --request-timeout 180 --out experiments/final/E_hypergraph/paper_configs/<cfg>/<sp>`
- Fixed `compute_mcnemar_vs_best()` in `scripts/compare_paper_results.py` (computing `n`, `best_acc`, `other_acc` from paired IDs since `graphharness.stats.mcnemar` returns `{"a_only", "b_only", "p_value"}`) and polished legend placement / headroom in `make_comparison_figure()`.
- Ran `./.venv_hypergraph/bin/python scripts/compare_paper_results.py`.

### 3. Overall Ranking (`Qwen3-4B-Instruct-2507`, 420 Problems Across 3 Scales)

| Rank | Configuration | Family | $k$ | Small (6–25n) | Medium (30–80n) | Large (100–292n) | Overall | $\Delta_{\text{gen}}$ (S$-$L) | McNemar $p$ vs. `hg_optimized` (All) |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| **1** | **`hg_optimized`** | Ours (Meta-Harness + Sandbox) | 3 | **95.48%** | **93.33%** | **88.57%** | **92.46%** | +6.90 pp | — |
| 2 | `hg_skillopt` | Ours (SkillOpt + Sandbox) | 1 | 92.86% | 92.14% | 82.14% | 89.05% | +10.71 pp | `1.353e-02` |
| 3 | `hg_baseline_b_v2` | Ours (Sandbox + 10 rules) | 3 | 90.71% | 90.71% | 81.67% | 87.70% | +9.05 pp | `3.933e-03` |
| 4 | `hg_paper_zero_hyper_cot_ho_inc` | Paper #1 (`ZERO-HYPER-COT + HO-Inc`) | 1 | 85.00% | 74.29% | 61.43% | 73.57% | +23.57 pp | `1.660e-13` |
| 5 | `hg_paper_zero_hyper_cot_ho_neigh` | Paper #2 (`ZERO-HYPER-COT + HO-Neigh`) | 1 | 85.71% | 67.14% | 61.43% | 71.43% | +24.29 pp | `1.349e-16` |
| 6 | `hg_paper_zero_hyper_cot_n_set` | Paper (`ZERO-HYPER-COT + N-Set`) | 1 | 80.00% | 63.57% | 52.14% | 65.24% | +27.86 pp | `3.750e-22` |
| 7 | `hg_paper_cot_hyper_bag_ho_inc` | Paper #3 (`COT-HYPER-BAG + HO-Inc`) | 1 | 75.00% | 64.29% | 51.43% | 63.57% | +23.57 pp | `7.691e-23` |
| 8 | `hg_baseline_a` | Paper (`ZERO-SHOT + N-Set`) | 3 | 81.90% | 57.62% | 51.19% | 63.57% | +30.71 pp | `7.590e-25` |
| 9 | `hg_paper_zero_hyper_cot_lo_inc` | Paper Low-Order (`ZERO-HYPER-COT + LO-Inc`) | 1 | 61.43% | 59.29% | 57.14% | 59.29% | +4.29 pp | `1.440e-29` |
| 10 | `hg_paper_cot_hyper_bag_n_set` | Paper #4 (`COT-HYPER-BAG + N-Set`) | 1 | 75.00% | 55.00% | 42.86% | 57.62% | +32.14 pp | `6.714e-29` |

- **Original Paper #1 (`Qwen-Long`, 5–20 nodes):** `ZERO-HYPER-COT + HO-Inc` = **85.11%** across the 14 shared tasks (**81.50%** across all 15 tasks; Isomorphism = **52.8%**).
- **Winner & Insights:** `hg_optimized` wins #1 overall and at every scale, beating the best re-evaluated paper configuration (`hg_paper_zero_hyper_cot_ho_inc`) by **+18.89 pp** overall (**+10.48 pp** Small, **+19.05 pp** Medium, **+27.14 pp** Large; $p = 1.66 \times 10^{-13}$) and beating `Qwen-Long`'s published 5–20 node best by **+10.37 pp** on Small (`95.48%` vs. `85.11%`) while lifting `hg_isomorphism` from `20–60%` (text-only) to **100.0%** across all scales. `HO-Inc` and `HO-Neigh` also incurred 4 and 2 `context_overflow` failures respectively on `test_large` due to quadratic/incidence prompt growth, whereas `hg_optimized` had `0` overflows.

### 4. Errors Encountered
- Initial `scripts/compare_paper_results.py` run hit `KeyError: 'n'` in `compute_mcnemar_vs_best()` because `graphharness.stats.mcnemar()` returns `{"a_only", "b_only", "p_value"}`; fixed and re-ran cleanly.

### 5. Files Created / Modified in Task 8
- Created/Modified `./src/graphharness/hypergraph_encoding.py`, `./src/graphharness/paper_baselines.py`, `./src/graphharness/agent.py`.
- Created `./tests/test_hypergraph_paper_comparison.py`.
- Created/Fixed `./scripts/compare_paper_results.py`.
- Created `./experiments/final/E_hypergraph/paper_configs/*/{test_small_fresh,test_medium,test_large}/` (18 runs) and `./experiments/final/E_hypergraph/logs/{vllm_paper_cmp.log,paper_*.log}`.
- Created `./experiments/final/E_hypergraph/PAPER_COMPARISON.md`, `./experiments/final/E_hypergraph/figures/paper_vs_ours_comparison.{pdf,png}`, and `./experiments/final/E_hypergraph/{paper_published_35configs,paper_comparison_summary,paper_comparison_by_split,paper_comparison_by_task,paper_comparison_mcnemar}.csv`.
- Updated `./experiments/final/E_hypergraph/RESULTS_HYPERGRAPH.md` (added Section 8 & updated Section 9 Artifact Index).
- Updated `./PROGRESS_LOG.md` and `./PROMPT.md` (marked Task 8 `[x]`).
