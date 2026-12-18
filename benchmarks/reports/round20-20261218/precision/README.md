# PrecisionMemBench · Local replay of the two public suites

Both builds reached the published accuracy ceiling on ten fresh runs
each, including the follow-up replay. Tenure also reaches this ceiling. The latency values below
are developer measurements on a different host. They cannot establish an
official place or a controlled speed advantage over another system.

## Which result is first?

The [Space](https://huggingface.co/spaces/tenurehq/precisionmembench)
[defaults to mean precision](https://huggingface.co/spaces/tenurehq/precisionmembench/blob/8e4deeceb828c16fca6bca784c945c5bf07c1bfa/app.py).
Its [data](https://huggingface.co/datasets/tenurehq/precisionmembench/blob/bf1a508a14fd38e4d316ff8932e8b9c4dea2a394/leaderboard.csv)
contains 13 scored rows. Removing the vector baseline and Open Knowledge
Format reference leaves 11 systems including Tenure, 10 from other
projects. No placeholders were counted. The additional vector embedding
variants in the repository are configurations of one baseline.

Tenure alone has 1.0000 mean precision, 43/43 active passes, 77/77 total
single-turn passes and 12/12 session turns. The UI provides a separate
single-turn p50 sort. Its sorting code specifies no latency tie-break for
accuracy. The Space snapshot and later [GitHub results](https://github.com/tenurehq/precisionMemBench/tree/61a712a1754e7d27b6dee42da32a2c214b003ece/test-results/baseline)
have different dates and timing values.

| Source | Lowest single-turn p50 | Lowest session p50 | Tenure session p50 |
| --- | ---: | ---: | ---: |
| Space CSV, July 2026 | Tenure 9.77 ms | A-Mem 25.66 ms | 47.79 ms |
| Repository baseline, September 2026 | Tenure 9.25 ms | A-Mem 22.36 ms | 49.74 ms |

## Primary local experiments

| Build | Single-turn passes | Session turns | Single-turn p50, all five (ms) | Session p50, all five (ms) |
| --- | ---: | ---: | --- | --- |
| Baseline | 77/77 | 12/12 | 3.12, 2.67, 2.90, 3.38, 3.78 | 7.73, 5.96, 5.65, 19.25, 6.60 |
| Candidate | 77/77 | 12/12 | 2.98, 2.90, 2.83, 2.79, 4.50 | 5.17, 3.61, 3.59, 7.31, 5.87 |

The median of five run-level p50 values changed from 3.12 to 2.90 ms
for single turns and from 6.60 to 5.17 ms for sessions. The fifth candidate
session p95 reached **271.51 ms**, higher than every baseline run. Only
12 turns contribute to each session result. Runs were sequential by build,
on a shared host. Timing includes HTTP in the external adapter. The organizer
[uses a separate native integration](https://github.com/tenurehq/precisionMemBench/tree/61a712a1754e7d27b6dee42da32a2c214b003ece#tenure)
for Tenure. Do not interpret cross-host ratios as a speedup.

All ten runs have the same per-case evidence after removing retrieval
time, including the returned IDs and their order. Each run had mean
precision and recall 1, zero mean drift, 43 active, 25 structural and
9 empty single-turn passes, plus 11 active and 1 empty session passes.
The public suites previously informed development. Client-side concurrent
alias writes can still arrive out of order. See [all primary timings,
hashes and coverage](results.json). The scorer's latency uses the
nearest-rank convention.

## Replay check

We ran [replay.sh](replay.sh) from another clean checkout to validate the
instructions. It completed five further runs per build using the same
locked dependencies. The candidate and baseline passed every assertion,
again with identical scoring rows. The [full replay report](replay-results.json)
retains all measurements. Its five-run medians were 2.89 and 2.66 ms
for single turns, and 5.91 and 3.59 ms for sessions, in baseline and
candidate order. Including both batches yields the following medians of
all ten trial p50 values per build.

| Build | Single-turn p50 (ms) | Session p50 (ms) |
| --- | ---: | ---: |
| Baseline | 2.920 | 6.135 |
| Candidate | 2.745 | 3.610 |

Across all trials the largest single-turn and session p95 values were
8.15 and 42.76 ms for the baseline and 9.46 and 271.51 ms for the
candidate. Faster median measurements do not guarantee lower tail latency.

## Changes and independent check

The candidate handles single-word matches without building a slice and
a list of differences for each possible position. For longer phrases,
it stops at the second distinct mismatch. No answers, user notes or
previous query outputs are cached. Matching still resolves overlaps
by exactness, phrase length and source-backed labels.

The [synthetic check](matcher.json) uses a single in-memory database,
240 generated notes, 20 queries, one warmup and eight alternating rounds.
Complete query results were equal. Median time per query across rounds
fell from 7.99 to 5.95 ms. The [script](matcher.py) times named lookup,
including export, without transport or ingestion. A [second synthetic
check](replay-matcher.json) again had identical outputs and medians of
8.23 and 5.60 ms per query.

## Provenance

The baseline uses [13526a61](https://github.com/Afloat16/AI-Memory-Book/commit/13526a6133e46925b5d4dc304d21f1da533916de),
identical in Git tree to [a275275e](https://github.com/Afloat16/AI-Memory-Book/commit/a275275eb38183df564e374331cfa3e9ee33a326).
For the candidate only named_recall.py changed in the runtime source.
The script checks both files by SHA-256. We used the unmodified HTTP
[service from PR 22](https://github.com/Afloat16/precisionMemBench/tree/02b2716b3d3c95275d293bce63e6e8e76906dcdb/wrappers/ai-memory-book)
and the original upstream AVA suites with reseeding. Only the registration
and wrapper were added to the benchmark checkout.

This local experiment loads the two source trees via PYTHONPATH with the
Python text backend. The historical wrapper snapshot 02b2716b used here retains its own
ec51cade provider pin. The controller's provider_commit records that
bundle pin, distinct from the runtime sources here. No Docker build
or official run is claimed. The [submission rules](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/SUBMITTING.md)
reserve evaluation and publication for the maintainers.

## Reproduction

Use Linux x86-64, CPython 3.12 and npm. Start in an empty directory.
Set REPORT to the absolute path of this report directory and PROJECT
to an AI-Memory-Book checkout containing both commits. Set CANDIDATE
to the revision containing the candidate named_recall.py. The script
checks the exact source digests before evaluation. Port 8080 on loopback
must be free. No model, secret or inference service is needed.

```bash
set -eu
git clone https://github.com/tenurehq/precisionMemBench.git upstream
git -C upstream checkout 61a712a1754e7d27b6dee42da32a2c214b003ece
git clone https://github.com/Afloat16/precisionMemBench.git entrant
git -C entrant checkout 02b2716b3d3c95275d293bce63e6e8e76906dcdb
mkdir book fast node24
git -C "$PROJECT" archive 13526a6133e46925b5d4dc304d21f1da533916de src tests/test_named_recall.py | tar -xf - -C book
cp -r book/. fast/
git -C "$PROJECT" archive "$CANDIDATE" src/memory_book/named_recall.py tests/test_named_recall_equivalence.py | tar -xf - -C fast
(cd upstream && npm ci --ignore-scripts --no-audit --no-fund)
(cd node24 && npm install --ignore-scripts --no-audit --no-fund node-linux-x64@24.22.3)
python -m pip install --target deps --no-deps --only-binary=:all: --require-hashes -r entrant/wrappers/ai-memory-book/requirements.lock
curl -fsSL https://huggingface.co/datasets/tenurehq/precisionmembench/resolve/bf1a508a14fd38e4d316ff8932e8b9c4dea2a394/leaderboard.csv -o leaderboard.csv
bash "$REPORT/replay.sh"
```

Compare local-results.json and local-matcher.json with the included files.
Timing and time-dependent hashes will vary. Keep all cases, TAP files and
service logs local. The audit checks score row equality and each report's
p50, p95, passes and precision/recall against the case data.

## Final version

[PIN.md](PIN.md) tests the updated wrapper with the entire candidate source.
The [new installation](https://github.com/Afloat16/precisionMemBench/commit/ab545f3f53ddf6a7c3a0da6f078f6c0be0c813e4)
also passed both unmodified suites under [Docker Compose](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50215993942/job/154871731578).
These checks run in our own CI. Publication remains up to the maintainers.
