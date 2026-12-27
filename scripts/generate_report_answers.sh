#!/usr/bin/env bash
# Generate and judge report answers until every one is done, waiting out provider limits.
# Commits after each pass, because report runs refuse to start from an uncommitted tree.
set -u
cd "$(dirname "$0")/.."

ANSWERS=results/answers_report_main.jsonl
VERDICTS=results/judgements_report_main.jsonl
RATE_LIMITED=3
WAIT_S=${WAIT_S:-1800}

commit_if_changed() {  # $1 = file, $2 = message prefix
    if ! git diff --quiet -- "$1"; then
        git add "$1" && git commit -q -m "$2 ($(wc -l < "$1") lines)"
    fi
}

while true; do
    uv run python -m finrag.evaluation.answer_eval generate --split report \
        --setups dense dense_rerank hybrid_rerank hybrid_rerank_table --tag main
    gen=$?
    commit_if_changed "$ANSWERS" "results: report answers"

    uv run python -m finrag.evaluation.answer_eval judge --split report --tag main
    commit_if_changed "$VERDICTS" "results: report verdicts"

    if [ "$gen" -ne "$RATE_LIMITED" ]; then
        echo "generation finished with exit code $gen"
        exit "$gen"
    fi
    echo "$(date '+%F %T') daily limit reached; next try in $((WAIT_S / 60)) min"
    sleep "$WAIT_S"
done
