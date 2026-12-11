# CS 5624 Final Project: Harnesses for LLM Graph Reasoning on Large Graphs

**Team:** Md Zarzees Uddin Shah Chowdhury, Samin Rahman Khan, Abdullah Al Noman, Bikash Kumar Paul (Virginia Tech, CS 5624, Fall 2026).
**Report:** [`latex_final_report/report.pdf`](latex_final_report/report.pdf) (source: [`report.tex`](latex_final_report/report.tex), ACL format).

An LLM agent answers graph questions (shortest path, connected components, cycle
check, diameter, maximum clique, reachability) by writing and running Python code
in a sandbox. The *harness* is everything around the model: the system prompt,
rules, tools, step and time limits. We ask:

1. Why do standard harnesses fail on large graphs (500–2,000 nodes), and can a
   hand-written harness fix this? Our scale-aware harness **S** reaches 100% on
   2,000-node graphs with Qwen3-14B, versus 74.7–77.6% for the baselines.
2. Can automatic harness optimizers (SkillOpt, GEPA, RRSI, Meta-Harness, EvoSkill)
   find such fixes, and what data should they validate on? They only help when
   validated on larger (100–300 node) graphs: GEPA and RRSI reach 87–90%.
3. Do the results carry over to other models (Qwen3-4B/32B, Gemma-4-12B,
   Mistral-Small-24B, gpt-oss-20b/120b), routers, program writing and hypergraphs?

No model is trained. All models are served with vLLM and run at temperature 0.

**To read the harnesses** (the prompts and rules each model received), open
[`harnesses/README.md`](harnesses/README.md): one page per harness in the report (A, B, B v2,
S, the S ablations, every optimized harness for each optimizer, validation set and seed, and
the router specialists), with the full system message and what changed compared with A.
Regenerate with `PYTHONPATH=src python scripts/export_harnesses.py`.

## Where things are (report section → code)

| Report part | Code | Results |
|---|---|---|
| Data generation, splits, exact solvers, scoring (§ Dataset) | `src/graphharness/generators.py`, `build_data.py`, `tasks.py`, `evaluate_answer.py`; configs in `configs/`; manifests in `data/` | splits are rebuilt, not stored (see below) |
| Benchmark adapters (GraphArena, GraphQA) | `src/graphharness/grapharena_adapter.py`, `graphqa_adapter.py`, `bench_full.py` | `results/qwen3-14b/harness_study/E6_bench_full` |
| Agent loop and harnesses A, B, B v2, S (§ Baselines, § Our approach) | `src/graphharness/agent.py` (`BASELINE_A`, `BASELINE_B`, `BASELINE_B_V2`, `BASELINE_C_SCALE` = S); **readable copies of every harness: [`harnesses/`](harnesses/README.md)** | `results/qwen3-14b/harness_study/E16_scale`, `E18_big_splits`, `E12_ablation` |
| Sandbox (network off, optional NetworkX block, check helpers); C sandbox | `src/graphharness/sandbox.py`, `csandbox.py` | `E15_tool_ladder`, `E22_lang_lib` |
| Running a harness over a split | `src/graphharness/runner.py` | — |
| Optimizers | `src/graphharness/optimizer.py` (SkillOpt, RRSI), `gepa.py`, `evoskill.py`, `meta_harness.py` | `E3_optimizers`, `E19_optimizer_seeds`, `E4_evoskill` |
| Proxies for ranking harnesses | `src/graphharness/rubric_proxy.py`, `scripts/final/e5_*.py`, `scripts/bk/e20_*.py` | `E20_proxy`, `experiments/final/E5_proxy` |
| Specialists, routers, decomposition | `src/graphharness/router.py`, `learned_router.py`, `scripts/bk/` | `E21_router`, `E17_decomp` |
| Other models | `scripts/xmodel/` | `results/<model>/` |
| Program writing (HDA) | `hda_pipeline/` | `results/*/hda` |
| Hypergraphs (Noman) | `src/graphharness/hypergraph_encoding.py`, `hypergraph_tasks.py`, `paper_baselines.py`, `scripts/build_hypergraph_data.py`, `aggregate_hypergraph.py`, `make_hypergraph_figures.py`, `compare_paper_results.py`, `configs/hypergraph_splits.json` | — |
| Statistics (CIs, paired tests, size regression) | `analysis/scripts/stats_final.py`, `src/graphharness/stats.py` | `analysis/stats/` (`STATS_SUMMARY.md`) |
| Error analysis (100 failures, E001–E100) | `analysis/scripts/error_sample.py`, `error_summary.py` | `analysis/error_analysis/` |
| Paper figures | `latex_final_report/scripts/make_paper_figures.py` | `latex_final_report/figs/paper/` |
| Tests | `tests/` | — |

