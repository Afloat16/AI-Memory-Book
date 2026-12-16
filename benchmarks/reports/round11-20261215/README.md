# Round 11 · Current decisions, file evidence and recall coverage

Development results from 2026-12-15. No reader, model API or paid judge.
[ColdStack Arena](https://www.coldstack.dev/arena/) accepts adapters. Its public
site includes baseline implementations and variants. The pinned repository
snapshot has only three built-in adapters. No external ranking is claimed here.

## Memory Arena v1

The upstream runner, scoring and public inputs are unchanged at
[2af11c73](https://github.com/coldstack-dev/coldstack/tree/2af11c7387043720c4e2264b31e2ef58516195e0/benchmarks/memory-arena).
Only adapter registration and the new adapter change execution. A decision
key or note path is the native session identity. Superseding a key replaces
its derived session and a retraction removes it. This is suitable for current
state only. Rule and note scopes come from the public tool contract. The
adapter receives events and prompts, never expected answers, IDs or score data.

| Local run | Facts | Cross-project distractors avoided | Compaction passes | Deletions | Warm/cold score agreement | Mean estimated tokens |
|---|---:|---:|---:|---:|---:|---:|
| [First open experiment](arena-v1/leaderboard.json), five hits | 30/30 | 10% | 500/500 | 10/10 | 50/50 | 46.2 |
| [Current open](final-open/leaderboard.json), one hit | 30/30 | 100% | 500/500 | 10/10 | 50/50 | 16.6 |
| [Generated development set](final-synthetic/leaderboard.json), one hit | 45/45 | 100% | 750/750 | 15/15 | 76/76 | 17.7 |

The final build also validates indexed text against the file on disk. Stale,
missing or oversized notes are omitted. Short Markdown only (2,400 characters
after trimming). Keep an independent archive when history matters. A single
answer can miss evidence for compound questions. A score of zero fabricated
citations does not establish abstention. The generated split uses our own
published seed, not the organizer's sealed seed. Timing varies by host.
The public source and prompts were visible during development. The default
MemoryBook recall path is unchanged. [Python fallback](pure-open/leaderboard.json)
also completed the open run. The first adapter is preserved in baseline.py.txt.

## Reproduce

Use Python 3.12 and SQLite FTS5. From the AI-Memory-Book checkout run the
following in a fresh directory layout. For native runs first build the
extension with MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace.
To force the reference backend set MEMORY_BOOK_TEXT_BACKEND=python.

```bash
book=$PWD
report=$book/benchmarks/reports/round11-20261215
git clone https://github.com/coldstack-dev/coldstack.git ../arena-checkout
cd ../arena-checkout
git checkout 2af11c7387043720c4e2264b31e2ef58516195e0
git apply --check "$report/coldstack.patch"
git apply "$report/coldstack.patch"
export PYTHONPATH="$book:$book/src"
arena=benchmarks/memory-arena
python "$arena/run_arena.py" --systems ai-memory-book --out ../open-results
python "$arena/scenarios.py" --split holdout --seed 20261215 --out ../generated-development
python "$arena/run_arena.py" --systems ai-memory-book --spec ../generated-development --out ../development-results
```

The [proposed patch](coldstack.patch) carries the adapter, registration and
[upstream-generated table](LEADERBOARD.md). Use a separate, authorized
contributor sign-off for upstream. The generated development corpus is
reproducible from [these checksums](synthetic-hashes.json).

## LongMemEval-S historical replay

The optional fill=True setting appends distinct native results only to unused
slots after fusion. It leaves the complete existing prefix intact. Using the
[same three archives and pinned scorer](../round10-20261215/README.md) as
round 10, 500 unique questions, all-evidence@20 increases from 483 to 484.
Mean recall rises from 98.2667% to 98.3667%. Precision drops from 10.3940%
to 9.9505% as 224 more sessions are returned. MRR@20 stays at 0.933094.
Keep backfill opt-in. The first_hit field in [session-summary.json](session-summary.json)
compares personal to rerank, as in round 10. No new ingestion or QA run.
