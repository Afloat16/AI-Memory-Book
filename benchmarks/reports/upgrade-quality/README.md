# AI-Memory-Book 2.0.0.dev1 · 29 December 2026

This source preview builds on [b40e9edd](https://github.com/Afloat16/AI-Memory-Book/commit/b40e9eddd0aa26a47f9867ae5b6732e7da734ef9).
The stable installer still targets v1.0.0. No tag, package release or
archive migration accompanies this change. Schema 4, source IDs, the
content hash, default ranking and persistent recall cache version 26 stay
in place. No external service is needed for these local features.

## Try a bounded import

From the checkout root, set `PYTHONPATH=src` or install this checkout in
a separate environment. Use a disposable database for the first trial.

```sh
export PYTHONPATH=src
python -m memory_book --db trial.db import --atomic sessions.json
python -m memory_book --db trial.db recall "Who is the Quarry owner?" --project sites --fact-recall --json
```

```python
from memory_book import MemoryBook

with MemoryBook("trial.db") as book:
    receipts = book.ingest_many([
        dict(project="sites", session_id=f"note-{day}", created_at=f"2026-03-0{day}",
             messages=[dict(role="user", content=f"Quarry owner: {owner}.")])
        for day, owner in [(1, "Dale Hunt"), (2, "Jamie Gray")]
    ])
    print(receipts)
```

`ingest_many` normalizes the full iterable before taking one SQLite writer
lock. It keeps per-record receipts in order. Only the final revision becomes
visible. A storage error rolls back the complete batch, including both FTS
indexes, cache invalidation and metadata. Unchanged inputs do not advance
the revision. A moved session can empty its chapter, so later inputs cannot
inherit a deleted title. Directory summaries and required reindexing run
once per affected chapter.

A large batch holds more input in memory and keeps other writers waiting
during segmentation. Split a feed into finite chunks if each chunk can
commit independently. Ordinary CLI imports keep their per-session commits.
Single-session replays can now skip segmentation using a read snapshot.
Changes still resolve inherited fields again under the writer lock.

For rollback, stop writers and switch back to the stable package. Existing
archives need no conversion. Before trying production data, create a
verified backup with `python -m memory_book --db archive.db backup --output before-v2.db`.
Switching code versions keeps committed imports. A pre-import backup can
also be opened separately to inspect earlier data.

## Paired local archive results

[Raw measurements and source digests](archive.json) cover 320 synthetic
sessions, shared tasks, interleaved projects, English and Chinese text,
18 questions, a 2,400-character limit and 360 primed hits per run. Three
arms rotated over six rounds for every backend and segmentation, for 108
fresh runs. The table gives the median ratio of parent time to preview
time across the six backend and segmentation combinations. Each input
time is the median of the six per-run medians. Write and replay times
cover the whole import. Query times cover one local call. Both include
the actual Python API work. No reader or judge ran.

| Operation | Default single-session path | After atomic import |
| --- | ---: | ---: |
| First write | 1.16× | 3.44× |
| Replay | 2.66× | 2.52× |
| Uncached current-state query | 3.65× | 4.21× |
| Other uncached query | 1.08× | 1.10× |
| Cache hit | 1.22× | 1.13× |

### First write and current-state latency

| Backend | Mode | Write parent / single / atomic (ms) | Uncached current parent / single / atomic (ms) |
| --- | --- | ---: | ---: |
| native | adaptive | 307.23 / 268.31 / 80.90 | 32.30 / 7.66 / 7.36 |
| native | session | 535.85 / 321.05 / 80.90 | 37.87 / 8.49 / 7.78 |
| native | turn | 382.66 / 327.17 / 93.03 | 13.03 / 6.04 / 5.91 |
| python | adaptive | 323.10 / 364.51 / 111.27 | 32.53 / 8.66 / 7.70 |
| python | session | 393.64 / 351.97 / 140.20 | 35.44 / 9.98 / 8.45 |
| python | turn | 491.05 / 397.61 / 159.36 | 20.01 / 7.95 / 8.46 |

All three arms matched on canonical digests within each combination.
The check includes receipts, exported sources, chapter IDs and summaries,
page contents and references, complete answers with only top-level latency
removed, primed hits and a post-delete query. Returned excerpts were checked
against original pages under the requested project. These checks cover the
fixture. They do not establish equivalence for every archive.

The Python adaptive single-session write took 364.51 ms versus 323.10 ms
on the parent. Native session-mode hits after atomic import took 0.114 ms
versus 0.088 ms, and other uncached queries took 3.18 ms versus 2.49 ms.
Small timings vary. The [initial three rounds](archive-initial.json) also
showed mixed cache-hit and ordinary query results. That earlier build
materialized up to 257 row IDs in Python before rejecting large scopes.
The final build tests the same overflow boundary inside SQLite. The first
attempt at measuring the earlier build was discarded by the source-change
guard while another module was being edited.

### Why current-state lookup changes

A prose declaration requires a supported predicate and a value. Search for
that necessary ending before attempting the full subject grammar at each
position. Assignments still require an equals sign. Complete-turn
authentication, qualification, conflict handling and the ranking rules
remain in force. Cache hits validate inputs and read payload and revision
together. Semantic hits still verify the index before returning evidence.

## Search snapshots and quality

[Eight paired native rounds](snapshots.json) cover 1,600 documents.
Construction and teardown fell from 95.04 to 70.73 ms. The query batch
fell from 13.83 to 12.55 ms. Snapshot-local token sharing and contentless
FTS5 tables reduced traced retained Python allocations by 74.1% and
SQLite logical pages by 68.4%. These are separate measurements. They
exclude input documents and do not represent process RSS.

With enough space for 64 steps, a one-shot trajectory can bypass ranking
and was 21.35× faster. At 360 steps with a tight budget the same operation
was 1.03× faster. Reusing the index improved bounded search by 1.39× and
focus by 1.80×. The comparison matched 68 document queries and 6,150
trajectory boundary cases, including ordering, omissions and offsets.

[Fact selection and reproduction](FACTS.md) describe an optional profile
for dated single-valued declarations in one project. It scored 26/28 on
authored development probes versus 10/28 for the prior snapshot profile
and 7/28 for ordinary recall. These are the same 28 questions in each
segmentation. Two narrative corrections retained obsolete evidence.
ADEBench public development results tied the earlier snapshot profile
at 50.2/55 and 53.3/55. The public cases informed development. This
profile does extra work and may omit indirect evidence or aliases.

## Reproduce

With Python 3.12, SQLite FTS5, setuptools and GCC, use a full Git checkout
and a fresh parent worktree. Run the Python tests before building an
in-place native extension. Native dispatch tests expect the extension
when one is installed. Source verification requires the package and
tests to be imported from the same checkout.

```sh
git worktree add --detach ../book-parent b40e9eddd0aa26a47f9867ae5b6732e7da734ef9
d=benchmarks/reports/upgrade-quality
PYTHONPATH=src MEMORY_BOOK_TEXT_BACKEND=python python -B -m unittest $(cat "$d/test-modules.txt")
(cd ../book-parent && CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace)
CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace
PYTHONPATH=src MEMORY_BOOK_TEXT_BACKEND=native python -B -m unittest $(cat "$d/test-modules.txt")
python benchmarks/archive_performance.py --baseline ../book-parent --sessions 320 --rounds 6 --backends native python
PYTHONPATH=src PYTHONHASHSEED=0 MEMORY_BOOK_TEXT_BACKEND=native python -m benchmarks.snapshot_performance
```

The [93-module selection](test-modules.txt) ran 946 tests per backend
on Linux x86-64 with CPython 3.12.16 and SQLite 3.55.0. Native passed 910
and skipped 36. The clean Python tree passed 777 and skipped 169. Earlier
mixed-environment trials failed native dispatch assertions with Python
forced and tripped the cross-checkout source guard. Reruns used separate
consistent trees. Both guards remain active. The full hosted matrix and
complete-turn evaluation have their own checks. The [new source manifest](../../memory_fast_freeze_v2_0_0_dev1.json)
retains the previous protocol and pins 128 files for a new run.

## Public comparisons

The [OmniMemEval table](https://github.com/MemTensor/OmniMemEval/blob/db952ef80c1550ea30f368e439bcd140a0460a69/docs/user_memory/results.md#result-summary)
includes the [PersonaMem v2 update](https://github.com/MemTensor/OmniMemEval/pull/43).
There are 22 scored project rows. Counting strictly higher numeric cells
plus one, and excluding dashes, gives LoCoMo 2/21, LongMemEval 1/19,
BEAM 100K 3/18, BEAM 10M 1/15, PersonaMem v2 1/16 and HaluMem 6/17.
These contributor runs used different configurations. No independent
organizer titles follow from those column positions.

The [ContextArena adapter check](../../competitors/contextarena/README.md)
counts measured projects once, groups configurations and excludes controls
and unscored placeholders. The [ColdStack four-system submission](https://github.com/coldstack-dev/coldstack/pull/36)
keeps the same-machine runs separate from the host's other machine and
leaderboard. Neither adapter preparation nor an open PR confers a rank.
