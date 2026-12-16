#!/bin/bash
# Run the same public evaluator/importer, from a fresh fixed upstream checkout.
set -euo pipefail
report="$(cd "$(dirname "$0")" && pwd -P)"
book="$(cd "$report/../../.." && pwd -P)"
ade="$(cd "${1:?Usage: bash reproduce_ade.sh PATH_TO_ADEBENCH NEW_OUTPUT_DIR}" && pwd -P)"
out="$(python -c 'from pathlib import Path; import sys; print(Path(sys.argv[1]).resolve())' "${2:?new output directory required}")"
test "$(git -C "$ade" rev-parse HEAD)" = 02784f2b66ee4b1632850fd0142fa6c64c5ccaac
test -z "$(git -C "$ade" status --porcelain --untracked-files=no)"
mkdir "$out"
unset PYTHONOPTIMIZE
# Do not inherit custom evaluator policy overrides.
while IFS='=' read -r k _; do if [[ "$k" == ADEBENCH_* ]]; then unset "$k"; fi; done < <(env)
export PYTHONPATH="$book/src:$book:$ade:$report" MEMORY_BOOK_TEXT_BACKEND=native ADEBENCH_TZ=UTC ADEBENCH_LIVE_STATE_KEY="" PYTHONHASHSEED=0
cd "$ade"
for trial in 1 2 3; do
 for set in quick public2; do
  for mode in baseline anchor; do
   if [[ "$mode" == baseline ]]; then adapter=adebench.ai_memory_book:AiMemoryBookAdapter; else adapter=round12_adapter:Round12Adapter; fi
   run="$out/$mode-$set-$trial"
   mkdir -p "$run/reports"
   export ADEBENCH_AI_MEMORY_BOOK_DB="$run/memory.sqlite"
   python -B examples/ai_memory_book_import.py --set "sets/$set" --database "$ADEBENCH_AI_MEMORY_BOOK_DB" --receipt "$run/import.json" > "$run/import.log"
   python -B -m adebench --adapter "$adapter" --brain ai-memory-book:local --door recall --cases "sets/$set/cases" --history "$run/reports" --sections door updates time abstention --no-sandbox-test --write-back > "$run/eval.log"
   python - "$run" <<'PY'
import json,sys
from pathlib import Path
from adebench.site import core
from memory_book import MemoryBook
from adebench.ai_memory_book import DEFAULT_PROJECT
p=Path(sys.argv[1]); files=list((p/'reports').glob('*.json'))
if len(files)!=1: raise RuntimeError("missing complete upstream report")
report=json.loads(files[0].read_text())
with MemoryBook(p/'memory.sqlite') as b:
    if len(b.export(project=DEFAULT_PROJECT)) != json.loads((p/'import.json').read_text())['records']:
        raise RuntimeError("source count differs after cleanup")
points,denominator,missing=core(report)
if denominator!=55 or missing: raise RuntimeError("incomplete Core")
for section in report['sections']:
    if section['name'] in ('door','updates','time','abstention') and (section['counts']['ERROR'] or section['counts']['SKIP']):
        raise RuntimeError("incomplete scored section")
print(p.name,points,denominator)
PY
  done
 done
done
