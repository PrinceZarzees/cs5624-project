#!/bin/bash
# HDA (model writes one C++17 solver per graph task) with a larger model.
# Same frozen protocol as the Qwen3-4B final grid (k=5 examples, 3 iterations,
# 8 tool steps, 32k context); only the model (and its recommended sampling) changes.
# Env: MODEL_PATH, SERVED_NAME, HDA_OUT (relative to repo), TP (1|2),
#      HDA_TEMP (0.2), HDA_MAXTOK (4096), HDA_EFFORT ("" for non-reasoning models),
#      PHASES ("1 2"), SEEDS ("0 1 2"), PAR (16).
set -uo pipefail
cd "$REPO" || exit 1
source scripts/qwen14b/env.sh
source scripts/qwen14b/common.sh
: "${HDA_OUT:?}" "${PHASES:=1 2}" "${SEEDS:=0 1 2}" "${PAR:=16}"
: "${HDA_TEMP:=0.2}" "${HDA_MAXTOK:=4096}" "${HDA_EFFORT:=}"
[[ "${TP:-1}" -gt 1 ]] && export VLLM_EXTRA_ARGS="--tensor-parallel-size $TP ${VLLM_EXTRA_ARGS:-}"
mkdir -p "$HDA_OUT/logs"
start_vllm "$HDA_OUT/logs/vllm_${SLURM_JOB_ID:-local}.log" "${MAX_MODEL_LEN:-32768}"
cd hda_pipeline
[[ -s data/hda/val.jsonl ]] || python -m hda.generator --out data/hda
[[ -s data/hda_phase2/val.jsonl ]] || python -m hda.generate_phase2 --out data/hda_phase2
P1="bipartite_check common_neighbors connected_components cycle_detection diameter max_flow mst_weight reachability shortest_path triangle_count"
P2="max_clique max_independent_set min_vertex_cover"
COMMON=(--k 5 --n-iter 3 --steps 8 --temperature "$HDA_TEMP" --max-tokens "$HDA_MAXTOK"
        --reasoning-effort "$HDA_EFFORT" --parallel "$PAR" --seeds $SEEDS
        --model "$SERVED_NAME" --base-url "$BASE_URL")
for ph in $PHASES; do
  if [[ $ph == 1 ]]; then
    python -m hda.grid --tasks $P1 --conditions given hidden --data data/hda --out "../$HDA_OUT/phase1" "${COMMON[@]}"
  else
    python -m hda.grid --tasks $P2 --conditions given --data data/hda_phase2 --out "../$HDA_OUT/phase2" "${COMMON[@]}"
  fi
done
cd ..; stop_vllm
echo "[hda] done $(date -u +%FT%TZ)"
