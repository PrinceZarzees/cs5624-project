# Final report scaffold (C13) — structure, page budget, exhibits, citations

For the team. This file contains **no report prose on purpose**: the instructors flagged
AI-generated text in the proposal, so every sentence of the submission must be written by
the team. What is here: the structure, how many pages each part needs, which facts,
tables and figures go where, and which citations are needed.

Check the course template for which sections count as "Sections 1–5"; the instructors
asked for at least 3 pages of main content there. The budget below gives about 4.5 pages
for Sections 1–5 so there is margin.

## Story (decided by the team; recommended order)
Main story = "tune on small graphs, test on large graphs": 4B → 14B → 32B, why large graphs fail,
the scale-aware harness, and optimizers validated on medium graphs. Extensions = HDA (the model writes
programs) and gh3 (no graph library). This answers the proposal's own question first.

## Sections, page budget and content

| # | Section | Pages | Content to write about (facts, not prose) | Exhibits |
|---|---|---:|---|---|
| – | Abstract | 0.25 | Question; 3 headline numbers (14B v2 small 99.8 vs stress 66.0; scale-aware stress30 91.8; RRSI-valmed stress30 89.6) | – |
| 1 | Introduction | 0.75 | Why harnesses matter; why "small to large" is a cheap-tuning question; contributions list (4–5 bullets) | Fig. 1: pipeline diagram (harness → agent loop → sandbox → scorer; optimizer loop) |
| 2 | Related work | 0.75 | Harness/prompt optimization: GEPA, SkillOpt, EvoSkill, Meta-Harness, RRSI; cheap evaluation: SkillLift; graph reasoning with LLMs: GraphQA, GraphArena; tool use (NetworkX) | – |
| 3 | Problem setup | 1.0 | Tasks (5 + reachability), graph families, random relabeling, splits and sizes (table), exact scoring, metrics (accuracy, generalization gap, McNemar, 3 repeats), models (table) | Tab. 1 splits; Tab. 2 models |
| 4 | Harnesses and methods | 1.0 | A / B / v2 / scale-aware; tool levels L0–L3; the 5 optimizers and their accept rules; small vs medium validation; specialists + router; decomposition; proxies; HDA in one paragraph | Tab. 3 harness components |
| 5 | Experiments and results | 3–4 | See exhibit list below, in this order | Figs 2–7, Tabs 4–8 |
| 6 | Discussion and limitations | 0.5 | Caveats list in the explainer doc (single runs, contaminated test_small for v2, reveals in reduced views, one model family for tuning, GPU-limited repeats) | – |
| 7 | Conclusion | 0.25 | Answer to the question in 3–4 sentences | – |

## Exhibit list for Section 5 (each answers one instructor comment)

| Exhibit | Shows | Source | Feedback item |
|---|---|---|---|
| Fig. 2 accuracy vs size, 4B / 14B / 32B × A, B, v2 | Bigger model helps small, not stress | `analysis/compare_4b_14b/` + C4 (`results/qwen3-32b/scaling`) | core question |
| Tab. 4 scale-aware harness and its ablation, validated on dev (C1) | Harness fixes, not model size | E16 + `E19_scale_dev` | core question |
| Fig. 3 tool ladder L0–L3 (+ C8 Python/C × library) | NetworkX is worth 10–30 points; tools needed to fit large graphs at all | E15, E22 | "Will agents have NetworkX?" |
| Tab. 5 optimizers: small vs medium validation, accepted edits, test gain, tokens, minutes | Optimizers need an unsaturated, larger validation set; costs | E3 14B + C2 4B GEPA rerun | GEPA/SkillOpt/EvoSkill baselines; costs; RRSI |
| Fig. 4 overfitting probe (4B) + edge-list example (14B) | Validation up, large down | E3_probe, `skillopt_baseline_a_py_nolib` | RRSI |
| Fig. 5 proxy ranking quality (C6) | Which cheap signal predicts large-graph accuracy | `E20_proxy/results.md` | SkillLift proxies |
| Tab. 6 specialists + routers, decomposition (C7) | Does routing / per-component solving help | `E21_router/RESULTS.md` | specialized harnesses + router |
| Fig. 6 accuracy by family / density / size (regression) | Where it fails | SUMMARY.md §6 | graph characteristics |
| Tab. 7 Gemma cross-model, 3 repeats (C3) | Harness portability | `results/gemma-4-12b` | – |
| Fig. 7 HDA phase 1 and 2 (4B, 14B, gpt-oss-120b) | Program writing scales when correct; max flow, MIS fail at scale | `experiments/hda`, `results/*/hda` | extension |
| Tab. 8 public benchmarks | Too easy (≤ 50 nodes) | E6_bench_full | – |

## Citations needed (verify each entry before use)
- GEPA: L. A. Agrawal et al., arXiv:2507.19457 (2025)
- SkillOpt: Y. Yang et al., arXiv:2605.23904 (2026)
- EvoSkill: S. Alzubi et al., arXiv:2603.02766 (2026)
- RRSI: P. Xia et al., "Regularized Recursive Self-Improvement of Agent Harnesses", arXiv:2609.24972 (2026)
- SkillLift: H. Kang and M. Wen, "Learning Dense Rubrics from Sparse Oracles for Efficient Skill Evolution", arXiv:2609.15396 (2026)
- Meta-Harness: find the original paper (the code here is a "lite" version)
- GraphQA ("Talk like a Graph", Fatemi et al., ICLR 2024) and GraphArena (Tang et al.) — check exact venues
- NetworkX (Hagberg, Schult, Swart, SciPy 2008); vLLM (Kwon et al., SOSP 2023)
- Model reports: Qwen3, Qwen2.5, Gemma 4, gpt-oss-120b
Write every citation as `Name~\cite{key}` (instructor comment). `scripts/final/lint_tex.py` checks this.

## Checklist before submission
- [ ] All `% >>> AI-DRAFT` blocks in `report/main.tex` rewritten by a team member (list: `python scripts/final/list_ai_drafts.py`)
- [ ] Sections 1–5 ≥ 3 pages in the compiled PDF
- [ ] Every number in the text matches a file under `results/`, `experiments/` or `analysis/`
- [ ] Caveats from `analysis/CONSISTENCY_FIXES.md` addressed (GEPA bug, router repair leak, MIS numbers)
- [ ] `python scripts/final/lint_tex.py` shows 0 citation-spacing problems
