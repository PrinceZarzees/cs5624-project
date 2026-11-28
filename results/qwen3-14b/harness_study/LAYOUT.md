# results/qwen3-14b/harness_study output layout

Model: **Qwen3-14B**, thinking off (server-side chat template), BF16 vLLM, max
model len **32768** for every job, `--max-tokens 768`, temperature from the
harness (0.0). Served name `qwen3-14b`; this string is the `model` field in every
`run_config.json` / `summary.json`. In the optimizers Qwen3-14B is both the actor
and the critic (same server; no `--critic-*` flags, so the critic defaults to the
actor model). Every directory below is produced fresh for 14B: **rep1 is a real
14B run**. Nothing is inherited from the 4B runs.

Paths are relative to `results/qwen3-14b/harness_study/`. `<H>` is one of
`baseline_a`, `baseline_b`, `baseline_b_v2`. `<R>` is `1`, `2`, `3`.

## Runner output directory ("run dir")

Every leaf marked *run dir* is the `--out` of one `graphharness.runner` call and
contains, when finished:

| file | content |
|---|---|
| `run_config.json` | harness config + hash, model, split |
| `predictions.jsonl` | `{"id", "response"}` per answered problem (resume cache) |
| `scores.jsonl` | one score row per problem (`id`, `task`, `correct`, `parsed`, `feasible`, `note`, ...) |
| `summary.json` | `n`, `overall`, `by_task`, `by_size`, `tokens`, `tool_calls`, `duration_s`, `errors`, `rows` |
| `summary.txt` | human-readable summary |
| `trajectories/` | per-problem agent trajectories (**only** in E3 eval run dirs and all E12 ablation run dirs; elsewhere `--no-trajectories`) |
| `attempts.log` | one line per job attempt: `<UTC time> job=<id> start|end rc=<rc>` (written by `scripts/qwen14b/exp_lib.sh`) |

A run dir is **complete** when `summary.json` exists and its `errors` is 0.
`summary.json` with `errors > 0` means some problems got no response (for
example a prompt above 32k tokens); those problems are scored as wrong.

**Resumed runs (cost caveat for E9):** if `attempts.log` has more than one
`start` line, the job was resubmitted and the runner reused cached predictions;
then `summary.json` `tokens`, `tool_calls` and `duration_s` cover only the
problems answered in the *last* attempt. Use only single-attempt run dirs for
cost/time numbers (or flag the others).

## E1 held-out small split (P0)

```
E1_heldout/<H>/rep<R>/            run dir, split test_small_fresh (150; data_final/)
```

`test_small_fresh`: seed 56240, 30/task x 5 tasks, |V| 4-50, regenerated
byte-identical to `data/manifest_final.json` (sha256 8dcdcdd2...), 0 overlap
with train/val/test_small/medium/large/stress (`scripts/final/check_disjoint.py`).

## E2 scaling repeats (P0)

```
E2_repeats/<H>/rep<R>/<split>/    run dir; split in test_small(150) test_medium(150)
                                  test_large(100) test_stress(50)
```

## E2 tool access, 3 repeats (P0)

```
E2_tool_access/rep<R>/<cond>/<split>/   run dir
   <cond>  in baseline_a_tools baseline_a_text baseline_b_v2_tools baseline_b_v2_text
           (harness JSONs: results/qwen3-14b/harness_study/harnesses/tool_access/<cond>.json)
   <split> in test_small (150), test_medium (150),
              test_large (subset: --limit-per-task 5 = 25 problems, first 5 per task)
```

`*_tools` harnesses are identical to `baseline_a` / `baseline_b_v2` except the
name (checked: `to_dict()` differs only in `name`). `*_text` = no tools,
adjacency-list prompt. At 32k context the text runs are not truncated on small
and medium; on test_large ~7% of prompts exceed 32k and show up as `errors`.

## E11 no-tools on full test_large at 32k (P0, part of tool access)

```
E11_notools_longctx/<cond>/test_large/   run dir, 100 problems
   <cond> in baseline_a_text baseline_b_v2_text
```

(The no-tools medium runs are `E2_tool_access/rep<R>/<cond>_text/test_medium`;
the tools-on full-large comparison is `E2_repeats/{baseline_a,baseline_b_v2}/rep<R>/test_large`.)

