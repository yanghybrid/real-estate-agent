#!/bin/bash

set -u

MODEL="${MODEL:-ollama_chat/gpt-oss:20b}"
MAX_ROUNDS=50
MAX_STALLED=3
STALLED=0

mkdir -p logs

for ((i=1; i<=MAX_ROUNDS; i++)); do

    TASK=$(grep -m1 '^- \[ \]' TASKS.md || true)

    if [ -z "$TASK" ]; then
        echo "All tasks checked. Running final tests."
        python -m pytest -q
        exit $?
    fi

    echo "=================================="
    echo "Round: $i"
    echo "Task: $TASK"
    echo "=================================="

    aider \
        --model "$MODEL" \
        --read AGENTS.md \
        --auto-test \
        --test-cmd "python -m pytest -q" \
        --auto-commits \
        --message "
        Implement the following task completely:

        $TASK

        Inspect the existing project.
        Implement actual working code.
        Add meaningful automated tests.
        Fix test failures.
        Do not weaken tests.

        Mark this task [x] in TASKS.md only after
        implementation and verification succeed.

        If blocked, document the exact blocker.

        Do not stop at planning.
        " \
        TASKS.md \
        2>&1 | tee "logs/round_${i}.log"

    RESULT=${PIPESTATUS[0]}

    NEXT_TASK=$(grep -m1 '^- \[ \]' TASKS.md || true)

    if [ "$RESULT" -ne 0 ] || [ "$TASK" = "$NEXT_TASK" ]; then
        STALLED=$((STALLED + 1))
    else
        STALLED=0
    fi

    if [ "$STALLED" -ge "$MAX_STALLED" ]; then
        echo "No progress after 3 attempts."
        echo "Check logs for errors."
        exit 1
    fi

    sleep 3

done

echo "Maximum development rounds reached."
exit 1
