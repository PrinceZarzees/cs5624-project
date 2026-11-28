# T4 components: status (2026-11-24, jobs submitted, nothing measured yet)

## Done
- Code (additive, default-off, hashes unchanged): new `Harness` fields
  `max_tokens`, `enable_thinking`, `plan_first`, `example_trajectory`,
  `text_view_max_nodes`, `n_samples`/`vote`/`sample_temperature`, `nolib_hint`
  in `src/graphharness/agent.py`; vote/thinking counts in
  `runner._meta_counts`. Documented in `FIELDS.md` (copy into REPORT.md).
  Tests: `tests/test_t4_components.py` (18 tests); full `pytest -q`: 282 passed,
  only the 2 known scipy failures.
- Thinking mode checked on a real job (smoke 938341, val): vLLM returns
  `<think>...</think>` inside `content` (no reasoning parser). `split_thinking`
  strips it, so trajectories keep only the visible part. Cost: about 3k completion
  tokens and about 140 s for a 20-node components problem.
- Harness variants: `make_harnesses.py` writes them. `a_*` = baseline_a_py_nolib
  (A, the main base after the coordinator update) + one factor. `t4_no_*` = C
  minus one flag. Worked examples (on the training problem
  diameter/gh3_train_medium/00002, run in the real sandbox):
  `example_diameter_plain.txt` (for A) and `example_diameter.txt` (C helpers).
- Analysis script: `analysis/analyze.py` (effects vs base with se, cost,
  per-task; `--sc` re-votes the sc5 runs offline: majority/verified/retry,
  k=1..5, and an oracle).
- Seen in baseline C (coordinator runs): the model prints a 5-item preview
  (`path[:5]`, size_aware "print short previews") and then types that preview
  as the answer. This is the main cause of C's low components/diameter scores.
  It also assumes variables persist between runs, but they do not.

## Pending jobs (falcon, all dev splits val + val_medium + gh3_dev_large; out: runs/)
| job | name | harnesses | reps | tests |
|---|---|---|---|---|
| 938341 | gh3_t4_smoke | t4_think8k, t4_sc5, t4_plan_first (LIMIT_PER_TASK=2, val + dev_large) | 1 | mechanics only (out: smoke/) |
| 938396 | gh3_t4_add1 | A (own control), a_answer_file, a_never_empty, a_verify, a_size_aware, a_context_guard | 3 | the scale flags one at a time on A |
| 938397 | gh3_t4_add2 | a_nolib_hint, a_steps4, a_steps12, a_steps16, a_timeout60, a_tok2048 | 3 | wording fix; step/time/token budgets |
| 938398 | gh3_t4_add3 | a_plan_first, a_example, a_view_edges50, a_view_adj50, a_view_adj300 | 3 | scaffolds, worked example, graph view |
| 938405 | gh3_t4_sc5 | a_sc5 (1 greedy + 4 samples at T=0.7, verified vote) | 3 | self-consistency (all variants offline) |
| 938406 | gh3_t4_think | a_think8k (thinking, max_tokens 8192, REQUEST_TIMEOUT=900) | 2 | thinking mode |
| 938407 | gh3_t4_cflags | C (control), t4_no_answer_file/never_empty/verify/size_aware | 3 | removal ablations on C |

If a run ends with err>0 or a job times out (6 h; most at risk: think, sc5),
resubmit the same command from JOBS.md. Finished runs are skipped.

## What to look at when they finish
1. `python results/qwen3-14b/gh3/t4_components/analysis/analyze.py --base baseline_a_py_nolib --by-task`
   (also `--roots results/qwen3-14b/gh3/t4_components/runs results/qwen3-14b/gh3/baselines/runs`
   to see the coordinator's A/B/C). Check that my A control is close to the
   coordinator's A (80/76/72); if not, note a cluster effect.
2. `... --base baseline_c_scale_nolib --harness baseline_c_scale_nolib t4_no_answer_file t4_no_never_empty t4_no_verify t4_no_size_aware --by-task`
   for the removal ablations.
3. `... --sc` for self-consistency: compare `verified_k3/k5`, `majority_k*` and `retry_k*`
   against `verified_k1` (= greedy), and their tokens/problem.
4. Thinking: accuracy, tokens/problem, and `harness_meta.thinking_chars_mean`
   in summary.json. Also count steps with `truncated`/empty visible replies
   (a reply cut off inside `<think>`).
5. Per-task effects: the worked example is a diameter example, so check whether
   it helps only diameter. size_aware is expected to hurt (preview answers).

## Next step (depends on outcome)
- Helpful factor = effect on "all (300)" > about 2 se and no split clearly worse.
  Build `a_combined.json` = A + all helpful cheap factors (flags, budget,
  hint, view, example, plan). Add self-consistency (best mode: verified or
  retry at k=3) and/or thinking only if they help enough for their cost.
  Make a cheap and a costly version if useful.
- Run the combined harness(es) with 3 reps on the dev splits. Also run a
  leave-one-out of the combined harness if two factors may interact (e.g.
  answer_file + never_empty).
- Then write REPORT.md (include FIELDS.md), FINALISTS.json (at most 3, dev
  only; tier "knowledge" unless a tool_preamble with code is used, and none is
  planned) and the final message.
