# Qwen3-14B on vLLM (ARC)

Serves `/common/data/models/qwen--Qwen3-14B` (BF16) with vLLM as an OpenAI-compatible
endpoint inside a Slurm job, with **thinking mode disabled server-side**
(`--default-chat-template-kwargs '{"enable_thinking": false}'`). No client change or
extra flag is needed: responses contain no `<think>` blocks (verified).

## Use in a job

```bash
source scripts/qwen14b/env.sh      # modules, venv, HF_HOME, PYTHONPATH, MODEL_PATH, SERVED_NAME
source scripts/qwen14b/common.sh   # start_vllm / stop_vllm / vllm_throughput, exports MODEL_ARGS
start_vllm "$OUT/logs/vllm.log"    # [max_model_len], default 32768; exits the job on failure
python -m graphharness.runner ... $MODEL_ARGS
stop_vllm
```

`MODEL_ARGS` = `--model qwen3-14b --base-url http://127.0.0.1:$PORT/v1 --max-tokens 768 --request-timeout 300`.
Inside a Slurm job the port is derived from the job id (20000 + id % 20000), so several
jobs on one node do not collide. Override with `PORT`, `MAX_TOKENS`, `REQUEST_TIMEOUT`,
`GPU_MEMORY_UTILIZATION` (0.90), `MAX_NUM_SEQS` (32), `VLLM_EXTRA_ARGS`.

## Smoke test

```bash
cd /home/zarzees5075/cs5624-qwen14b
sbatch -M tinkercliffs scripts/qwen14b/smoke.sbatch
```

Worked on **Tinkercliffs, `a100_normal_q`, QOS `tc_a100_normal_short`** (A100-SXM4-80GB,
1 GPU, 8 CPU, 64G). It started right away on 2026-11-22. The L40S queue (Falcon) and
B200 queue (Owl) showed start times 9-15 h out, and H200 was about 2 days out.
To check before you submit, run `sbatch -M <cluster> -p <part> --qos=<qos> --test-only ...`.
L40S 48GB should also fit (28 GB weights, KV cache about 12 GB at 0.90), but it is untested.

## Versions

Venv: `/projects/psgroup/zarzees5075/venv-vllm` (Python 3.12.13). Full freeze is in
`/projects/psgroup/zarzees5075/venv-vllm-freeze.txt`.
vllm 0.34.0, torch 2.14.0+cu130, transformers 5.22.2, flashinfer-python 0.7.3,
module `cuda13.1/toolkit/13.1.1`. Caches: HF_HOME, VLLM_CACHE_ROOT (torch.compile)
and FlashInfer are under `/projects/psgroup/zarzees5075/`.
graphharness is installed editable from this worktree, and PYTHONPATH also points at `$REPO/src`.

## Measured (A100 80GB, baseline_b_v2)

| run | problems | workers | wall | accuracy |
|---|---|---|---|---|
| E0 smoke, test_small, `--limit-per-task 2 --max-steps 8` | 10 (5 tasks x 2) | 8 | 20 s | 10/10 |
| test_small, `--limit-per-task 20` | 100 | 32 | 56 s | 99% |
| test_medium, `--limit-per-task 8` | 40 | 32 | 36 s | 97.5% |

- Server startup: 251 s cold (first torch.compile), **95 s warm** (compile cache on /projects).
  Total smoke job: 4 min 48 s.
- Throughput with 32 concurrent workers: mean generation 243 tok/s and peak 550 tok/s,
  with prompt throughput around 900 tok/s (from vLLM's 10 s log intervals). A single
  stream is about 35-77 tok/s.
- Estimate: about **6,000 problems/h on test_small** and **4,000/h on test_medium**
  with `--workers 32`. Expect fewer on large or stress graphs, which have longer prompts.
  Budget about 2 min of server startup per job.
