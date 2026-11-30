# Qwen3-4B GEPA rerun with the fixed critic (2026-11-29)

Why: the 4B GEPA result on master (experiments/final/E3_optimizers/gepa_baseline_b, "0/6
accepted") came from the GEPA critic bug (every round "no valid candidate"). Fixed in
src/graphharness/gepa.py. Note: that run started at 100% validation accuracy and GEPA only
accepts strict improvements, so 0 accepted is expected again; the rerun makes the row bug-free.

- `sbatch -M falcon scripts/qwen4b/rerun_gepa_4b.sbatch` -> Submitted batch job 975029 on cluster falcon
  FAILED at startup: both vLLM servers started together and the actor's memory profile counted
  the critic's weights (negative KV cache). Fix: start critic first, fixed --kv-cache-memory.
- 975420: actor failed the free-memory check (default gpu-memory-utilization 0.92). Fix: explicit
  --gpu-memory-utilization 0.55 critic / 0.40 actor. Cancelled.
- 975439: runs. GEPA start val 48% (master: 100%), round 8 ACCEPT -> val 62%. If time allows, the
  job then evaluates the new harness (3 reps x test_small_fresh/medium/large/stress) in eval_gepa_baseline_b/.
- 975761 (scripts/qwen4b/diag_thinking_4b.sbatch): baseline_b on the same 50 val problems.
  thinking on (template default, as in the GEPA run): 40%; thinking off: 62%.
  Thinking explains part of the gap to master's 100%; the rest is environment (vLLM 0.34, networkx 3.7).
  Conclusion: the rerun shows the fixed GEPA accepts edits; its numbers are NOT comparable
  to the other 4B optimizer rows from master.
- 975439 test eval of the GEPA harness (3 reps, mean): test_small_fresh 45.3%, test_medium 46.7%,
  test_large 50.7%, test_stress 34.0%. Same caveat: not comparable to master's 4B rows.

Superseded (Nov 30): these runs used `Qwen3-4B` (the thinking checkpoint), not Samin's
`Qwen3-4B-Instruct-2507`, which explains the 48% start. Bikash's rerun with the right model is in
`experiments/final/E3_optimizers_gepafix/RESULTS.md`; use that one.
