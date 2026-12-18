# BEAM-10M retrieval extension, 18 December 2026

The extended selector is a development experiment. The measured reader
run still uses the 38,000-byte selector. The extension received no answer
keys, source IDs, categories or model judgments. No answer generation or
grading took place. More retrieved turns do not demonstrate a better score.

## Method

The [selector](selector.py) retains the entire existing 38,000-byte
selection. Its second stage increases the total history limit to 88,000
UTF-8 bytes including delimiters and excluding prompt and question.
Repeated lexical searches give separate weight to query clauses. They
also find nearby user statements, including corrections without literal
matches. The extension considers dates absent from the initial retrieval,
adjacent statements, other lexical matches, and replies together with
their prompts. It emits the union in time and source order.

The [frozen procedure](protocol.md) used one pass over all 200 public
queries. The local [runner](measure.py) checks the exact serialized rows
and original positions of every initial selection against the expanded
one before emitting coordinates. It reproduces the earlier upstream
history digest, `6e060acc891457e0cdea0226fb2b737c030a4a684cb9d2a1ae8b4ab043290cc2`.
The 22,624 initial turn occurrences all survived among 55,262 extended
ones. History volume increased from 7,593,546 to 17,592,643 bytes.
The [size and digest report](public.json) contains no dialogue.

An independent source-coordinate audit found 305 → 422 of 1,307 marked
turns and 62 → 79 complete questions among 175 eligible items.
Multi-session coverage rose from 38 to 44 of 71 targets. Ordering rose
from 62 to 120 of 741. No ordering question retained every source.
An excerpt can omit relevant text despite reaching the right coordinate.
See the [coverage audit](README.md) for exclusions and method.

## Independent synthetic check

Six existing synthetic invariant tests passed before the public run.
A separate generator, written independently of the selector, supplied
100 shuffled blocks, 20,000 messages, 30 questions and 228 marked spans.
The follow-up [probe](probe.py) checks the actual text span and date
ordering. Native and Python outputs were byte-identical.

| Synthetic check | 38,000 bytes | Extension at 88,000 | Continue original rankings at 88,000 |
|---|---:|---:|---:|
| Multi-session spans | 63/110 | 71/110 | 74/110 |
| Ordering spans | 58/118 | 64/118 | 76/118 |
| All spans | 121/228 | 135/228 | 150/228 |
| Complete questions | 1/30 | 1/30 | 1/30 |

The additional [volume control](control.py) was run only on generated
histories after the main freeze. It spent the extra capacity on the
original ranked lists and beat the extension by 15 spans. The public
comparison cannot separate changes in ranking from changes in context
size. Keep the extension experimental pending a stronger equal-budget
comparison.

## Offline reproduction

Use Linux, Python 3.12, SQLite FTS5, DuckDB 1.4.2, and the AI-Memory-Book
checkout with the original `benchmarks.omni_beam10` modules and native text
backend built. Set `BOOK` to its root and `DATA` to the local directory
holding the two checksum-pinned
[BEAM-10M shards](https://huggingface.co/datasets/Mohammadta/BEAM-10M/tree/9b2096193fe74e2837e4713e483351e19817773c/data)
by Tavakoli et al. ([CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)).
Run the standalone scripts from this directory in a fresh copy. The
measurement creates two coordinate logs exclusively. Keep those logs
local. No credentials or external requests are needed.

```bash
set -eu
export PYTHONPATH="$BOOK:$BOOK/src" LC_ALL=C.UTF-8 OPENBLAS_NUM_THREADS=1
sha256sum -c freeze.sha256
sha256sum -c probe.sha256
for backend in native python; do
  MEMORY_BOOK_TEXT_BACKEND=$backend python -B probe.py > "check-$backend.json"
  cmp "synthetic-$backend.json" "check-$backend.json"
done
export MEMORY_BOOK_TEXT_BACKEND=native
python -B control.py > check-control.json
cmp synthetic-control.json check-control.json
python -B measure.py "$DATA" > check-public.json
cmp public.json check-public.json
python -B evaluate_sources.py "$DATA" baseline.jsonl extended.jsonl > check-sources.json
cmp comparison.json check-sources.json
```
