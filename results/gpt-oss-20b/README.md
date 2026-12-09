# gpt-oss-20b (cross-model study, R1/R2/R4)

A third model family for the final report. Same protocol as Qwen3-14B: temperature 0,
32k context, 8 tool steps, 30 s per code run, 16 KB output cap, 768 output tokens per
turn, model code runs with no network. gpt-oss always reasons; effort is set to low (below).

**Model-specific settings** (scripts/xmodel/model_env.sh), all found in the smoke test
(`smoke/`, job 1059645):
- `reasoning_effort: "low"` in every request. With 768 output tokens no reply was cut off
  (max 172 tokens on 16 probe prompts); `medium` cut off 2/16.
- gpt-oss does not write ```python blocks; it calls its native python tool, which vLLM
  drops when the request declares no tool (first smoke: every reply empty, 0/20).
  So every actor request declares one function tool, `run_python(code)` (the protocol
  text already names a `run_python` tool), vLLM runs with
  `--enable-auto-tool-choice --tool-call-parser openai`, and the client turns the tool
  call into the ```python block the agent loop expects (`_tool_calls_as_text` in
  `src/graphharness/models.py`). The harness text is unchanged.
- The optimizer critic gets `reasoning_effort: "low"` and no tool
  (`GRAPH_HARNESS_CRITIC_EXTRA_BODY`).
- MXFP4 weights (as released), 1x A30-24GB on Falcon.
- Smoke results: harness A 20/20 on test_small_fresh (4/task); S 5/6 on stress30 (1/task).

| Folder | What | Script |
|---|---|---|
| `scaling/<harness>/<split>/rep<R>/` | R1: A, B, B v2, S (`baseline_c_scale`, fixed check helpers) on test_small_fresh, test_medium, test_large30, test_stress30; 3 repeats | `scripts/xmodel/run_eval.sbatch` |
| `transfer/<harness>_q14b/<split>/rep<R>/` | R4: 14B-optimized SkillOpt(A, medium val) and RRSI(A, medium val), unchanged; test_small_fresh, test_stress30; 3 repeats | same |
| `optimizers/skillopt_baseline_a_<small\|valmed>_s<seed>/` | R2: SkillOpt from A with gpt-oss as actor AND critic; small val (val, 150) vs medium val (val_medium, 100); seeds 5624, 5625 | `scripts/xmodel/optimize.sbatch` |
| `optimized/<optimizer run>/<split>/rep<R>/` | R2 test evals of each optimizer output (test_small_fresh, test_large30, test_stress30; 3 repeats). An `UNCHANGED` file means no edit was accepted (harness = A) | `run_eval.sbatch` |
| `smoke/` | 20-problem smoke test + output-budget probe | `scripts/xmodel/smoke.sbatch` |
| `logs/` | vLLM server logs | |

Job ids: `JOBS.md`. Submit: `bash scripts/xmodel/submit_all.sh gptoss "r1 r4 r2"` (resumable).

*30 splits have 6 tasks (incl. reachability); for 5-task numbers comparable with the
14B/32B tables, drop reachability.

Aggregate (mean +- sd over repeats, per harness x split, 5-task and 6-task):

    python scripts/xmodel/aggregate.py results/gpt-oss-20b
