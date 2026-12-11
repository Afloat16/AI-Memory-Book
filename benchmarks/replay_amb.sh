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
if [[ "$track" == legalbench-rag || "$track" == all ]]; then
  run_one legalbench-rag mini ai-memory-book-knowledge ai-memory-book-native
  run_one legalbench-rag mini ai-memory-book-routed ai-memory-book-routed
fi
if [[ "$track" == legalbench-rag || "$track" == all || "$track" == selected ]]; then
  run_one legalbench-rag mini ai-memory-book-passage ai-memory-book-passage
fi
