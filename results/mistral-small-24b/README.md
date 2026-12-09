# Mistral-Small-3.1-24B-Instruct-2503 (cross-model study, R1/R2/R4)

A third model family for the final report. Same protocol as Qwen3-14B: temperature 0,
32k context, 8 tool steps, 30 s per code run, 16 KB output cap, 768 output tokens per
turn, model code runs with no network. Thinking: n/a (no thinking mode).

**Model-specific settings** (scripts/xmodel/model_env.sh): vLLM loads the official Mistral
format (`--tokenizer-mode mistral --config-format mistral --load-format mistral`), with
no image input. BF16, 1x A100-80GB on Tinkercliffs for all runs.
Smoke test (`smoke/job9380949`): harness A 19/20 on test_small_fresh (4/task); S 5/6 on stress30
(1/task); replies are plain ```python blocks, none cut off at 768 tokens (16 probe prompts).

| Folder | What | Script |
|---|---|---|
| `scaling/<harness>/<split>/rep<R>/` | R1: A, B, B v2, S (`baseline_c_scale`, fixed check helpers) on test_small_fresh, test_medium, test_large30, test_stress30; 3 repeats | `scripts/xmodel/run_eval.sbatch` |
| `transfer/<harness>_q14b/<split>/rep<R>/` | R4: 14B-optimized SkillOpt(A, medium val) and RRSI(A, medium val), unchanged; test_small_fresh, test_stress30; 3 repeats | same |
| `optimizers/skillopt_baseline_a_<small\|valmed>_s<seed>/` | R2: SkillOpt from A with Mistral as actor AND critic; small val (val, 150) vs medium val (val_medium, 100); seeds 5624, 5625 | `scripts/xmodel/optimize.sbatch` |
| `optimized/<optimizer run>/<split>/rep<R>/` | R2 test evals of each optimizer output (test_small_fresh, test_large30, test_stress30; 3 repeats). An `UNCHANGED` file means no edit was accepted (harness = A) | `run_eval.sbatch` |
| `smoke/` | 20-problem smoke test + output-budget probe | `scripts/xmodel/smoke.sbatch` |
| `logs/` | vLLM server logs | |

Job ids: `JOBS.md`. Submit: `bash scripts/xmodel/submit_all.sh mistral "r1 r4 r2"` (resumable).

*30 splits have 6 tasks (incl. reachability); for 5-task numbers comparable with the
14B/32B tables, drop reachability.

Aggregate (mean +- sd over repeats, per harness x split, 5-task and 6-task):

    python scripts/xmodel/aggregate.py results/mistral-small-24b
