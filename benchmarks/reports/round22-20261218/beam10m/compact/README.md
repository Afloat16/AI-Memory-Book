# Compact retrieval at a common byte limit

This experiment uses only an existing synthetic development fixture with
100 shuffled date blocks, 20,000 messages, 30 questions and 228 text spans.
The fixture and earlier aggregate results were known during design. The
[candidate and evaluation scripts](freeze.sha256) were fixed before this
comparison. No public data, reader, judge or external services were used.

## Exact evidence retained

The two 98,000-byte methods preserve every serialized row in the initial
38,000-byte selection. Both limits are per query for the history, including
newlines between blocks. For a hit, the literal target text must survive
at its original date and one-based turn position. A complete result must
retain every required span in chronology.

| Synthetic development check | Original 38k | Original rankings at 98k | Candidate 98k |
|---|---:|---:|---:|
| Multi-session spans | 63/110 | 75/110 | 96/110 |
| Ordering spans | 58/118 | 80/118 | 101/118 |
| All spans | 121/228 | 155/228 | 197/228 |
| Complete multi-session histories | 0/15 | 0/15 | 9/15 |
| Complete ordering histories | 1/15 | 1/15 | 5/15 |
| Complete histories overall | 1/30 | 1/30 | 14/30 |
| Turn occurrences | 7,327 | 20,198 | 19,673 |
| Total history bytes | 1,138,742 | 2,938,531 | 2,939,024 |

The candidate recovered 42 more spans at the same maximum budget. All
retrieved messages in this fixture fit in full for all methods. The
candidate still missed 31 required spans and 16 complete histories.
These results do not establish an advantage on natural conversations
or a benchmark score.

## Method

The [control](control.py) continues the original user and reply rankings
with the original excerpt sizes. The [candidate](selector.py) builds
a reusable user-term index. It gives extra weight to uncommon query
terms, one hop of potential aliases from user statements, first-hand
actions, and nearby user turns within the same dated block. Repeated
templates and hypothetical statements receive less weight. The selector
also reserves space for matching dates absent from the first pass and
replies whose initiating prompts were selected. Its only runtime inputs
are the history, its dates and the question.

The additional user and reply windows are limited to 345 and 420
characters respectively, using the project's contiguous original-text
excerpt routine. Omitted ends carry an ellipsis. The initial rows retain
their original windows. A separate [long-message test](test_compact.py)
checks the original text, route value, omission markers, parent linkage
and byte cap with mixed Chinese and English text. English heuristics and
template frequency may behave differently on other data.

## Reproduction

Use Linux, Python 3.12 and SQLite FTS5. Set BOOK to the AI-Memory-Book
checkout with its native text extension built. From this directory run

```bash
set -eu
sha256sum -c freeze.sha256
export PYTHONPATH="$BOOK/src" MEMORY_BOOK_TEXT_BACKEND=native LC_ALL=C.UTF-8
python -B -m unittest test_compact
python -B probe.py > check-candidate.json
python -B control.py > check-control.json
cmp candidate.json check-candidate.json
cmp control.json check-control.json
```
