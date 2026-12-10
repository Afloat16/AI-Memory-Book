#!/usr/bin/env bash
# Use a sparse checkout of the reviewed evidence and original scorer.
set -euo pipefail
root=$(git rev-parse --show-toplevel)
mkdir -- "${1:?provide a new working directory}"
work=$(cd "$1" && pwd)
git init -q "$work/memos"
cd "$work/memos"
git remote add origin https://github.com/Afloat16/memos.git
git sparse-checkout init --cone
git sparse-checkout set benchmarks/leaderboard scripts/dataset/locomo/data scripts/lib
git fetch --depth 1 --filter=blob:none --no-tags origin 2f461a23f7c9abf92f3d7d483edf39e18700ba53
git checkout --detach FETCH_HEAD
artifacts=benchmarks/leaderboard/artifacts/ai-memory-book
cmp "$root/benchmarks/dialogue_retrieval.py" "$artifacts/dialogue.py"
cmp "$root/benchmarks/reports/amb-20261210/locomo/measurement.json" "$artifacts/measurement.json"
bash "$artifacts/reproduce.sh" "$work/replay"
