# Manual error analysis (100 failed problems)

This folder holds the error analysis for the final report: 100 failed problems sampled
from our runs, each with a pre-filled error category for the team to confirm or change.

| File | What it is |
|---|---|
| `annotation_sheet.csv` | **The sheet to annotate.** 100 rows, 25 per person |
| `claude_checks.json` | The 66 rows Claude checked by reading the trajectory (copied into the sheet) |
| `table_category_by_{size,harness,model}.{csv,tex}` | Count tables (LaTeX uses `booktabs`) |
| `fig_error_categories.{pdf,png}` | Stacked bars: error category by graph size and by harness |
| `agreement.txt` | How often the auto label matches the human label |
| `timeout_stats.csv` | Tool-timeout rates over *all* problems (right and wrong) in the Qwen3-14B runs |
| `population_auto.csv` | Auto labels for all 3,425 trajectory-backed failures in the sampled runs (not checked) |
| `pool_stats.json` | How many failures each pool had and how many were sampled |

Scripts (run from the repo root):

```bash
python3 analysis/scripts/error_sample.py --timeout-stats   # resample + pre-label (seed 5624)
python3 analysis/scripts/error_summary.py                  # tables, figure, agreement
```

`error_summary.py` needs matplotlib (for example `/home/zarzees5075/.conda/envs/pyscenic/bin/python3`).
`error_sample.py` refuses to overwrite a sheet that already has team labels unless you pass `--force`.

## How the 100 problems were chosen

- **Pools** (one row per problem per pool; seed 5624):

  | Pool | Model | Rows | Source runs |
  |---|---|---|---|
  | B v2 | Qwen3-14B | 12 | E12 `baseline_b_v2/{test_large,test_stress}/full` |
  | S, mostly pre-fix helpers | Qwen3-14B | 12 | E16 and E16b `baseline_c_scale` |
  | S without size-aware rules | Qwen3-14B | 8 | E16c `baseline_c_scale_no_size_aware` |
  | optimized, medium val | Qwen3-14B | 18 | E3 `eval_{skillopt,gepa,rrsi}_baseline_a_valmed` |
  | optimized, small val | Qwen3-14B | 20 | E3 `eval_skillopt_baseline_{a,b}`, `eval_gepa_baseline_b`, `eval_rrsi_baseline_b`, `eval_meta_baseline_a`, `eval_skillopt_baseline_a_py_nolib` |
  | A and B | Qwen3-14B | 10 | E18 big splits and E2 repeats (**prediction only**) |
  | all harnesses | Qwen3-32B | 10 | `results/qwen3-32b/scaling` (**prediction only**) |
  | 4 gh3 harnesses | Gemma-4-12B | 10 | `gh3_crossmodel/runs` |

- **Sizes:** within each pool, rows are spread over graph sizes with weights small 15%,
  medium 15%, large 30% and stress 40%, because large graphs are the topic of the report.
  The result is 15 small, 10 medium, 29 large and 46 stress rows.
- **Harnesses and tasks:** inside each size, rows rotate over harnesses, and inside each
  harness over the 5 main tasks. Reachability is left out so the sample matches the
  5-task tables.
- **The fixed S (E16c) is not in the sample.** It has one failure on the main tasks
  (rep 2 small-graph diameter), and no trajectory was saved for it.
- **Prediction-only rows (A, B, 32B; 20 rows).** These runs saved no trajectories. Those
  rows show only the final answer and the scorer's note. Failures with no answer at all
  were left out of these pools, because there is nothing to read. As a result, A, B and
  32B can never be labeled (a) "cut while retyping" or (b) "timeout", so those two
  categories are under-counted for these harnesses.

## Codebook: one category per row

Pick the **earliest error that the final answer still carries.** Example: a timeout
followed by a made-up answer is (b), because the timeout came first. One exception: if
the computed content was right and only the answer format is wrong at the end (edge
tuples instead of node ids), use (i).

