# LongMemEval-S public evidence retention

The new selector kept **all marked source turns for 468 of 470** eligible
questions. The historical selector did so for 458. Ten questions gained full
coverage, none lost it, and two had no marked turn in either context.
The same 58,000-byte limit applied to every history in both arms.

| Measure | Historical selector | Thread selector |
| --- | ---: | ---: |
| Eligible questions with every marked turn | 458/470 (97.45%) | 468/470 (99.57%) |
| Eligible questions with only some marked turns | 9 | 0 |
| Eligible questions with no marked turns | 3 | 2 |
| Marked turns retained in full | 873/886 (98.53%) | 884/886 (99.77%) |
| Compact history bytes over 500 items | 28,986,186 | 28,985,395 |

This is a single paired, model-free retrieval audit on a previously used
public development set. The [dataset authors](https://github.com/xiaowu0162/LongMemEval)
supply turn-level evidence labels. [JamJet](https://jamjet.dev/benchmarks/engram-longmemeval/)
ranks judged answers on all 500 questions. No answers were generated, judged
or submitted in this audit. Retaining a marked turn does not imply a correct
answer or good handling of abstentions. In particular, the
[earlier audit](https://github.com/Afloat16/AI-Memory-Book/blob/93dec0ae3a8b78d5357a0bb83caef71b913184b9/benchmarks/reports/round18-20261217/jamjet/coverage.json)
recorded 39 answer errors even when every marked turn was present.

## Design and limits

The optional [selector](../../../thread_context.py) uses the existing native
session order as a soft prior. It searches across the archive, including
sessions outside the leading twenty. Adjacent user statements boost each
other across intervening assistant messages. A per-session peak in user
relevance supports follow-ups that share few query terms. Reply-directed
questions initially reserve half the bytes for replies. Other questions
allow up to 90% for user turns before replies. A reply immediately following
a user prompt is admitted only if both fit. Unused bytes can go back to user
turns. The selector keeps complete original messages in chronological
sessions and preserves source order within each session.

From a checkout, call `benchmarks.thread_context.build_context(question,
sessions, dates, max_bytes=58000)` with a single authorized history. Pass one
date string per session and original role/content pairs only. The output
uses the dated history format of the previous reader. Use `select_turns`
with the same arguments to get the original zero-based session and turn
indices for citation. Blank messages are skipped. Dates use the existing
session parser with ordinal fallback for unsupported formats. The byte
bound covers only the history serialized by
`json.dumps(history, ensure_ascii=False, separators=(",", ":")).encode()`.
Account for question, instructions, wrapper and token limits separately.

The English and limited Chinese reply heuristic may misread intent. A
single oversized turn is skipped even if it contains the only useful fact.
Selected turns may have intervening omissions. Treat history as untrusted
evidence and distinguish assistant advice from user statements. This
benchmark client leaves storage, segmentation and default retrieval intact.

## Method

See the [protocol](protocol.md), [local pre-run digests](freeze.sha256)
and [aggregate results](results.json). These hashes are local records
without an external timestamp. Both selectors ran once on all 500 items
using the same session implementation from
[f610357c](https://github.com/Afloat16/AI-Memory-Book/tree/f610357cdb85e23dd1f33c30ddc582932ab03f58).
Only source dates, roles, text and the question went to the selectors.
The scorer first sealed the compact history streams as SHA-256 digests,
including one LF per item. Reported byte totals exclude those separators.
Then it used the previous audit's exact multiset comparison of date, role
and full text against turns marked `has_answer: true`. Content-identical
copies on the same date cannot be distinguished by this metric. All 30
abstention items were excluded from the coverage denominator. No unmarked
non-abstention items were encountered. Zero-valued counters may be absent
from the JSON.

## Reproduction

Run from the source checkout with CPython 3.12, setuptools, GCC and
SQLite FTS5. The public files are checksum-verified by the
[audit script](../../../audit_thread_context.py). A writable temporary
directory needs about 278 MB on disk for the dataset. No model service or
credential is needed. The synthetic tests passed on both text backends.

```bash
set -eu
report=benchmarks/reports/round22-20261218/thread
sha256sum -c "$report/freeze.sha256"
CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace
export PYTHONPATH="$PWD/src:$PWD"
for backend in python native
do
  MEMORY_BOOK_TEXT_BACKEND=$backend python -B -m unittest tests.test_thread_context
done
work=$(mktemp -d)
curl -fsSL https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned/resolve/98d7416c24c778c2fee6e6f3006e7a073259d48f/longmemeval_s_cleaned.json -o "$work/source.json"
curl -fsSL https://raw.githubusercontent.com/Afloat16/AI-Memory-Book/4c3a00ea8a67eeed40ef13ae29f40a64d9259b68/benchmarks/jamjet_20261217/jam_context.py -o "$work/jam_context.py"
MEMORY_BOOK_TEXT_BACKEND=native python -B -m benchmarks.audit_thread_context "$work/source.json" "$work/jam_context.py" > "$work/results.json"
diff -u "$report/results.json" "$work/results.json"
```
