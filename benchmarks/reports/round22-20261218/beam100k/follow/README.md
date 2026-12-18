# BEAM 100K retrieval experiment, 18 December 2026

**Keep this candidate experimental.** Under the existing 58,000-byte
limit, the new method retained every annotated turn for two additional
questions overall. It also lost 14 individual source turns in summarization
and one in event ordering. Nothing here demonstrates better answers or
a leaderboard result. No reader, judge or external service ran.

## Design and controls

The paired baseline ranks intact exchanges and initially allocates up to
90% of space to user statements. The new [selector](topic_cover.py) gives
additional weight to distinct query terms, previously unrepresented
sessions and terms shared across the two sides of an exchange. It discounts
large messages. Its initial user-statement allocation is 30% for overview
requests, 45% for questions asking about past replies and 90% otherwise.
It then adds replies with their initiating messages and fills residual
space with user turns. Both methods emit complete dated turns in order.
The candidate reuses one local SQLite index per conversation.

Six independent [synthetic tests](test_topic_cover.py) passed. On the
four-topic home repair example, the candidate retained all four requested
pieces of advice in 7,003 bytes. The baseline retained one in 7,146 bytes.
This result did not transfer to the public summarization subset.

The existing paired aggregate results informed the design. The
[protocol](protocol.md), candidate, baseline, tests and evaluator were
[fixed](freeze.sha256) before a single pass over the public dataset.
The [audit](audit.py) recreates the original adapter's dated inputs locally.
The digest of all 400 paired outputs matches the earlier upstream adapter
digest, `efe1a0e70bddf34e5622a9349be65f55a82fad23fce2c927bfba235c74ad4585`.
No target answer or rubric is evaluated. Both selectors see only question
text, role/content and session dates. The evaluator resolves source IDs
after both contexts exist. It compares exact date, role and full text with
multiplicity. Ten of the 5,732 original turns duplicate an earlier tuple,
so identical occurrences cannot be disambiguated by ID.

## Single-pass results

The public snapshot spans 20 conversations and 90 sessions. All 400 queries
count for size. Forty abstention items lack source annotations and five
other items have empty sources. They contribute no source metrics. The
[full aggregate](result.json) includes changes in both directions.

| Measure | Paired | Candidate |
|---|---:|---:|
| All annotated sources | 289/355 (81.41%) | 291/355 (81.97%) |
| At least one source | 345/355 (97.18%) | 349/355 (98.31%) |
| Individual turns | 858/1,094 (78.43%) | 852/1,094 (77.88%) |
| Total compact JSON bytes | 23,080,556 | 23,096,104 |
| Maximum bytes | 58,000 | 58,000 |

Each arrow runs from paired to candidate. Gains and losses count questions
whose complete-source status changed.

| Dimension | All sources | Gained / lost | Any source | Retained turns |
|---|---:|---:|---:|---:|
| Multi-session reasoning | 29 → 30 of 40 | 1 / 0 | 40 → 40 | 133 → 135 of 165 |
| Summarization | 3 → 1 of 36 | 1 / 3 | 34 → 33 | 109 → 95 of 283 |
| Event ordering | 37 → 36 of 40 | 0 / 1 | 40 → 40 | 225 → 224 of 230 |
| Information extraction | 25 → 28 of 40 | 3 / 0 | 33 → 37 | 48 → 54 of 68 |
| Preference following | 38 → 39 of 39 | 1 / 0 | 38 → 39 | 46 → 47 of 47 |
| Contradiction resolution | 38 → 38 of 40 | 0 / 0 | 40 → 40 | 85 → 85 of 88 |
| Instruction following | 40 → 40 of 40 | 0 / 0 | 40 → 40 | 52 → 52 of 52 |
| Knowledge update | 39 → 39 of 40 | 0 / 0 | 40 → 40 | 86 → 86 of 87 |
| Temporal reasoning | 40 → 40 of 40 | 0 / 0 | 40 → 40 | 74 → 74 of 74 |
| Abstention | No annotations | — | — | — |

Six complete gains and four losses leave a net increase of 0.56 percentage
points. Eighteen questions retained more turns and sixteen retained fewer.
On summarization alone, nine gained turns and fifteen lost turns. The
experiment changes both ranking and allocation, so it cannot isolate the
cause of those losses. No per-dimension routing or second variant was
evaluated after observing this result.

## Reproduction

Use Linux, CPython 3.12, DuckDB 1.4.2, GCC and SQLite FTS5. Point `BOOK` to
a prepared [AI-Memory-Book checkout](https://github.com/Afloat16/AI-Memory-Book/tree/405299b978c5a01f7e6eb62ad494e5d9472fb59c)
with its native extension and `DATA` to the local
[BEAM 100K Parquet](https://huggingface.co/datasets/Mohammadta/BEAM/resolve/3205395e897e7318c7b094ef4e6047b9b82dbb03/data/100K-00000-of-00001.parquet)
by Tavakoli et al. ([CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)).
The script checks the dataset SHA-256 before parsing. From this directory
the first two commands verify files and aggregates without the dataset.

```bash
sha256sum -c freeze.sha256
python -B verify.py
export PYTHONPATH="$BOOK:$BOOK/src" MEMORY_BOOK_TEXT_BACKEND=native LC_ALL=C.UTF-8
python -B -m unittest test_topic_cover
python -B audit.py "$DATA" > reproduced.json
cmp result.json reproduced.json
```