Each experiment folder under `results/qwen3-14b/harness_study/` has a README;
`results/qwen3-14b/harness_study/PLAN.md` lists every experiment (E1–E22).
`experiments/` holds the earlier Qwen3-4B runs (`experiments/final/`, see its README).

## Setup

```bash
python3 -m venv .venv            # Python >= 3.10 && source .venv/bin/activate
pip install -r requirements.txt
pip install -e .                      # or: export PYTHONPATH=$PWD/src
```

Model serving needs vLLM 0.34 and a GPU. On VT ARC, `scripts/qwen14b/README.md`
explains the environment, how each Slurm job starts its own vLLM server, and a
smoke test. Some scripts contain absolute ARC paths (`/home/...`, `/projects/...`);
change `REPO`, `MODEL_PATH` and the venv path in `scripts/qwen14b/env.sh` for another machine.

## Reproducing

```bash
# 1. Rebuild all splits (CPU, ~1 min) and check them against the committed manifests.
#    The gh3 splits (data/gh3/) are committed because their generator is not in the repo. Their
#    manifest_*.json hashes predate the overlap filter (scripts/qwen14b/filter_overlap.py), so check
#    them with: (cd data/gh3 && sha256sum -c SHA256SUMS)
bash scripts/qwen14b/build_data.sh

# 2. Tests (the 13 hypergraph tests also need LLM4Hypergraph and dhg, see below)
PYTHONPATH=src python -m pytest -q tests

# Steps 3-4 need a GPU and a vLLM server; steps 1, 2 and 5 run on a CPU.
# 3. Run one harness on one split against a running vLLM server
python -m graphharness.runner --harness baseline_c_scale --split test_stress30 \
    --model qwen3-14b --base-url http://localhost:8000/v1 --out results/demo --workers 8

# 4. The report's experiments as Slurm jobs (14B), e.g.
sbatch scripts/qwen14b/run_e18_big_splits.sbatch    # harnesses on large30/stress30
sbatch scripts/qwen14b/run_e19_optimize.sbatch      # optimizers, 3 seeds
sbatch scripts/qwen14b/run_e19_eval.sbatch

# 5. Statistics, tables and figures used in the report, from the committed per-problem scores
PYTHONPATH=src python analysis/scripts/stats_final.py   # add --B 2000 for a faster run
python latex_final_report/scripts/make_paper_figures.py
```

Not in git: the generated data splits (rebuilt by step 1), the original GraphArena/GraphQA
files (needed only to rebuild `data/bench/` for the real-benchmark runs) and the raw program-writing
traces (per-iteration `log.jsonl` and model-written `solution`/`.cpp` files under
`results/*/hda` and `experiments/hda`); the summaries and per-problem scores are kept.

The hypergraph data needs a local clone of LLM4Hypergraph
(`external/LLM4Hypergraph`, not included) and the `dhg` package.

## Credits

We reimplemented the optimizers from their papers (SkillOpt, GEPA, RRSI,
Meta-Harness, EvoSkill); no code was copied. Benchmarks: GraphArena, GraphQA,
LLM4Hypergraph (Feng et al., ICLR 2025). Libraries: NetworkX, SciPy,
statsmodels, matplotlib, vLLM. Code was written with help from Claude Code and
checked by the team (see the AI disclosure in the report).
