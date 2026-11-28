# Brief for gh3 track agents (read fully before starting)

## Where you are

- Repo/worktree: `/home/zarzees5075/cs5624-qwen14b` (branch `zarzees/qwen3-14b`).
  Work only here. Do NOT commit, push, or use `git stash` (other agents share
  this worktree and the stash). Do not delete other tracks' files.
- Python env: `source scripts/qwen14b/env.sh` (venv with vLLM, graphharness
  installed editable, PYTHONPATH=src). CPU-only work (analysis, unit tests,
  harness rendering) runs on the login node; anything that calls the model
  runs in a Slurm GPU job.
- Study plan and data: `results/qwen3-14b/gh3/PLAN.md` (read it). Split groups:
  `scripts/gh3/splits.sh`.

## Running the model (GPU jobs)

Generic evaluation job (starts a Qwen3-14B vLLM server, runs harnesses x splits x reps):

```bash
sbatch -M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short \
  --job-name=gh3_<track>_<short> \
  --export=ALL,HARNESSES="results/qwen3-14b/gh3/<track>/harnesses/x.json",SPLITS="val val_medium gh3_dev_large",REPS="1",OUT_ROOT=results/qwen3-14b/gh3/<track>/runs \
  scripts/gh3/eval.sbatch
# Falcon (L40S 48GB) also works:  sbatch -M falcon -p l40s_normal_q --qos=fal_l40s_normal_short ...
```

- Results: `$OUT_ROOT/<harness file stem>/<split>/rep<R>/` with `summary.json`
  (overall/by_task accuracy, tokens, errors), `scores.jsonl` (per problem:
  correct/feasible/note), `predictions.jsonl`, and `trajectories/` (full
  message history per problem; kept when TRAJ=1, the default).
- Table: `python analysis/scripts/gh3_aggregate.py results/qwen3-14b/gh3/<track>/runs [--by-task]`.
- Server start costs ~2-4 min per job, so batch several harnesses into one job.
  Rough speed with 32 workers: ~4-6k small problems/h, far fewer on 500-2000-node graphs.
  `LIMIT_PER_TASK=N` gives quick sub-samples.
- Concurrency: at most **4 of your jobs queued or running at a time**. Prefer
  the cluster your track was assigned; use the other only if yours is queued.
- Waiting: run a background Bash loop, e.g.
  `while squeue -M tinkercliffs -j <id> -h | grep -q .; do sleep 60; done; tail -5 <log>`
  with run_in_background, and continue other work until it notifies you.
  Logs: `results/qwen3-14b/gh3/logs/<job-name>_<jobid>.out`.
- If a run ends with `err>0` (infrastructure errors, not wrong answers),
  resubmit the same command; finished runs are skipped and partial ones resume.
- vLLM server for a different model: set `MODEL_PATH=/common/data/models/<dir>` and
  `SERVED_NAME=<name>` in `--export`. A separate critic model needs its own server
  (second GPU, `--gres=gpu:2`, and `CUDA_VISIBLE_DEVICES` per server) or an H200.

## Harness format

`Harness` dataclass in `src/graphharness/agent.py` (read `Harness`,
`system_message`, `user_message`, `run_agent`). Harness JSON examples:
`results/qwen3-14b/gh3/harnesses/baselines/*.json`. Render a harness prompt on the
login node with
`python -c "from graphharness.cli_common import harness_from_arg as h; x=h('path.json'); print(x.system_message())"`.
Sandbox code (what the model's Python sees, helpers like `save_answer`,
`check_*`): `src/graphharness/sandbox.py`. Task definitions and scorers:
`src/graphharness/tasks.py`.

Baseline references (dev splits, 3 reps) will appear in
`results/qwen3-14b/gh3/baselines/runs/` (job started by the coordinator):
`baseline_a_py_nolib`, `baseline_b_v2_py_nolib`, `baseline_c_scale_nolib`
(no-library start point), `ref_fullnx_c_scale` (full NetworkX ceiling).

## Rules

1. Setting: NetworkX blocked (`"block_networkx": true`), no network. Do not
   loosen sandbox limits beyond what a harness may set (tool_timeout_s <= 60,
   memory_mb <= 4096, max_steps <= 16) unless your track says otherwise.
2. Develop ONLY on train/dev splits: `train`, `gh3_train_big`,
   `gh3_train_medium` (failure analysis, training), `val`, `val_medium`,
   `gh3_dev_large` (selection). **Never run or read test splits**
   (`test_*`, `gh3_unseen_*`, `grapharena_*`, `graphqa_*`). Do not open the
   unseen-task data files or tailor a harness to a specific unseen task.
3. Code: only additive, default-off changes, so existing harnesses behave
   exactly as before. Keep `python -m pytest -q` passing (2 pre-existing
   failures need scipy: test_grapharena_ged_mcs_tsp_adapter, test_ged_known_mapping).
   Edit only the files your track owns (listed in your task). Make each edit
   complete in one write; other tracks' jobs import this code when they start.
4. Use 2-3 reps (or more problems) before calling a difference real; report
   the sd over reps. Report negative results too.
5. Keep everything reproducible: every job command goes into
   `results/qwen3-14b/gh3/<track>/JOBS.md`.

## Deliverables (in `results/qwen3-14b/gh3/<track>/`)

- `REPORT.md`: question, what you tried (in order), dev results tables
  (from aggregate.py), what helped and what did not, cost (tokens/problem,
  time), open problems. Plain, clear English, short sentences.
- `FINALISTS.json`: up to 3 entries `{"path": ..., "tier": "knowledge" | "code",
  "reason": ...}`, chosen on dev results only.
- `JOBS.md`: every sbatch command you ran, with job ids.
- Your final message: under 300 words: best dev numbers vs
  `baseline_c_scale_nolib`, the finalists, key findings, any code you changed.
