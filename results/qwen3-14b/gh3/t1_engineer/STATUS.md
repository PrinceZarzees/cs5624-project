# T1 engineer: status (2026-11-24, track finished; t1_s3 job 8981550 pending)

## Done
- Read brief/plan, Harness/agent loop, sandbox helpers, task scorers.
- Built a private TRAINING pool of large graphs, `data/t1_train_large.jsonl`
  (60 problems, 12/seen task, 527-1998 nodes, own seed; `tools/build_train_large.py`).
  No official training pool has >300 nodes. It is used only for diagnosis.
- `tools/eval_t1.sbatch` is a copy of `scripts/gh3/eval.sbatch` that also loads that pool.
- `tools/failures.py RUN_DIR`: per-task counts plus auto-classified failures
  (no_answer / timeout / code_error / truncated / infeasible / suboptimal).
  `tools/failures.py RUN_DIR --show ID` prints one trajectory.
- Offline check: exact Bron-Kerbosch with pivoting (max clique) and BFS from every
  node (diameter) both give the true answer on all 24 large training graphs, in
  <0.01 s and <=1.5 s. So with no library, exact answers are cheap at 2000 nodes.
  The failures are in the model's code and output handling, not in compute limits.
- Harnesses (`tools/make_harnesses.py` builds them all; tool_preamble is always empty):
  - `t1_s1`: **specific**. A one-block workflow (build N, solve, check, save_answer,
    then `<answer>file</answer>`) plus exact recipes for the 5 seen tasks: BFS with
    parents; component reps over all `adj` nodes; union-find cycle plus forest path;
    diameter by BFS from all nodes, or a double sweep on trees; Bron-Kerbosch idiom
    for clique. Flags as baseline_c, but max_steps 12, timeout 60 s, memory 4096.
  - `t1_g1`: **general**. A task-agnostic workflow (understand -> plan with a cost
    budget -> compute + verify -> answer) plus a playbook by algorithm family
    (paths/distances, connectivity, cycles, counting, exact branch and bound with
    core/degeneracy pruning and complement reductions, verification, answer format).
    It does not name task types.
  - `*a` variants: size_aware and never_empty off. These two flags are suspected of
    causing baseline_c's losses (the generic "print summaries, not full lists" rule;
    the never_empty fallback picking up a printed preview list).
  - `*b` variants: answer_file is the only scale flag (no verify helpers, no context
    guard). The text that mentions check_* helpers is removed.

## Pending jobs (tinkercliffs)
| job | name | tests | output |
|---|---|---|---|
| 8975548 | gh3_t1_diag0 | baseline_a_py_nolib + baseline_c_scale_nolib on gh3_train_big, gh3_train_medium, t1_train_large (30/task, all 12/task for large) | runs_train/<harness>/<split>/rep1 |
| 8975549 | gh3_t1_tr1 | t1_s1, t1_s1a, t1_g1, t1_g1a on the same training samples | runs_train/... |
| 8975616 | gh3_t1_devS1 | t1_s1, t1_s1a, t1_s1b on val, val_medium, gh3_dev_large, 1 rep | runs/... |
| 8975617 | gh3_t1_devG1 | t1_g1, t1_g1a, t1_g1b on dev, 1 rep | runs/... |

If any run shows err>0, resubmit the same command from JOBS.md (the runs resume).

## What to look at when they finish
1. `python analysis/scripts/gh3_aggregate.py results/qwen3-14b/gh3/t1_engineer/runs results/qwen3-14b/gh3/baselines/runs --by-task`
   Compare each harness with baseline_a_py_nolib (80.0 / 76 / 72), the main
   reference, and with baseline_c (65.7 / 49 / 42).
2. `python results/qwen3-14b/gh3/t1_engineer/tools/failures.py results/qwen3-14b/gh3/t1_engineer/runs_train/*/*/rep1`
   Count the failure classes for baseline_a, baseline_c and the t1 harnesses on the
   training pools. Read about 3-5 trajectories per (task, class) with `--show`.
   Questions to answer:
   - Why does baseline_c lose components items and fail diameter? Is it the
     size_aware text, a never_empty stdout fallback that picks a 10-node preview,
     or early-stopped BFS?
   - Do the s1/g1 recipes get followed (Bron-Kerbosch, union-find cycle, all-node
     BFS diameter)? Is code cut off at 768 tokens? Is `global best` broken?
   - Answer-file usage: `<answer>file</answer>` without a save, or a preview saved.
3. Tokens and time: summary.json has the token fields; the logs give wall time.

## Next step, depending on the outcome
- If the s1/g1 family beats baseline_a clearly (more than about 5 points on 2 or
  more splits): keep the best flag set (s1 vs s1a vs s1b). Make design iterations
  v2..v6 from the training-pool failures: shorter text, bug checklists, step budget
  (8/12/16), a planning line, and whether the one-block workflow helps. Run 2 reps on
  dev for the leaders, then a 3-rep confirmation on all three dev splits for up to 3
  finalists (at least one specific and one general).
