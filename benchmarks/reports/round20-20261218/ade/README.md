# Short source references on ADEBench

Local public data only. No private evaluation or organizer ranking. Both sets
informed development. Public2 does not determine the quick Core ranking.
The public quick phone question remains unresolved. The organizer documents
that the requested number is absent from the input
[here](https://github.com/adecubed/adebench/blob/02784f2b66ee4b1632850fd0142fa6c64c5ccaac/docs/memories.md#L88).

| Set | Local Core / 55 | Best published Core / 55 | Mean context chars, local vs published | Characters before answer, local vs published |
| --- | ---: | ---: | ---: | ---: |
| quick | 51.9 | Dakera 51.9 | 292 vs 304 | 94 vs 162 |
| public2 | 55 | gbrain 43.1 | 405 vs 1,254 | 72 vs 293 |

The published comparisons use the top complete Core row per set. Dakera
has one quick build. gbrain has three public2 builds. We ran three builds
on each public set, plus three separate builds on each set adding file
search, which raised measured coverage to 65/100. The comparison groups
scored entries by upstream repository, including any scored baselines.
Unscored entries are excluded. Context lengths describe the literal
retrieved text only, excluding structured metadata. They do not determine
the ranking. See [reports.json](reports.json) for all measurements.

[compare_refs.py](compare_refs.py) replays both presentation modes on one
fresh book per set. Only the prompt strings are passed to recall. Both
modes use five hits and a 2,400-character budget. All 48 prompts retained
identical retrieval metadata, hit order, dates and excerpt text. All 118
references round-tripped to the original result and exact text span. Across
the 32 questions, delivered text fell from 19,829 to 12,062 characters.
All 16 abstention prompts returned empty text. See [refs.json](refs.json).

## Offline verification

Use an unmodified organizer checkout at
`02784f2b66ee4b1632850fd0142fa6c64c5ccaac` as `UPSTREAM`,
the [provider adapter PR](https://github.com/adecubed/adebench/pull/9)
containing these reports as `ADAPTER`, and a source build with the native
extension at `aeb81a1e6021219d57b400f06710dee8f674cbd5` as `BOOK`.
Use absolute paths and run from this directory in a clean Python environment.

```sh
python -B compare_reports.py "$UPSTREAM" "$ADAPTER" | diff -u reports.json -
PYTHONPATH="$BOOK/src:$ADAPTER" MEMORY_BOOK_TEXT_BACKEND=native \
  python -B compare_refs.py "$ADAPTER" | diff -u refs.json -
```

The first check verifies report hashes, source manifests for the candidate
adapter and public evaluator, input hashes and score denominators. To rerun
the entire evaluation, use the two README files in the adapter's
`examples/ai_memory_book_report` folder. Build timings and raw report
hashes vary across machines.