## E3 optimizers

Main-profile runs (P0): from **baseline_a** (main comparison, has headroom):
skillopt, gepa, rrsi, meta, evoskill; from **baseline_b**: skillopt, gepa, rrsi.
P1 variants add a suffix `<sfx>` to the run name: `_4bcfg` (exact 4B settings,
from baseline_b: skillopt, gepa, rrsi) and `_valmed` (validation on medium
graphs, from baseline_b: skillopt, gepa).

Optimizer output dirs (written by the optimizer modules themselves):

```
E3_optimizers/<method>_<start><sfx>/
   method in skillopt (graphharness.optimizer), gepa (graphharness.gepa),
             rrsi (graphharness.optimizer --rrs), meta (graphharness.meta_harness)
   start  in baseline_a, baseline_b;  <sfx> in "" (main), _4bcfg, _valmed
   files: best_harness.json, history.jsonl,
          optimization_summary.json   (skillopt, rrsi)
          gepa_summary.json           (gepa)
          meta_summary.json           (meta)
          candidates/*.json, checkpoints/round_XX.json (accepted edits only)
          candidates/round_XX_YY_critic.txt (gepa only: raw critic output per candidate)
          cache.sqlite                (response cache; makes a rerun replay, i.e. resumable)
          optimizer.log               (stdout of the optimizer)
          attempts.log
E4_evoskill/<start><sfx>/  same idea: best_harness.json, history.jsonl, evoskill_summary.json,
                           candidates/, checkpoints/, cache.sqlite, optimizer.log
                           (main: baseline_a only)
```

`history.jsonl` row 0 is the initial val accuracy (this is also the 14B
val headroom of the start harness); later rows have `accepted: true|false`,
`val_accuracy`, `best_val_accuracy`, `tokens`. GEPA rows also have
`candidates` (val accuracy per tested candidate) and `rejected`
(`{"candidate", "why"}` for proposals that were not tested). Note: SkillOpt
also accepts a tie when the prompt gets shorter, so `accepted` can be true
with zero val gain.

Settings (main profile; `scripts/qwen14b/exp_lib.sh`): `--rounds 10
--train-per-task 6 --val-per-task 30 --seed 5624` (val = the whole 150-problem
`val` split; RRSI uses `--val-per-task 15` = two disjoint 75-problem views =
the same 150 problems), GEPA `--candidates-per-round 2`, `--workers 32`.
`_4bcfg`: `--rounds 6 --train-per-task 4 --val-per-task 10` (the 4B
experiments/final settings). `_valmed`: main settings but `--val-split
val_medium` (data/val_medium.jsonl: 100-300 nodes, 20/task = 100 problems,
seed 56241, 0 overlap with the six splits; `--val-per-task 20`, RRSI 10).
The **GEPA code was fixed** for 14B (see PLAN.md): 4B GEPA numbers tested
0 candidates, so they are not comparable to 14B GEPA.

### E3 evaluation of each optimizer's best harness

```
E3_optimizers/eval_<run>/rep<R>/<split>/   run dir (with trajectories/)
   <run>   = <method>_<start><sfx>, and evoskill_<start><sfx> for E4
   <split> in test_small_fresh test_medium test_large test_stress
E3_optimizers/eval_<run>/UNCHANGED.json   present INSTEAD of rep dirs when the
                                          optimizer's best harness equals the start
                                          harness (no accepted edit); then use
                                          E1_heldout/<start> + E2_repeats/<start>
                                          (identical harness config) as its evaluation.
E3_optimizers/eval_<run>/harness.json     copy of the evaluated best_harness.json
```

Reps: 3 (R = 1..3), all fresh.

## E3 overfitting probe (P1)

```
E3_probe/<run>/            optimizer output (as above); run in skillopt_probe, rrsi_probe
                           (start baseline_b, val split = train, --val-per-task 2, --train-per-task 4, 8 rounds = 4B probe settings)
E3_probe/<run>/start/<split>/        run dir for the start harness
E3_probe/<run>/round_XX/<split>/     run dir for each accepted checkpoint
   <split> in val (150), test_large (100)
```