- If the flags hurt (a/b better than the full set): build all later versions on the
  winning flag set, and report the flag effect (useful to T4).
- If everything is at or below baseline_a: start from baseline_a_py_nolib (plain
  prompt, no rules). Add knowledge in small pieces (one family recipe at a time) on
  the training pools to find which text hurts. A likely cause is text length or
  instruction overload for the 14B model.
- Shared-code issues to report under "Requests" in REPORT.md: in nolib mode the
  user hint says "inspect `G`" (coordinator already knows), and the never_empty
  stdout fallback may submit a preview list (check this in the trajectories first).


---------------------------------------------------------------------------
## Round 2 (2026-11-24): diagnosis done, confirmations + v2 variants submitted

### Round 1 results (dev, 1 rep; baseline_a 3 reps = 78.4 / 76.0 / 73.3)
s1a 94.7/95.0/98.0, s1b 93.3/92.0/96.0, s1 90.7/88.0/90.0, g1b 91.3/88.0/88.0,
g1 80.0/70.0/84.0, g1a 76.7/72.0/68.0. Training pools (1 rep, 30/task; large 12/task):
baseline_a 82.0/77.3/75.0, s1a 90.0/92.7/96.7, s1 92.0/84.0/93.3, g1 80.7/62.7/88.3.
=> "family beats baseline_a clearly" branch.

### Why s1a / g1b win (training-pool trajectories only, tools/failures.py)
- Max clique is the biggest gain: baseline_a 70/30/17 on train pools (greedy cliques,
  or empty answers after hitting the step limit); s1/s1a 100 everywhere with the
  Bron-Kerbosch idiom. g1b also 100 on dev (general branch-and-bound + BK hint).
- Cycle detection: baseline_a gives non-edges. s1/g1 recipe "union-find, then BFS u..v
  inside forest T": when the model runs that BFS in `adj` instead of T it finds the
  direct edge and saves [u, v] or [u] ("cycle needs >= 3 nodes"). s1a mostly called
  check_cycle and saw the error; s1 printed a preview only. g1/g1b: ~50-60% on all.
- Diameter (remaining loss for all): (a) the two-sweep tree shortcut is applied to
  non-trees (s1a medium: 11/30 fail, all "off by 1-2"); (b) correct all-node BFS but
  the start node of the best pair is lost (path rebuilt to nodes[0]). The helper says
  "ok ... whether that is the diameter is not checked" and the model stops.
- Flags: the general family is fragile to flags (g1a diameter 37/5/20 vs g1b 93/85/90),
  the specific one is not (s1a ~ s1b). Not yet clear if this is noise (1 rep).
- No timeouts/compute problems: failures are code bugs and stopping too early.

### Round-2 variants (tools/make_harnesses.py; old harness files unchanged, md5 checked)
- `t1_s2` (s1a flags): diameter = all-node BFS keeping (d, s, t) together +
  `assert len(path)-1 == d`, two-sweep forbidden; cycle = peel leaves (deg <= 1) then
  walk without stepping back (checked offline on 3000 random graphs: 0 errors);
  workflow adds "assert the answer agrees with what you computed".
- `t1_g2` (g1b flags, GENERAL: no task names): same two fixes written as family
  knowledge (paths/distances, cycles) + verify rule with the assert line.
- `t1_h2` (g1b flags): g2 general workflow/playbook + the 5 seen-task recipes of s2
  (hybrid; general parts are there for unseen tasks).

### Disjointness of the private pool
`tools/check_disjoint_t1.py` (wraps scripts/qwen14b/check_disjoint_all.py: exact
graph key + WL hash + nx.is_isomorphic; prints ids only) against all 20 official
splits (orig, gh3 train/dev/test, unseen, bench): `t1_train_large.jsonl` new=60,
existing=7146, overlap=0. Nothing dropped.

### Pending jobs (tinkercliffs)
| job | name | what | output |
|---|---|---|---|
| 8977574 | gh3_t1_conf1 | s1a, s1b, g1b reps 2-3 on val, val_medium, gh3_dev_large | runs/ |
| 8977575 | gh3_t1_v2dev | s2, g2, h2 reps 1-3 on dev | runs/ |
| 8977576 | gh3_t1_v2tr | s2, g2, h2 on train pools (30/task, large 12/task), 1 rep | runs_train/ |
(Round-1 jobs each took 15-40 min; expect ~1-1.5 h each.) If any run has err>0,
resubmit the same JOBS.md line (resumes).

### What to look at next
1. `python analysis/scripts/gh3_aggregate.py results/qwen3-14b/gh3/t1_engineer/runs results/qwen3-14b/gh3/baselines/runs --by-task`
   (3 reps each for s1a, s1b, g1b, s2, g2, h2; report mean +- sd).