| Code | Name | Use when |
|---|---|---|
| a | Long output cut / mis-copied | The model had the right long answer but lost it while handling it: the reply was cut while retyping (`<answer>[...` with no `</answer>`), or it copied a printed preview (`reps[:5]`) or misread a long printed list |
| b | Tool timeout | A tool call hit the 30 s limit and the run never got the needed result afterwards. Add **slow** if the code really is too slow for the graph (all-pairs or clique enumeration on 500+ nodes), or **sandbox** if it was a fast call (see below) |
| c | Valid but not optimal | Max clique: a heuristic or greedy clique that is valid but too small (often B / B v2's "heuristic on large graphs" rule) |
| d | Invalid answer | The answer fails the validity check: broken path, open cycle, an edge returned as a "cycle", a non-clique, two nodes from one component |
| e | Made-up node ids | Ids that are not in the graph: placeholders such as `[1, 2, 3]`, invented lists, "simulated" tool output |
| f | Empty / no answer | Gave up with `[]` or no answer, with no clearer cause above |
| g | Wrong algorithm / buggy code | Own code is buggy (errors repeated, returns `None`), the method is wrong (center→periphery as the diameter), the code was never run, or the task was misread |
| h | Context overflow | The prompt or the conversation did not fit in the 32k context (for example the edge-list view of a 2,000-node graph) |
| i | Format error | Right content in the wrong form: edge tuples, words or booleans in the list, or a native `call:run_python{...}` tool call that never ran |
| j | Helper bug / other | A harness bug (the pre-fix S check helpers: `"ok"` vs `"VALID"`, and `check_clique` crashing) or anything else; explain it in `notes` |

## Instructions for annotators

1. Filter `annotation_sheet.csv` to your name (`annotator`): rows E001–E025 are Zarzees,
   E026–E050 Samin, E051–E075 Noman and E076–E100 Bikash. The order is shuffled, so each
   block mixes sizes, harnesses and models.
2. For each row, open `trajectory_path`, which is the full agent run as JSON
   (`steps[].code`, `stdout`, `stderr`, `timed_out`, and `response`). Compare it with
   `gold_summary`, `pred_summary` and `evidence`. Rows with no trajectory have only
   `evidence`.
3. Write one letter (a–j) in `human_category`, plus a short reason in `notes`. If a row
   already says `claude-check: ...`, read the trajectory and either keep the label or
   change it. Then replace `claude-check` with your name, so `error_summary.py` counts it
   as a team label.
4. Rerun `python3 analysis/scripts/error_summary.py` to refresh the tables and the figure.

## Current results

Category = human label where there is one (66 rows checked by Claude), otherwise the
auto label (34 rows):

| Category | Count | Small | Medium | Large | Stress |
|---|---|---|---|---|---|
| (b) Tool timeout | 22 | 5 | 5 | 8 | 4 |
| (a) Long output cut / mis-copied | 20 | 0 | 0 | 4 | **16** |
| (g) Wrong algorithm / buggy code | 13 | 3 | 0 | 5 | 5 |
| (c) Valid but not optimal | 10 | 0 | 0 | 3 | 7 |
| (d) Invalid answer | 10 | 4 | 1 | 1 | 4 |
| (i) Format error | 9 | 0 | 1 | 4 | 4 |
| (e) Made-up node ids | 7 | 2 | 2 | 3 | 0 |
| (j) Helper bug / other | 4 | 1 | 0 | 0 | 3 |
| (f) Empty / no answer | 3 | 0 | 1 | 1 | 1 |
| (h) Context overflow | 2 | 0 | 0 | 0 | 2 |

What stands out:

- At 2,000 nodes the most common failure is **losing a correct long answer**: 16 of 46
  stress rows are (a). This is the failure that S's answer file fixes.
- **Valid but too-small cliques** (c) appear only on large and stress graphs. Most come
  from the "use a heuristic on large graphs" rule in B and B v2, or from the same branch
  copied into S without size-aware rules.
- **Gemma fails differently:** 5 of its 10 rows are made-up ids. It "simulates" tool output
  in comments instead of running code. Across all 1,764 Gemma failures, the auto labels
  are 34% made-up ids, 30% wrong or buggy code and 24% format errors, which are mostly
  native `call:run_python{...}` calls that never ran.
- All 4 (j) rows are the **pre-fix S check-helper bugs** that we later fixed: the
  `"ok"`/`"VALID"` mismatch and the `check_clique` crash.

**Auto-label accuracy.** The rules in `error_sample.py` were revised while Claude read
56 trajectories:

- The first version of the rules agreed with Claude's label on 37 of the 56 (66%).
- Most disagreements were over which error to call primary (a timeout followed by a
  wrong fallback) or about rules that were added later: preview copying, the
  heuristic-clique rule, and buggy-code vs empty answer.
- The final rules agree on all 56, but those 56 were used to tune them. On 10 further
  rows checked *after* the rules were frozen (marked "held-out check"), they agree on
  10 of 10.
- The 34 unchecked rows still need a human.

## Important side finding: spurious sandbox timeouts

Each sandbox step starts a new Python process and imports NetworkX, and the 30 s wall
clock includes that start-up (`src/graphharness/sandbox.py`, `Sandbox.run`). Under heavy
parallel load, **fast calls time out**. Two examples: `nx.shortest_path` on a 35-node
graph (E025), and a 29-node graph where later trivial steps took 20–28 s (E011). Over
every problem in the trajectory-backed Qwen3-14B runs (`timeout_stats.csv`):

| Size | Code steps that time out | Problems with a timeout | Timeout on step 1 | Failures with a sandbox-type timeout |
|---|---|---|---|---|
| small (4–50) | 8.1% | 678 / 4,950 | 491 | 63 / 276 (23%) |
| medium (100–300) | 10.1% | 671 / 4,200 | 525 | 92 / 436 (21%) |
| large (500–1,000) | 17.2% | 615 / 2,927 | 479 | 34 / 371 (9%) |
| stress (2,000) | 12.7% | 375 / 2,151 | 286 | 53 / 406 (13%) |

- **"Sandbox" is an upper bound.** On graphs under 500 nodes every timeout counts as
  "sandbox", although a few may be truly slow code.
- In the sample, 17 of the 22 (b) rows are of the sandbox kind and 5 are slow
  algorithms.
- After a spurious timeout the model often decides that the right call is "too slow"
  and starts inventing APIs (`nx.shortest_path(..., method='bfs')`,
  `nx.algorithms.clique.max_clique`). Rows E001, E023, E025 and E070 show this.
- **What this means for the report.** The timeouts add noise to every harness and every
  size. They likely depress the small-graph scores by a few points, and they hit all
  harnesses alike. They should be stated as a limitation. A run with a longer limit, or
  with start-up time excluded from the limit, would measure their effect.

## Worked examples for the report

1. **E004, a long answer lost while retyping.** GEPA (B, small val), 2,000-node diameter.
   Step 2 prints the correct diameter (308) and the full 309-node path. In each of the next
   7 replies the model starts `<answer>[16429, 16533, ...` and is cut at the 768-token
   output limit, so there is no answer. The computation was right; the harness lost the
   answer. S's `save_answer` file exists to fix exactly this.
2. **E018, a harness bug that turns right answers into wrong ones.** Pre-fix S, a 10-node
   cycle problem. The model's code is correct: `nx.find_cycle` finds the cycle, and the
   code then checks `if check_cycle(cycle_nodes) == "VALID"`. The pre-fix helper returned
   `"ok: ..."`, so the code printed `[]` and the model answered "no cycle". The same bug
   appears in E058 and E097. It shows that harness helpers need their own tests.
3. **E025, a spurious timeout followed by invented APIs.** SkillOpt (A, small val), a
   35-node shortest path. The first call, `nx.shortest_path(G, 327, 7)`, is correct but
   hits the 30 s limit on sandbox start-up. The model concludes that the call is too slow
   and makes six attempts with APIs that do not exist (`method='BFS'`, `bfs_shortest_path`,
   `bfs_path`, ...). It then answers `[]` on a graph where the answer is a single edge.

Alternates:

- **E049:** S's "print only short previews" rule made the model answer with the 5-node
  preview of 9 components.
- **E031 / E009:** Gemma writes "# Running the code... Path: [...]" as a comment and
  answers with made-up ids.
- **E026:** B v2's "heuristic on large graphs" rule returns a 2-node clique where the
  maximum is 9.
