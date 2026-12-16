# PrecisionMemBench topic recall

Local, exposed development data only. The official [submission contract](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/SUBMITTING.md)
calls for a pinned source wrapper. The organizers run and publish their own
results. [Existing PR #22](https://github.com/tenurehq/precisionMemBench/pull/22)
is the only submission. No rank or official pass rate is inferred here.

| Public stock suite | Submitted control | Main control | Topic view |
| --- | ---: | ---: | ---: |
| Strict single-turn | 23/77 | 23/77 | 52/77 |
| Strict active single-turn | 6/43 | 6/43 | 30/43 |
| Official runner mean precision | 0.3195 | 0.3195 | 0.6600 |
| Fixed 43-case precision, local diagnostic | 0.4533 | 0.4533 | 0.8595 |
| Official runner mean recall | 0.9468 | 0.9468 | 0.8671 |
| Session assertions | 0/12 | 0/12 | 2–3/12 |
| Session mean precision | 0.1968 | 0.1968 | 0.4847–0.5756 |
| Session mean recall | 1.0000 | 1.0000 | 0.8333–0.9242 |
| Mean drift, lower is better | 0.8032 | 0.8032 | 0.3891–0.4724 |

The [actual aggregator](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/src/utils/buildRetrievalReport.ts#L104-L128)
omits nulls independently. Single-turn precision uses 61 values in both
controls and 56 in the topic view, while recall uses the same 43 rows.
Filtering both precision series to those 43 rows gives the extra fixed-set
comparison. Session precision uses 12 and 11 values respectively, with 11
recall values throughout. Strict checks always include all 77 and 12 rows.

All 23 previously passing cases still passed. The new view gained 29
single-turn cases, including 24 active ones. This is a precision/recall
trade-off. It missed more relevant items. Use ordinary recall for broad
search or a history review. More strict passes alone do not establish better
answers on unseen data.

One session assertion changed between replays. The [upstream loop](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/src/session-retrieval.external.eval.test.ts#L378-L383)
starts an asynchronous alias update without waiting. In the service logs the
last added document completed either before or after the penultimate search.
These request orders coincided with the two observed outcomes. The wrapper
serializes requests in lock acquisition order. We kept both outcomes and
made no scheduling or evaluation changes. There was no single-turn variance.
All reported candidate counts are from separate service processes with fresh
ingestion for each suite. Each full run contained 72 successful additions, 88
searches and two resets.

## Boundary

The [topic lookup](../../../../docs/topic-recall.md) is an explicit product
option. It calls native recall once. For each named subject and project it
keeps the best supported literal terms, with priority for corroborated labels.
It preserves all positive ties, native order, citations, score and source text.
Temporal and exact-budget queries bypass selection. The new wrapper passes
the caller's supplied aliases as hints. These are part of the upstream
[seed request](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/src/adapters/baseAdapter.ts#L141-L156).
If aliases are absent on replacement, hints are cleared. The original text
is ingested as supplied. No identifiers influence ranking. The service never
reads the fixtures. No model, inference endpoint or credentials are required.

The control used [the original wrapper revision](https://github.com/Afloat16/precisionMemBench/tree/58c306f402adc949800de6930afb50c056df6a1a/wrappers/ai-memory-book)
and provider `38c4b88d9efb908f879e18f7a097aa8bbe15e8a9`. The main control
used `696fb46c4193fa3cb7ff124e29385f93a4393588` and the identical service
bytes. The first two Python topic runs and the native extension cross-check
used the same main source plus the optional module. The `advance` data
were collected on the 0.14.0.dev1 work in progress. No per-case exceptions,
fitted score thresholds, gold lookups or changes to the upstream runner,
seeds or scorer. The adapter supplied the normal provider registration only.
The submitted backend is Python. Docker was unavailable, so these are local
HTTP measurements on CPython 3.12, Node 24.24.0, the exact upstream npm lock
and FastAPI 0.141.1 with Uvicorn 0.52.1. Latencies on the shared machine
should not be compared to published values.

[results.json](results.json) contains summary fields, a strict pass mask in
official order, UTC-independent SHA-256 digests of the ordered result rows
without timings, hashes of the raw JSON files and the logged session request
order. A means add and S means search. The service logs reflect completion order. Raw hashes will differ on fresh runs.
The reported means come from the original suite. Drift is the arithmetic
mean of the twelve reported drift scores.

## Reproduce

Use disposable clean checkouts and absolute paths. Set UPSTREAM to
`tenurehq/precisionMemBench` at `61a712a1754e7d27b6dee42da32a2c214b003ece`.
Set OLD and NEW to checkouts of the wrapper repository at the two revisions,
and OLD_BOOK, MAIN_BOOK and NEW_BOOK to the corresponding source repositories.
The updated wrapper records the exact provider commit in `source-manifest.json`.
OLD_BOOK and NEW_BOOK can also be exact source bundles produced by their
respective `fetch_source.py`. Keep those directories free of extra files.
Run from this directory in a fresh Python 3.12 environment with SQLite FTS5.
Use a new output root. Setup requires public package registries. Runs are local.

```bash
set -eu
out=$(mktemp -d)
old="$OLD/wrappers/ai-memory-book"
new="$NEW/wrappers/ai-memory-book"
python -m pip install --only-binary=:all: --no-deps --require-hashes -r "$new/requirements.lock"
(cd "$UPSTREAM" && npm ci --ignore-scripts --no-audit --no-fund)
python -B replay.py "$UPSTREAM" "$old" "$OLD_BOOK" "$out/original"
python -B replay.py --main-control "$UPSTREAM" "$old" "$MAIN_BOOK" "$out/main"
python -B replay.py "$UPSTREAM" "$new" "$NEW_BOOK" "$out/topic-1"
python -B replay.py "$UPSTREAM" "$new" "$NEW_BOOK" "$out/topic-2"
```

[replay.py](replay.py) checks protocol hashes, source pins, the registered
provider, ordered fixture coverage, HTTP success, assertion counts, and TAP
completion through the existing bundle's verifier. It writes the provider
registration and generated reports only in the disposable upstream tree.
Each output directory retains fresh reports, source hashes and service logs.
The controller continues to the session suite after ordinary score failures.

The updated Python service was also replayed against the final pinned source at
`23cc46f55faa228ea8d5fca94ec7df01918e599e` (the `release` entry).

The pinned NEW checkout is [79788226](https://github.com/Afloat16/precisionMemBench/commit/7978822648a3074883db9d306a36d086603acbe0).