2. `python results/qwen3-14b/gh3/t1_engineer/tools/failures.py results/qwen3-14b/gh3/t1_engineer/runs_train/t1_{s2,g2,h2}/*/rep1`
   Did diameter (two-sweep / lost start node) and cycle ([u,v]) failures go away?
   Any new failure (e.g. assert errors that are not fixed, longer code truncated)?
3. Tokens/problem from summary.json for the cost table.

### Next step depending on outcome
- If v2 >= v1 on dev (3-rep means): finalists = best specific (s2 or s1a), best
  general (g2, required for unseen tasks), and h2 if it is at least as good as the
  best specific (it carries the general playbook for unseen tasks). Write REPORT.md
  and FINALISTS.json (tier "knowledge").
- If v2 is worse on a task: check the trajectories for that task on runs_train; keep
  the v1 text for that task (one more variant, 3 reps) or pick the v1 harness.
- If g1b vs g2 differ mostly by noise: prefer the one with lower sd; still keep one
  general finalist.


---------------------------------------------------------------------------
## Round 3 (2026-11-24): round 2 analysed, track finished (FINALISTS.json written)

Note: creating REPORT.md was blocked by the agent tool for this sub-agent; the
report content was handed back to the coordinator. The key analysis is kept here.

### Dev 3-rep results (all err=0)
s1a 94.4/94.7/97.3, s1b 93.8/89.3/94.0, g2 92.7/90.3/87.3, g1b 91.1/87.3/88.0,
h2 73.6/66.3/61.3, s2 61.8/58.7/61.3 (baseline_a 78.4/76.0/73.3, baseline_c 65.1/49.7/40.7).
Tokens/problem: s1a ~9k, g2 ~8.5k, s1b ~3.8k, g1b ~4.4k, s2 ~21k, h2 13-25k.

### Why s2 and h2 collapsed (negative finding: more knowledge text can hurt)
Counts from runs_train (job 8977576, 72 problems/task) and confirmed on dev (180/task).
1. s2 shortest_path 100 -> 6/0/3. s2's added workflow clause "assert the answer
   agrees with what you computed" became `assert check_path(...) == 'ok'` in 72/72
   train and 180/180 dev trajectories. Helpers return "ok: a simple path with k
   edges ...", so the assert always fails; with only an AssertionError and empty
   stdout the model re-sends identical code until max_steps (179/180 repeated code,
   165/180 max_steps). h2/g2 have no helpers, so they are unaffected.
2. s2/h2 diameter (39/37/50 and 7/8/13). The new rule gave code for the all-node BFS
   (dist dict = visited set) but only prose for "BFS with parents, rebuild path". The
   model wrote `parent = {}` + `if v not in parent` without the root -> root gets a
   neighbour as parent -> walk back never ends (MemoryError / 60 s timeout).
   This bug in the first code block: s2 39/72 train, 103/180 dev; h2 67/72, 166/180;
   g2 (prose only) 0 and 0; s1a 6 and 8. After the hang s2 repeats the code; h2 often
   saves the distance number instead of a path (25/72) -> wrong type.
3. h2 (15 rules, ~2.1k prompt tokens) follows recipes less exactly: max clique 96/67/37
   (no `N` sets -> `P & adj[v]` TypeError, no pivoting; 14/30 no answer on train_medium).
   s2's new cycle text (peel + walk) was worse than v1's union-find: walk coded wrong,
   returns [] (20/72 train fails "said no cycle"); cycle 64/57/53 vs s1a 94/98/100.
Lessons: check every instruction against the exact sandbox strings; partial code in a
rule sets the style for the steps it leaves out (give the whole idiom or none);
re-test all tasks after each change; the model does not recover from an error with no
printed state.

### Other diagnosis
- s1a diameter loss: two-sweep used in 168/180 dev trajectories (also on non-trees).
- baseline_c components loss (train_medium): the model prints `components[:5]` and
  types that preview as the answer ("gave 5 components, graph has 12"); answer source
  is typed text, not the never_empty fallback.

### Finalists (FINALISTS.json, tier knowledge, dev only)
1. t1_s1a: best specific and best overall.
2. t1_g2: best general. Beats g1b on val/val_medium by more than the sd, within noise
   on large, higher mean (90.1 vs 88.8), correct distance text for all graphs; costs
   2x tokens and clique 87 on large.
3. t1_g1b: backup general (within noise on large, half tokens, clique 100).

### Pending (not waited for)
| job | name | what | output |
|---|---|---|---|
| 8981550 | gh3_t1_s3dev | t1_s3 reps 1-3 on val, val_medium, gh3_dev_large | runs/t1_s3 |
t1_s3 = t1_s1a with only the diameter rule replaced: all-node BFS with (d,s,t) triple,
explicit `par={s: None}` parent BFS and walk, no two-sweep; no extra assert line; v1
cycle rule kept (`tools/make_harnesses.py`, variant t1_s3; other harness files
unchanged, md5 checked). If its 3-rep dev mean beats s1a on >= 2 splits by more than
the sd, swap it in for s1a in FINALISTS.json. If err>0, resubmit the JOBS.md line.