## E12 rule ablation (P0)

```
E12_ablation/<label>/<split>/
   full/                 run dir (whole harness, with trajectories/)
   no_rule_XX/           run dir with rule XX (0-based) removed
   ablation_summary.json rows: variant, rule_index, rule, accuracy, delta (= full - variant), ...
   ablation_summary.txt
   <label> in baseline_b_v2      (14 rules; independent of E3)
              best_optimized     (best E3 harness, see SELECTED.json)
   <split> in test_large (100), test_stress (50)
E12_ablation/best_optimized/SELECTED.json   which E3 run was ablated and why
```

`best_optimized` = among the **main-profile** E3/E4 runs (no `_4bcfg`/`_valmed`) that accepted >= 1 edit and whose
best harness has >= 1 rule, the one with the highest `best_val_accuracy`
(ties: higher gain over its start, then fewer rules). Selection uses
**validation only**, never test splits. If no run accepted an edit,
SELECTED.json says so and no ablation is run for this label.

## E6 real benchmarks (P1, only if the converted data is present)

```
E6_real_bench/<bench>/<H>/     run dir, bench in ga_easy ga_hard graphqa_test
```

Needs `data/grapharena_eval100/{ga_easy,ga_hard}.jsonl` and
`data/graphqa_eval50/graphqa_test.jsonl` (not in this checkout; see PLAN.md).
Superseded by **E6_bench_full** below (full test sets, data in `data/bench/`).

## E6_bench_full: full GraphArena / GraphQA test sets (no sampling)

```
E6_bench_full/<bench>/<H>/     run dir, 1 rep, tools on (as in E2), --no-trajectories
  bench = grapharena_easy (1000) | grapharena_hard (998) | graphqa_test (1500)
```

Data: `data/bench/<bench>.jsonl` (`--data-dir data/bench`), converted from the
Phase-1 files by `python -m graphharness.bench_full` (run by
`scripts/qwen14b/build_data.sh`). What is included/excluded and why:
`data/bench/README.md`; counts + sha256: `data/bench/manifest.json`. Task types:
GraphArena shortest_path + connected_components; GraphQA shortest_path,
cycle_detection, reachability (the only types Phase 1 ingested). Supersedes
`E6_real_bench` (sampled subsets) for reporting.

## E18 bigger large/stress splits (6 tasks incl. reachability)

```
E18_big_splits/harnesses/rrsi_baseline_a_valmed.json   frozen copy of
                               E3_optimizers/eval_rrsi_baseline_a_valmed/harness.json
E18_big_splits/rep<R>/<label>/<split>/   run dir, --no-trajectories
  label = baseline_a | baseline_b | baseline_b_v2 | rrsi_baseline_a_valmed
  split = test_large30 (180 = 6 x 30, |V| 500-1000) | test_stress30 (180, |V| 2000)
```

Data: `data/test_large30.jsonl`, `data/test_stress30.jsonl` (seed 56242,
`configs/data_splits_v2.json`, sha256 in `data/manifest_v2.json`; graph-level
disjoint from every earlier split). Tasks: the 5 original + `reachability`
(30 each; 15/30 unreachable per split). Report 5-task numbers (filter
`task != "reachability"` in `scores.jsonl`) for comparability with E2, and
reachability separately. `rrsi_baseline_a_valmed` was chosen on `val_medium`
(validation) only.

## E7 router (P1)

```
E7_router/disc/global/     run dir: baseline_b_v2 library harness on disconnected120
                           (data_final/disconnected120.jsonl, built by the job if missing; seed 56243)
E7_router/disc/rule/       router.py --mode routed output (summary.json {rows, mode}, scores.jsonl; not resumable)
E7_router/disc/decomp_rule12/   router.py --mode decomposed --repair-components, 3/task (12)
```

## Logs

```
logs/vllm_<exp>_<jobid>.log       vLLM server log per job
logs/<exp>_<jobid>.out            Slurm stdout/stderr
```

## CPU-only analyses (no GPU job; for the analysis agent)

- E8 characteristics: `python -m graphharness.characteristics --run LABEL=<run dir> ...`
  over E2_repeats / E1_heldout run dirs.
