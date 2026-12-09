# Per-model settings for the cross-model runs (R1/R2/R4). Source AFTER
# scripts/qwen14b/env.sh and BEFORE scripts/qwen14b/common.sh:
#   XMODEL=mistral|gptoss|qwen36 source scripts/xmodel/model_env.sh
# Sets MODEL_PATH, SERVED_NAME, VLLM_EXTRA_ARGS, MAX_TOKENS, GRAPH_HARNESS_EXTRA_BODY
# and XROOT (the results/<model>/ folder). Everything else (temperature 0,
# 32k context, 8 steps, 30 s tool limit, sandbox without network) is the same as
# for Qwen3-14B. Any model-specific change is listed here and in the README.

case "${XMODEL:?set XMODEL=mistral|gptoss|qwen36}" in
  mistral)
    export MODEL_PATH=/common/data/models/mistralai--Mistral-Small-3.1-24B-Instruct-2503
    export SERVED_NAME=mistral-small-3.1-24b
    export XROOT=results/mistral-small-24b
    # Official Mistral loading path (tekken tokenizer, consolidated weights);
    # images are never sent, so the vision encoder gets no input budget.
    export VLLM_EXTRA_ARGS="--tokenizer-mode mistral --config-format mistral --load-format mistral --limit-mm-per-prompt {\"image\":0} ${VLLM_EXTRA_ARGS_ADD:-}"
    : "${MAX_TOKENS:=768}"
    ;;
  gptoss)
    export MODEL_PATH=/common/data/models/openai--gpt-oss-20b
    export SERVED_NAME=gpt-oss-20b
    export XROOT=results/gpt-oss-20b
    # Reasoning model: reasoning tokens count against max_tokens. Settings chosen
    # by the smoke test (see results/gpt-oss-20b/README.md).
    # gpt-oss calls its built-in "python" tool instead of writing a ```python block;
    # with no tool declared vLLM drops the call (empty reply, 0/20 in the first smoke).
    # So we declare one function tool, run_python(code), matching the protocol text
    # ('{"tool": "run_python", ...}'), and the client renders the call as a ```python
    # block (models.py _tool_calls_as_text). The harness text is unchanged.
    if [[ -z "${GRAPH_HARNESS_EXTRA_BODY:-}" ]]; then
      export GRAPH_HARNESS_EXTRA_BODY='{"reasoning_effort": "low", "tools": [{"type": "function", "function": {"name": "run_python", "description": "Run Python code in the sandbox (G is the graph, networkx as nx). Returns stdout.", "parameters": {"type": "object", "properties": {"code": {"type": "string", "description": "Python source to run"}}, "required": ["code"]}}}]}'
    fi
    # The optimizer critic writes harness edits, not code: no tool, same effort.
    export GRAPH_HARNESS_CRITIC_EXTRA_BODY="${GRAPH_HARNESS_CRITIC_EXTRA_BODY:-{\"reasoning_effort\": \"low\"\}}"
    export VLLM_EXTRA_ARGS_ADD="--enable-auto-tool-choice --tool-call-parser openai ${VLLM_EXTRA_ARGS_ADD:-}"
    : "${MAX_TOKENS:=768}"
    export VLLM_EXTRA_ARGS="${VLLM_EXTRA_ARGS_ADD:-}"
    ;;
  qwen36)
    export MODEL_PATH=/common/data/models/Qwen--Qwen3.6-27B
    export SERVED_NAME=qwen3.6-27b
    export XROOT=results/qwen3.6-27b
    : "${MAX_TOKENS:=768}"
    export VLLM_EXTRA_ARGS="${VLLM_EXTRA_ARGS_ADD:-}"
    ;;
  *) echo "unknown XMODEL=$XMODEL" >&2; return 2 2>/dev/null || exit 2 ;;
esac
export Q14="$XROOT"   # exp_lib.sh log/output root
# First start of a new model on a node is slow (imports, weight load, compile).
export VLLM_STARTUP_TIMEOUT="${VLLM_STARTUP_TIMEOUT:-1800}"
echo "[xmodel] $XMODEL model=$MODEL_PATH served=$SERVED_NAME max_tokens=$MAX_TOKENS extra_body=${GRAPH_HARNESS_EXTRA_BODY:-none} vllm_extra='${VLLM_EXTRA_ARGS}'"
