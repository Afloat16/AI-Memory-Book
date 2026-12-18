#!/usr/bin/env bash
# In a new scratch directory with the pinned inputs from README.md.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export TMPDIR="$PWD" PYTHONDONTWRITEBYTECODE=1 MEMORY_BOOK_TEXT_BACKEND=python
export PATH="$PWD/node24/node_modules/node-linux-x64/bin:$PATH"
test "$(node --version)" = v24.22.3
test "$(git -C upstream rev-parse HEAD)" = 61a712a1754e7d27b6dee42da32a2c214b003ece
test "$(git -C entrant rev-parse HEAD)" = 02b2716b3d3c95275d293bce63e6e8e76906dcdb
sha256sum -c <<'SUMS'
0a7419e9a3b0230f9fe4a8ff800ea8aa5040aa99eef238dfccf58a15ff1df276  book/src/memory_book/named_recall.py
0c7f2aed6902395e93dd830c9dce96455fc502bd9bca48bd9b31f7906b680c14  fast/src/memory_book/named_recall.py
93df972b753504ee88ac4bb3bc2c2ee5eee6c4381ff8a4197fb9f0f8dfba1522  leaderboard.csv
SUMS

up="$PWD/upstream"
wrapper="$PWD/entrant/wrappers/ai-memory-book"
python "$wrapper/run_official.py" prepare --upstream "$up" --output "$PWD/seed"
for source in book fast; do
    prefix=run
    if [[ "$source" == fast ]]; then prefix=candidate; fi
    export PYTHONPATH="$PWD/$source/src:$wrapper:$PWD/deps"
    python - "$source" <<'PY'
import sys
from pathlib import Path
import memory_book
if Path(memory_book.__file__).resolve().parent != Path(sys.argv[1], "src/memory_book").resolve():
    raise ValueError("incorrect runtime source")
PY
    python -m unittest discover -s "$wrapper/tests"
    python -m unittest discover -s "$source/tests" -p 'test_named_recall*.py'
    for iter in 1 2 3 4 5; do
        out="$PWD/$prefix-$iter"
        mkdir "$out"
        cp seed/*.json "$out/"
        python -m uvicorn ai_memory_book_service:create_app --factory --host 127.0.0.1 --port 8080 >"$out/server.log" 2>&1 &
        pid=$!
        trap 'kill "$pid" 2>/dev/null || true' EXIT
        sleep 2
        kill -0 "$pid"
        status=0
        python "$wrapper/run_official.py" run --upstream "$up" --output "$out" || status=$?
        kill "$pid"
        wait "$pid" || true
        trap - EXIT
        python "$wrapper/run_official.py" verify --upstream "$up" --output "$out" --service-log "$out/server.log"
        echo "Trial $source $iter status $status"
    done
done
python "$here/audit.py" >local-results.json
python "$here/matcher.py" book/src/memory_book/named_recall.py fast/src/memory_book/named_recall.py >local-matcher.json