- E9 costs: tokens/time from `summary.json` (runs) and `history.jsonl` /
  `*_summary.json` (`total_tokens`, `duration_s`) of optimizers; see the resume
  caveat above.

## E15 tool-access ladder (levels 1–2; levels 0 and 3 are E2_tool_access)

```text
E15_tool_ladder/rep<R>/<cond>/<split>/   run dir
  cond  = baseline_a_py_nolib | baseline_b_v2_py_nolib |
          baseline_a_nx_graph_only | baseline_b_v2_nx_graph_only
  split = test_small (150) | test_medium (150) | test_large (5/task) | test_stress (5/task)
```
Harnesses: `results/qwen3-14b/harness_study/harnesses/tool_ladder/` (built by
`scripts/qwen14b/make_tool_ladder.py`). Sandboxed code has no network access;
each run's `summary.json` records `sandbox_network_isolated`.

## E16 scale-aware harness and its ablations (tools on)

```text
E16_scale/rep<R>/<harness>/<split>/   run dir (trajectories/ only for rep 1, TRAJ_REPS)
  harness = baseline_c_scale | baseline_c_scale_no_answer_file |
            baseline_c_scale_no_size_aware | baseline_c_scale_no_never_empty |
            baseline_c_scale_no_verify
  split   = test_small_fresh (150, data_final/) | test_medium (150) |
            test_large30 (180) | test_stress30 (180)
```

Harnesses: `results/qwen3-14b/harness_study/harnesses/scale/<harness>.json`.
`baseline_c_scale` = baseline_b_v2 (same prompt and 14 stored rules, tools on,
full NetworkX, `summary` view, 8 steps, 30 s, 16 KB) plus four flags, each
ablation turns exactly one off (checked by
`tests/test_scale_harness.py::test_scale_jsons_differ_by_one_flag`):
`answer_file` (sandbox `save_answer(value)` + `<answer>file</answer>`),
`size_aware` (n/m/time budget in the prompt, scalable recipes; hides v2's
"heuristic on large graphs", "print all components" and all-pairs-diameter
rules), `never_empty` (last-step warning, truncation/format re-prompts, second
final turn, fallback to saved answer / last printed list), `verify_helpers`
(`check_path/check_diameter_path/check_cycle/check_clique/check_components`,
feasibility only). `context_guard` is on in all five.

Extra fields in these run dirs (present only for harnesses with scale
components; plain harnesses are unchanged):

- `scores.jsonl` rows have `harness_meta`: `view_requested`, `view_used`,
  `context_fallback`, `prompt_tokens_est`, `context_budget`, `token_count`
  (`heuristic` upper bound or `tokenizer:<model>` exact), `answer_source`
  (`file` | `file_fallback` | `stdout_fallback`; absent = typed answer),
  `format_retry`, `observations_elided`, `context_overflow[_mid_run]`,
  `reduction` (E17). A problem that could not fit has `note: "context_overflow"`.
- `predictions.jsonl` rows carry the same `meta` (so a resumed run keeps it).
- `summary.json` has `harness_meta`: counts of `view_used`, `answer_source`,
  fallbacks/overflows and the max/mean estimated prompt tokens.

## E17 decomposition / reduced view (no tools)

```text
E17_decomp/rep<R>/<harness>/<split>/   run dir, --no-trajectories
  harness = text_guard | text_reduced
  split   = test_small (150) | test_medium (150) | test_large30 (180) | test_stress30 (180)
```

Harnesses: `results/qwen3-14b/harness_study/harnesses/decomp/`. Both are
`results/qwen3-14b/harness_study/harnesses/tool_access/baseline_a_text.json` (no tools,
adjacency list) with `context_guard: true`; `text_guard` shows the full
adjacency list when it fits (byte-identical prompt to baseline_a_text), else
the reduced view, else records `context_overflow`; `text_reduced` always uses
`graph_view: "reduced"` (`src/graphharness/reduction.py`). `harness_meta.reduction`
holds `reduction`, `reveals` (`none` | `decision` | `answer`), nodes/edges
before/after, `components_after`. Compare with E2_tool_access/E11
`baseline_a_text` (no guard: >32k prompts there are API errors).
