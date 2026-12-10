#!/usr/bin/env bash
# Run in a fresh working directory. Use the pinned CPU provider and upstream scorer.
set -euo pipefail
case "${1:-}" in
  precisionmembench|legalbench-rag|all|contracts) track=$1 ;;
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
git -C "$amb" fetch --filter=blob:none --depth 1 origin 3fba26f11451e7f27c9864249523dccaef34c2ac
git -C "$amb" checkout --detach FETCH_HEAD
git -C "$amb" apply "$report/optional-imports.patch"
if ! git -C "$root" cat-file -e 856775d4e0d7fde81fb7ccc922b9922dff2cdd7f^{commit} 2>/dev/null; then
  git -C "$root" fetch --no-tags --filter=blob:none --depth 1 origin 856775d4e0d7fde81fb7ccc922b9922dff2cdd7f
fi
git -C "$root" archive 856775d4e0d7fde81fb7ccc922b9922dff2cdd7f src setup.py pyproject.toml README.md LICENSE | tar -xf - -C "$core"
for variant in '' _routed _subject _tagged; do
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
}
if [[ "$track" == precisionmembench || "$track" == all ]]; then
  run_one precisionmembench single-turn ai-memory-book ai-memory-book-native
  run_one precisionmembench single-turn ai-memory-book-tagged ai-memory-book-tagged
  run_one precisionmembench single-turn ai-memory-book-subject ai-memory-book-subject
fi
if [[ "$track" == legalbench-rag || "$track" == all ]]; then
  run_one legalbench-rag mini ai-memory-book-knowledge ai-memory-book-native
  run_one legalbench-rag mini ai-memory-book-routed ai-memory-book-routed
fi
