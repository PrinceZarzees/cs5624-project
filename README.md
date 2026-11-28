# CS 5624: Harness Optimization for Graph Reasoning (branch `zarzees/experiments`)

Does a harness (prompt, rules, tools and limits around an LLM) tuned on small
graphs keep working on large graphs (up to 2000 nodes)?

This branch is Zarzees's adaptation of the team workflow, run with
**Qwen3-14B** and **Gemma-4-12B-it**. The Qwen3-4B results and the HDA paper
draft (Samin) live on `master` and on Samin's branch. The plan is to combine the
branches' results later.

**Start here: [`analysis/PROGRESS_REPORT.pdf`](analysis/PROGRESS_REPORT.pdf)**,
a plain-language summary of what has been done and found.

## Layout

```text
results/                    one folder per model; only results and their harness definitions
  qwen3-14b/
    harness_study/          14B rerun of the project + large-graph fixes (E1–E18)
                            README.md = start page, PLAN.md = every experiment, LAYOUT.md = folders
    gh3/                    general harness without a graph library (tracks t1–t5, final runs)
                            PLAN.md, per-track STATUS.md / JOBS.md, notes/
  gemma-4-12b/
    gh3_crossmodel/         gh3 harnesses run unchanged on Gemma (runs/ + JOBS.md)
    gh3_hda/                Gemma-written solver programs (programs/, runs/, scores/)

analysis/                   everything that combines results across experiments/models
  PROGRESS_REPORT.pdf       the report (source: progress_report.md)
  compare_4b_14b/           4B-vs-14B SUMMARY.md, NEW_EXPERIMENTS.md, tables/, figures/, csv/
  scripts/                  compare_4b_14b/, summarize_new.py, gh3_aggregate.py, make_report_pdf.py

src/graphharness/           the library: tasks, generators, scorer, harness/agent loop, sandbox, optimizers
tests/                      pytest suite
scripts/                    job scripts: qwen14b/ (harness study), gh3/ (gh3 tracks), final/ (shared helpers)
data/, configs/             split configs and manifests (split .jsonl files are rebuilt, not stored)
hda_pipeline/, report/, project_proposal/   team code, paper drafts and proposal (shared with master)
```

## Quick start (VT ARC)

```bash
# environment + vLLM serving: see scripts/qwen14b/README.md
bash scripts/qwen14b/build_data.sh                     # rebuild every split (CPU, seconds)
PYTHONPATH=src python -m pytest -q tests               # 2 known failures need scipy

# run an experiment (example: scale-aware harness, repeat 1)
sbatch -M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short \
  --export=ALL,REPS=1 scripts/qwen14b/run_e16_scale.sbatch

# summarize
python analysis/scripts/summarize_new.py               # -> analysis/compare_4b_14b/NEW_EXPERIMENTS.md
python analysis/scripts/gh3_aggregate.py results/qwen3-14b/gh3/final/runs
python analysis/scripts/gh3_aggregate.py results/gemma-4-12b/gh3_crossmodel/runs
```

Notes:
- **No network for model code.** Model-written code runs with no network access
  (`GRAPH_HARNESS_SANDBOX_NETWORK`, see `src/graphharness/sandbox.py`).
- **Old paths inside run outputs.** Run outputs (`summary.json`, `run_config.json`,
  `scores.jsonl`) still contain the paths they were run from
  (`experiments/qwen3_14b/...`, `experiments/gh3/...`). Those folders are now
  `results/qwen3-14b/harness_study/` and `results/qwen3-14b/gh3/`.
- **Rebuilding the 4B-vs-14B comparison** (`analysis/scripts/compare_4b_14b/run_all.py`)
  needs the 4B result folders from `master` (`experiments/final`, `experiments/qwen3_4b_*`,
  `experiments/review_tool_access`). The generated tables are already in
  `analysis/compare_4b_14b/`.
- **Large artifacts stay on ARC.** Step-by-step trajectories, response caches and
  logs are not in git; they are on ARC under
  `/home/zarzees5075/cs5624-zarzees/results/`.
- **Full code documentation** (data generation, scoring, harness CLI) is in the
  `README.md` on `master`.
