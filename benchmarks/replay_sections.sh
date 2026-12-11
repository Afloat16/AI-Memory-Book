#!/usr/bin/env bash
# Reproduce the frozen LegalBench-RAG section provider in a fresh directory.
set -euo pipefail
SECTIONS_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
SECTIONS_REPORT="$SECTIONS_ROOT/benchmarks/reports/round3-20261210/legalbench-rag"
SECTIONS_DEPS="$SECTIONS_ROOT/benchmarks/reports/amb-20261210"
SECTIONS_AMB_COMMIT="100c6c0725645b2a3199bf972fb0ad42ded1d0bd"
SECTIONS_CORE_COMMIT="856775d4e0d7fde81fb7ccc922b9922dff2cdd7f"
if [[ ! "$SECTIONS_AMB_COMMIT" =~ ^[0-9a-f]{40}$ ]]; then
  printf '%s\n' 'Pin SECTIONS_AMB_COMMIT to the published AMB artifact commit before replay.' >&2
  exit 2
fi
mkdir -- "${1:?provide a fresh working directory}"
SECTIONS_WORK="$(cd -- "$1" && pwd)"
SECTIONS_AMB="$SECTIONS_WORK/amb"
SECTIONS_CORE="$SECTIONS_WORK/core"
for SECTIONS_PATH in "$SECTIONS_AMB" "$SECTIONS_CORE"; do
  git init -q "$SECTIONS_PATH"
  git -C "$SECTIONS_PATH" sparse-checkout init --cone
done
git -C "$SECTIONS_AMB" remote add origin https://github.com/Afloat16/agent-memory-benchmark.git
git -C "$SECTIONS_AMB" sparse-checkout set src tests
git -C "$SECTIONS_AMB" fetch --depth=1 --filter=blob:none --no-tags origin "$SECTIONS_AMB_COMMIT"
git -C "$SECTIONS_AMB" checkout --detach FETCH_HEAD
test "$(git -C "$SECTIONS_AMB" rev-parse HEAD)" = "$SECTIONS_AMB_COMMIT"
if git -C "$SECTIONS_AMB" apply --check "$SECTIONS_DEPS/optional-imports.patch" 2>/dev/null; then
  git -C "$SECTIONS_AMB" apply "$SECTIONS_DEPS/optional-imports.patch"
elif ! git -C "$SECTIONS_AMB" apply --reverse --check "$SECTIONS_DEPS/optional-imports.patch" 2>/dev/null; then
  printf '%s\n' 'The recorded optional dependency import patch no longer matches AMB.' >&2
  exit 2
fi
git -C "$SECTIONS_CORE" remote add origin https://github.com/Afloat16/AI-Memory-Book.git
git -C "$SECTIONS_CORE" sparse-checkout set src
git -C "$SECTIONS_CORE" fetch --depth=1 --filter=blob:none --no-tags origin "$SECTIONS_CORE_COMMIT"
git -C "$SECTIONS_CORE" checkout --detach FETCH_HEAD
test "$(git -C "$SECTIONS_CORE" rev-parse HEAD)" = "$SECTIONS_CORE_COMMIT"
for SECTIONS_VARIANT in '' _routed _passage _sections; do
  cmp -- "$SECTIONS_ROOT/benchmarks/amb${SECTIONS_VARIANT}_provider.py" \
    "$SECTIONS_AMB/src/memory_bench/memory/ai_memory_book${SECTIONS_VARIANT}.py"
done
cmp -- "$SECTIONS_REPORT/ai_memory_book_sections.py" "$SECTIONS_ROOT/benchmarks/amb_sections_provider.py"
export AI_MEMORY_BOOK_REPO="$SECTIONS_CORE"
export MEMORY_BOOK_TEXT_BACKEND=native
export AMB_KNOWLEDGE_CACHE="$SECTIONS_WORK/knowledge"
unset AMB_LEGALBENCH_NAMES HINDSIGHT_EVAL_KNOWLEDGE_CACHE
uv venv --python 3.12 "$SECTIONS_AMB/.venv"
SECTIONS_PY="$SECTIONS_AMB/.venv/bin/python"
uv pip install --python "$SECTIONS_PY" -r "$SECTIONS_DEPS/retrieval-requirements.txt" \
  -c "$SECTIONS_DEPS/upstream-constraints.txt"
MEMORY_BOOK_BUILD_NATIVE=1 uv pip install --python "$SECTIONS_PY" --no-deps \
  -e "$SECTIONS_AMB" -e "$SECTIONS_CORE"
"$SECTIONS_PY" - "$SECTIONS_REPORT" "$SECTIONS_WORK" <<'PYTHON'
from pathlib import Path
import hashlib,json,shutil,sys
from memory_book._text_backend import BACKEND_NAME

report,work=map(Path,sys.argv[1:])
assert BACKEND_NAME=='native', 'Native backend required'
freeze_path=report/'freeze.json'
assert hashlib.sha256(freeze_path.read_bytes()).hexdigest()=='934586ef413fc39127421b273b51bb4d91ace5f412c541ca7f4f3ae387dd7e50'
freeze=json.loads(freeze_path.read_text())
assert freeze['core']=='856775d4e0d7fde81fb7ccc922b9922dff2cdd7f'
for name,expected in freeze['source_files'].items():
    actual=hashlib.sha256((report/name).read_bytes()).hexdigest()
    assert actual==expected, f'Frozen source mismatch: {name}'
assert shutil.disk_usage(work).free>1200*1024**2, 'At least 1200 MiB free required before ingestion'
print('Verified frozen provider, development evidence, native backend and disk space')
PYTHON
cd "$SECTIONS_ROOT"
"$SECTIONS_PY" -m unittest tests.test_amb_sections_provider -v
cd "$SECTIONS_AMB"
"$SECTIONS_AMB/.venv/bin/amb" run --dataset legalbench-rag --split mini \
  --memory ai-memory-book-sections --name ai-memory-book-sections
SECTIONS_STORE="$SECTIONS_AMB/outputs/legalbench-rag/ai-memory-book-sections/_store/mini/all"
SECTIONS_RESULT="$SECTIONS_AMB/outputs/legalbench-rag/ai-memory-book-sections/retrieval/mini.json"
"$SECTIONS_PY" "$SECTIONS_REPORT/audit_sections.py" \
  "$SECTIONS_STORE/ai-memory-book-retrieval.jsonl" "$SECTIONS_RESULT" \
  > "$SECTIONS_WORK/source-audit.json"
"$SECTIONS_PY" "$SECTIONS_REPORT/portable_audit_store.py" \
  --store "$SECTIONS_STORE" --output-dir "$SECTIONS_WORK/store-audit"
"$SECTIONS_PY" - "$SECTIONS_REPORT" "$SECTIONS_WORK" <<'PYTHON'
from pathlib import Path
import json,sys

report,work=map(Path,sys.argv[1:])
reference=json.loads((report/'full-source-audit.json').read_text())
actual=json.loads((work/'source-audit.json').read_text())
assert actual==reference, f'Source audit differs: {actual}'
reference_store=json.loads((report/'full-store-audit.json').read_text())
actual_store=json.loads((work/'store-audit/full-store-audit.json').read_text())
for key in ('documents','native_sessions_equal_originals','directory_equals_originals','document_content_receipt_sha256'):
    assert actual_store[key]==reference_store[key], f'Store audit differs for {key}'
print('Verified 776 questions, 714 stored originals, full source audit and exact score:',actual['score'])
print('Source receipt SHA256:',actual['receipt_sha256'])
PYTHON
