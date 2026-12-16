#!/usr/bin/env bash
# Run in a fresh working directory. Use the pinned CPU provider and upstream scorer.
set -euo pipefail
case "${1:-}" in
  precisionmembench|legalbench-rag|selected|all|contracts) track=$1 ;;
  *) echo "Usage: bash benchmarks/replay_amb.sh {contracts|precisionmembench|legalbench-rag|all} NEW_DIRECTORY" >&2; exit 2 ;;
esac
root=$(git rev-parse --show-toplevel)
report="$root/benchmarks/reports/amb-20261210"
mkdir -- "${2:?provide an unused directory}"
work=$(cd "$2" && pwd)
amb="$work/amb"
core="$work/core"
mkdir "$amb" "$core"
git -C "$amb" init -q
git -C "$amb" remote add origin https://github.com/Afloat16/agent-memory-benchmark.git
git -C "$amb" sparse-checkout init --cone
git -C "$amb" sparse-checkout set src tests
# Include the frozen section dependency used by the opt-in v2/v3 contracts.
# Earlier selected providers and the official scoring sources are unchanged.
git -C "$amb" fetch --filter=blob:none --depth 1 origin 100c6c0725645b2a3199bf972fb0ad42ded1d0bd
git -C "$amb" checkout --detach FETCH_HEAD
git -C "$amb" apply "$report/optional-imports.patch"
if ! git -C "$root" cat-file -e 856775d4e0d7fde81fb7ccc922b9922dff2cdd7f^{commit} 2>/dev/null; then
  git -C "$root" fetch --no-tags --filter=blob:none --depth 1 origin 856775d4e0d7fde81fb7ccc922b9922dff2cdd7f
fi
git -C "$root" archive 856775d4e0d7fde81fb7ccc922b9922dff2cdd7f src setup.py pyproject.toml README.md LICENSE | tar -xf - -C "$core"
for variant in '' _routed _subject _tagged _identity _passage _sections; do
  cmp "$root/benchmarks/amb${variant}_provider.py" "$amb/src/memory_bench/memory/ai_memory_book${variant}.py"
done
export AI_MEMORY_BOOK_REPO="$core"
export MEMORY_BOOK_TEXT_BACKEND=native
export AMB_KNOWLEDGE_CACHE="$work/knowledge"
unset AMB_LEGALBENCH_NAMES AMB_PMB_RETURN_CAP PRECISIONMEMBENCH_DATA_PATH
cd "$amb"
uv venv --python 3.12
uv pip install -r "$report/retrieval-requirements.txt" -c "$report/upstream-constraints.txt"
MEMORY_BOOK_BUILD_NATIVE=1 uv pip install --no-deps -e . -e "$core"
py="$amb/.venv/bin/python"
cd "$root"
"$py" -m unittest discover -s tests -p 'test_amb*provider.py' -v
cd "$amb"
run_one() {
  local dataset="$1" split="$2" provider="$3" run="$4"
  uv run --no-sync amb run --dataset "$dataset" --split "$split" --memory "$provider" --name "$run"
  "$py" "$root/benchmarks/audit_amb.py" --amb "$amb" --dataset "$dataset" --run "$run" \
    --freeze "$report/input-freeze.json" --output "$work/audit"
  "$py" - "$report/$dataset/$run/summary.json" "$work/audit/$dataset/$run/summary.json" <<'PYTHON'
import json
import sys

reference, actual = (json.load(open(path)) for path in sys.argv[1:])
for key in ("overall", "groups", "questions_jsonl_sha256", "provider", "official_extra_metrics"):
    if reference[key] != actual[key]:
        raise SystemExit(f"{actual['run']} differs from reference for {key}")
print("Verified", actual["run"], actual["questions_jsonl_sha256"])
PYTHON
}
if [[ "$track" == precisionmembench || "$track" == all ]]; then
  run_one precisionmembench single-turn ai-memory-book ai-memory-book-native
  run_one precisionmembench single-turn ai-memory-book-tagged ai-memory-book-tagged
  run_one precisionmembench single-turn ai-memory-book-subject ai-memory-book-subject
fi
if [[ "$track" == precisionmembench || "$track" == all || "$track" == selected ]]; then
  run_one precisionmembench single-turn ai-memory-book-identity ai-memory-book-identity
  dev="$report/identity-development"
  "$py" "$dev/identity-invariance.py" > "$work/invariance.json"
  cmp "$dev/identity-invariance.json" "$work/invariance.json"
  "$py" "$dev/identity-transfer.py" > "$work/stress.json"
  cmp "$dev/identity-transfer.json" "$work/stress.json"
  cp -r "$report/identity-transfer" "$work/transfer"
  "$py" "$work/transfer/run.py"
  cmp "$report/identity-transfer/results.json" "$work/transfer/results.json"
fi
if [[ "$track" == legalbench-rag || "$track" == all || "$track" == selected ]]; then
  # The upstream Dropbox endpoint can return an HTML page with HTTP 200.
  # Stage the public export in a private cache. Verify all 718 raw files
  # and the original AMB document/query digests before enabling that cache.
  stage="$work/legal-stage"
  suite="$stage/legalbench_rag"
  revision=2b9c248bc8179ef0908fd6ba01d50b156facd48b
  git init -q "$suite"
  git -C "$suite" fetch --depth=1 https://huggingface.co/datasets/awinml/legalbench-rag "$revision"
  git -C "$suite" checkout -q --detach "$revision"
  (
    cd "$suite"
    echo 'dd2643b7b77d2999a7abaa1e992a83f88d9a0b7192d33180fe5636e53e77577b  SHA256SUMS' | sha256sum -c -
    sha256sum --strict --status -c SHA256SUMS
    touch .complete
  )
  AMB_KNOWLEDGE_CACHE="$stage" "$py" -B - "$root/benchmarks" "$report/input-freeze.json" <<'PYTHON'
import json
from pathlib import Path
import sys

sys.path.insert(0, sys.argv[1])
from audit_amb import FREEZE_SHA, check, digest, input_digest
from memory_bench.dataset import get_dataset

raw = Path(sys.argv[2]).read_bytes()
check(digest(raw) == FREEZE_SHA, "input freeze mismatch")
expected = json.loads(raw)["datasets"]["legalbench-rag"]
dataset = get_dataset("legalbench-rag")
for key, load in (("documents", dataset.load_documents), ("queries", dataset.load_queries)):
    actual = input_digest(load("mini"))
    check(actual == expected[key + "_sha256"], "LegalBench-RAG " + key)
    print("Verified LegalBench-RAG", key, actual)
PYTHON
  mkdir -p "$AMB_KNOWLEDGE_CACHE"
  mv -T "$suite" "$AMB_KNOWLEDGE_CACHE/legalbench_rag"
fi
if [[ "$track" == legalbench-rag || "$track" == all ]]; then
  run_one legalbench-rag mini ai-memory-book-knowledge ai-memory-book-native
  run_one legalbench-rag mini ai-memory-book-routed ai-memory-book-routed
fi
if [[ "$track" == legalbench-rag || "$track" == all || "$track" == selected ]]; then
  run_one legalbench-rag mini ai-memory-book-passage ai-memory-book-passage
fi
