# ADEBench source-date experiment

**Rejected development experiment.** Do not ship or submit either experimental
door. No organizer ranking, leaderboard entry or candidate update resulted.

| Public set | Local door | Core /55 | Door questions passed | Dated semantic hits / returned hits |
| --- | --- | ---: | ---: | ---: |
| quick | dates | 50.2 | 7/8 | 16/27 |
| quick | dates-prune | 51.9 | 7/8 | 16/16 |
| public2 | dates | 53.3 | 24/24 | 70/89 |
| public2 | dates-prune | 53.3 | 24/24 | 70/82 |

The **only** changed check was quick's 95% age-coverage test. It passed because
11 undated semantic hits disappeared. Neither set gained a single dated hit.
Counts include repeated occurrences. The quick door miss stayed unresolved.

[Seven invented histories](controls.py) test the cost of filtering. Both notes
remain stored in each history. The second, undated note appears in all seven
control responses and only two filtered responses. Filtering hides conflicting
employer, organization and location values, a seasonal commute exception and
another volunteering option. A changed port and the only documentation source
survive. See [controls.json](controls.json). These targeted examples demonstrate
failure modes and cannot estimate prevalence in real data.

## Scope

[SourceNotes](source_notes.py) wraps the current-snapshot retriever with
single-writer, in-memory source date tracking. It labels excerpts with dates
explicitly provided at ingest or marks them undated. A source date may differ
from the event date. The control retains the returned excerpts. The second
door tries to suppress redundant undated notes using query overlap, numeric
values and lexical safeguards. Shared words cannot establish redundancy.
Neither policy reads scoring cases, expected answers or source-specific keys.
This prototype was developed after inspecting the public data.

The [experimental adapter](experiment.py) passes the provider's displayed
context through unchanged. It uses the candidate's original world importer
and the standard CLI adapter interface. No changes to the scorer, public data,
candidate checkout or production provider are needed. The temporary store
disables the separate sandbox test and the runner verifies cleanup after
write-back. These local runs cover Core only. Do not combine them with the
candidate's submission reports.

## Reproduce offline

Prepare clean checkouts of [Afloat16/adebench](https://github.com/Afloat16/adebench/tree/72e184f0a5dade4549d17254aac91077b2784212)
at `72e184f0a5dade4549d17254aac91077b2784212` in `candidate/` and
[Afloat16/AI-Memory-Book](https://github.com/Afloat16/AI-Memory-Book/tree/49d37db58b62ff2ef0e165b1b4e89fa4419a7ddb)
at `49d37db58b62ff2ef0e165b1b4e89fa4419a7ddb` in `provider/`.
The saved runs used `8c3d4ea624ae8f1200cdfcda9416713450d9bbbd` with the same
`src/memory_book` Git tree `b6f46d12c444eb1fe8fa1cc39e2b51f147008dad`.
Use a clean Python 3.12 environment with setuptools, GCC and SQLite FTS5.
From this report directory, set `work` to the parent of the two checkouts.

```sh
report="$PWD"
cd "$work"
(cd provider && CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace)
python -IB "$report/run.py" candidate provider raw-replay > actual.json
cmp "$report/results.json" actual.json
PYTHONPATH="$PWD/provider/src" MEMORY_BOOK_TEXT_BACKEND=native python -B "$report/controls.py" > checks.json
cmp "$report/controls.json" checks.json
```

[run.py](run.py) verifies the candidate revision, provider tree and manifest
hashes, then starts one fresh CLI process per public set and door. Provide a
new output directory name each time. The raw logs and reports stay there.
[results.json](results.json) retains deterministic case statuses, age counts
and Core scores. Two independent runs matched byte for byte on this summary.
