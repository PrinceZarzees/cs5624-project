#!/bin/bash

cd "$(dirname "$0")"

MAX_ITERS=20
ITER=0

while [ $ITER -lt $MAX_ITERS ]; do
    ITER=$((ITER + 1))
    echo "=================================================="
    echo "Spawning agy Ralph Loop (Hypergraph) session #$ITER..."
    echo "=================================================="

    # Pass the prompt and bypass interactive permission prompts
    cat PROMPT.md | agy --dangerously-skip-permissions

    # Circuit Breaker: Check if Task 8 is checked off and no unchecked tasks remain
    if grep -q "\[x\] \*\*Task 8: Compare Against Original Paper Results" PROMPT.md && ! grep -q "^- \[ \]" PROMPT.md; then
        echo "✅ All hypergraph experiment tasks complete. Halting Ralph Loop."
        if command -v osascript &> /dev/null; then
            osascript -e 'display notification "Hypergraph Ralph Loop experiments and report are complete." with title "agy Ralph Loop"'
        fi
        break
    fi

    echo "Cycle #$ITER complete. Restarting in 3 seconds to prevent rate limits..."
    sleep 3
done

if [ $ITER -eq $MAX_ITERS ]; then
    echo "⚠️ Reached MAX_ITERS ($MAX_ITERS). Check PROMPT.md and PROGRESS_LOG.md."
fi