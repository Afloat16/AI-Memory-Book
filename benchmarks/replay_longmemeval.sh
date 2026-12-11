#!/usr/bin/env bash
# Fetch the exact reviewed MemOS artifacts, then perform three fresh full runs.
set -euo pipefail
LME_CORE_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
LME_MEMOS_COMMIT="d3912fd6196e42157b0f36a51a897d841d2c40ed"
if [[ ! "$LME_MEMOS_COMMIT" =~ ^[0-9a-f]{40}$ ]]; then
    printf '%s\n' 'Pin LME_MEMOS_COMMIT to the published MemOS artifact commit before replay.' >&2
    exit 2
fi
mkdir -- "${1:?provide a fresh working directory}"
LME_REPLAY_WORK="$(cd -- "$1" && pwd)"
LME_MEMOS_ROOT="$LME_REPLAY_WORK/memos"
git init -q "$LME_MEMOS_ROOT"
git -C "$LME_MEMOS_ROOT" remote add origin https://github.com/Afloat16/memos.git
git -C "$LME_MEMOS_ROOT" sparse-checkout init --cone
git -C "$LME_MEMOS_ROOT" sparse-checkout set benchmarks/leaderboard/artifacts/ai-memory-book-longmemeval-s
git -C "$LME_MEMOS_ROOT" fetch --depth=1 --filter=blob:none --no-tags origin "$LME_MEMOS_COMMIT"
git -C "$LME_MEMOS_ROOT" checkout --detach FETCH_HEAD
test "$(git -C "$LME_MEMOS_ROOT" rev-parse HEAD)" = "$LME_MEMOS_COMMIT"
LME_ARTIFACT_DIR="$LME_MEMOS_ROOT/benchmarks/leaderboard/artifacts/ai-memory-book-longmemeval-s"
cmp -- "$LME_CORE_ROOT/benchmarks/session_retrieval.py" "$LME_ARTIFACT_DIR/session_retrieval.py"
bash "$LME_ARTIFACT_DIR/reproduce.sh" "$LME_REPLAY_WORK/replay"
