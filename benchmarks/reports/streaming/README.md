# AI-Memory-Book 2.0.0.dev2 · 30 December 2026

This preview targets large imports, repeated local searches and export memory.
It follows [dev1](../upgrade-quality/README.md). The stable installer stays on
v1.0.0. Schema 4, the persistent cache format, synchronous mode and the WAL
checkpoint policy are unchanged. No model, network call or paid service
is needed to run the local features.

## Local measurements

The [final run](results.json) compares [3b69b432](https://github.com/Afloat16/AI-Memory-Book/commit/3b69b43206ea5557bad16c7020a2657ce1de84a7)
with this checkout. Each of six combinations of native or Python text processing
and adaptive, session or turn segmentation ran four alternating pairs of fresh
workers. Each worker used file-backed SQLite and 320 synthetic sessions.
The ratio is the median of six ratios of per-configuration medians
(dev1 divided by dev2). Higher than 1 means faster. The two time columns
show one configuration to give a sense of scale.

| Operation | Native adaptive dev1, ms | Native adaptive dev2, ms | Six-configuration ratio |
| --- | ---: | ---: | ---: |
| 12 message queries, separate vs shared index | 100.384 | 14.205 | 7.83× |
| Primed recall hit | 0.0723 | 0.0258 | 2.75× |
| Feed, single commits vs chunks of 32 | 244.557 | 79.486 | 2.63× |
| Atomic import | 67.179 | 67.970 | 1.13× |
| Atomic replay | 10.506 | 10.657 | 1.12× |
| Per-session import | 249.754 | 231.214 | 1.04× |
| Per-session replay | 9.105 | 8.483 | 1.08× |
| Uncached current-state recall | 7.225 | 7.276 | 1.03× |
| Other uncached recall | 2.104 | 2.384 | 0.99× |

Streaming an export into a message counter reduced peak traced Python
allocations from 1,072,576 to 10,216 bytes (99.05%). The measurement covers
only export and consumption. SQLite allocations, process RSS, a caller retaining
every session and prior setup are outside that measurement.

The largest differences require callers to group questions or change commit
boundaries. A shared index sees a single snapshot. Per-session and atomic
imports have separate comparisons above. These timings include neither
CLI startup nor final database close. The harness checks each pair's ordered
outputs, references, project boundaries, receipts, replay and deletion.
All digest comparisons passed. This workload cannot establish production
tail latency or real-world answer accuracy.

**Regressions and variability.** Uncached non-current queries took about
13% longer in native adaptive and turn modes. Native adaptive atomic import
and replay were slightly slower. Python adaptive per-session import took
278.9 → 247.3 ms in the final run. The [first prototype](initial.json)
took 299.9 → 344.0 ms. [After the index marker change](writes.json)
it took 268.4 → 269.0 ms. Both earlier runs are diagnostics from intermediate
source trees, with their source hashes recorded. Small gains in these noisy
disk timings should be treated cautiously.

## Choose a transaction boundary

From the checkout root, use an expendable database for this example.

```sh
export PYTHONPATH=src
cat > sessions.jsonl <<'JSONL'
{"project":"ops","session_id":"s1","messages":[{"role":"user","content":"Falcon deployment checklist"}]}
{"project":"ops","session_id":"s2","messages":[{"role":"user","content":"Review the retry policy"}]}
JSONL
python -m memory_book --db trial.db import-jsonl sessions.jsonl --batch-size 32
python -m memory_book --db trial.db search-messages Falcon --also retry --project ops
```

- `import-jsonl` accepts one canonical UTF-8 session per nonempty line, up to
  64 MiB per line including its terminator. The default transaction ends
  after 64 sessions or 2,000,000 message characters. The latter is a soft
  limit checked after each complete session. It does not cap Python heap use.
- `MemoryBook.ingest_stream` yields ordered receipts after committing a chunk.
  An error leaves earlier chunks committed. Stopping at the first receipt
  leaves the rest of that chunk committed too. For all-or-nothing imports
  use `ingest_many` or `import --atomic` on a supported input file.
- `memory_book.document_index.search_messages_many` returns one independent
  list per query, including duplicates. The temporary index only contains
  user messages from the requested project. Single-query CLI output is unchanged.
- Consume or close `book.iter_sessions(project="ops")` before writing through
  that connection. A slow reader can prolong a SQLite snapshot. Use
  `book.export()` when all rows must be materialized.

Each normal lexical cache hit still requires the exact SQLite payload and
revision. A connection may retain up to 24 small decoded entries, limited
by the configured result cache size. Entries above 16,384 characters or
192 containers use regular decoding. Independent copies prevent callers
from changing future hits. Closing the book releases these entries.
Uncached current-state analysis can reuse per-page authentication within
one read snapshot while removing candidates. It recomputes field matches
and qualifiers on each pass.

## Evidence quality and compatibility

Opt-in `recall --fact-recall` recognizes additional explicit relocations
and withdrawals of a permission for the same actor, action and object.
It passed **28/28** [authored development checks](notes.json) in each mode,
up from 26/28. The two misses guided these changes. These cases are shared
across modes and provide no held-out accuracy estimate.

The [public ADEBench development rerun](public.json) exactly matched the
[prior summaries](../upgrade-quality/public.json). Default recall scored
37.9/55 on quick and 38.8/55 on public2. Current snapshot and fact selection
each scored 50.2/55 and 53.3/55. The earlier submitted adapter in the project
README is a separate run. No hosted ranking follows from these local scores.

The selected regression suite ran 958 tests per environment. Native passed
922 and skipped 36. A clean Python tree passed 789 and skipped 169. Neither
had failures. In both upgrade directions across all three modes, reopening
30-session archives preserved exports, cached answers, fresh evidence and
revision numbers on replay. SQLite integrity and foreign keys checked out.
The [130-file manifest](../../memory_fast_freeze_v2_0_0_dev2.json) pins a new
hosted comparison separately from these local checks.

## Reproduce

Use Python 3.12 with SQLite FTS5, GCC and setuptools. Run the pure Python
checks before compiling extensions. The recorded environment used Python
3.12.16 and SQLite 3.55.0 on Linux x86-64.

```sh
git worktree add --detach ../v2 3b69b43206ea5557bad16c7020a2657ce1de84a7
d=benchmarks/reports/upgrade-quality
PYTHONPATH=src MEMORY_BOOK_TEXT_BACKEND=python python -B -m unittest $(cat "$d/test-modules.txt") tests.test_streaming
(cd ../v2 && CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace)
CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace
PYTHONPATH=src MEMORY_BOOK_TEXT_BACKEND=native python -B -m unittest $(cat "$d/test-modules.txt") tests.test_streaming
PYTHONPATH=src python -B -m benchmarks.stream_performance --parent ../v2 --rounds 4 --backends native python > paired.json
PYTHONPATH=src python -B "$d/notes_check.py" > notes.json
PYTHONPATH=src python -B "$d/public_check.py" ../adebench ../fresh-runs > public.json
```

For the last command use [ADEBench 02784f2b](https://github.com/adecubed/adebench/tree/02784f2b66ee4b1632850fd0142fa6c64c5ccaac)
and a new output directory. The [profile descriptions](../upgrade-quality/FACTS.md)
explain the local adapter and its scoring limits.
