# T5 (HDA) jobs

All commands run from /home/zarzees5075/cs5624-qwen14b.

| date | job id | cluster | command | purpose |
|---|---|---|---|---|
| 2026-11-27 | 9063664 | tinkercliffs | `sbatch -M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short --job-name=gh3_t5_qwen_main --export=ALL,SPECS="qwen_lab:labelled:seen qwen_so:statement_only:all",THINKING=1,ROUNDS=5 scripts/gh3/hda/synth.sbatch` | CANCELLED after round 1: one sandbox per problem made ~10 s network-namespace stalls (fake timeouts). Fixed with batched sandbox runs; partial output kept in runs/_aborted_* |
| 2026-11-27 | 9063746 | tinkercliffs | `sbatch -M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short scripts/gh3/hda/partB_hda_grid.sbatch` | Part B: teammate's hda_pipeline given grid (10 tasks + clique/MIS/MVC, 3 it, k=5) with Qwen3-14B BF16 |
| 2026-11-27 | 9063846 | tinkercliffs | same command as 9063664 (gh3_t5_qwen_main) | Qwen3-14B thinking: labelled synthesis (5 seen) + statement-only (15 tasks), freeze, dev scoring |
| 2026-11-27 | 9063859 | tinkercliffs | `sbatch -M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short --job-name=gh3_t5_gemma --export=ALL,SPECS="gemma_lab:labelled:seen gemma_so:statement_only:seen",THINKING=1,ROUNDS=5,MODEL_PATH=/common/data/models/google--gemma-4-12B-it,SERVED_NAME=gemma-4-12b-it,MAX_MODEL_LEN=32768,SYN_MAX_TOKENS=24000 scripts/gh3/hda/synth.sbatch` | cross-model: Gemma-4-12B-it thinking, labelled + statement-only synthesis on the 5 seen tasks |

Note: 9063746 finished (Part B); phase-2 grid finished all 3 tasks but hda.grid crashed in its final print (KeyError 'accuracy' for quality tasks); final.json files were written before that.
| 2026-11-27 | 9064690 | tinkercliffs | `sbatch -M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short --job-name=gh3_t5_skills --export=ALL,HARNESSES="results/qwen3-14b/gh3/t5_hda/harnesses/t5_hda_skills.json results/qwen3-14b/gh3/t5_hda/harnesses/t5_hda_skills_all.json",SPLITS="val val_medium gh3_dev_large",REPS="1 2 3",OUT_ROOT=results/qwen3-14b/gh3/t5_hda/runs_eval scripts/gh3/eval.sbatch` | agent eval (Qwen3-14B) of model-written skills harnesses on 3 dev splits, 3 reps |
| 2026-11-27 | 9065177 | tinkercliffs | `sbatch -M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short --job-name=gh3_t5_gemma_nt --export=ALL,SPECS="gemma_lab_nothink:labelled:seen gemma_so_nothink:statement_only:seen",THINKING=0,ROUNDS=5,MODEL_PATH=/common/data/models/google--gemma-4-12B-it,SERVED_NAME=gemma-4-12b-it,MAX_MODEL_LEN=32768,SYN_MAX_TOKENS=16000 scripts/gh3/hda/synth.sbatch` | Gemma with thinking OFF (temp 0.2): thinking run produced systematic SyntaxErrors (stray ')') |
| 2026-11-27 | 9065190 | tinkercliffs | `sbatch -M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short --job-name=gh3_t5_qwen_nt --export=ALL,SPECS="qwen_lab_nothink:labelled:seen qwen_so_nothink:statement_only:all",THINKING=0,SEED=1,ROUNDS=5 scripts/gh3/hda/synth.sbatch` | Qwen3-14B ablation (nt): thinking off |
| 2026-11-27 | 9065191 | tinkercliffs | `sbatch -M tinkercliffs -p a100_normal_q --qos=tc_a100_normal_short --job-name=gh3_t5_qwen_s2 --export=ALL,SPECS="qwen_lab_s2:labelled:seen qwen_so_s2:statement_only:all",THINKING=1,SEED=2,ROUNDS=5 scripts/gh3/hda/synth.sbatch` | Qwen3-14B ablation (s2): second seed, thinking on |
| 2026-11-27 | 9066155 | tinkercliffs | `sbatch -M tinkercliffs -p normal_q --export=ALL,PROGRAMS=results/qwen3-14b/gh3/t5_hda/programs/qwen_so,SPLITS="val val_medium gh3_dev_large",OUT_TAG=cpucheck scripts/gh3/hda/score_test.sbatch` | check that the coordinator's CPU scoring job works on a CPU node (dev splits only) |


All other T5 CPU work (smoke tests, sanity_synthetic.py diagnostics, ensemble freeze) ran on the login node; no other jobs.