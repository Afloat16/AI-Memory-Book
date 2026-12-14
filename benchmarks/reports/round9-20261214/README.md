# Round 9 — batch occurrence normalization and close the current-CI gap

Date: 2026-12-14. The baseline is merged main
`54b9f8b5e46ddbbaf9710fc5673bf009577af4b8`, which incorporated
[PR #12](https://github.com/Afloat16/AI-Memory-Book/pull/12).
The preceding final head `704de2a6c8ac96572c593d1cd25323dfd38291cc`
completed all 13 project/CPU CI checks. No organizer-confirmed first place
has been established.

## What the latest test audit actually found

There was no new red CI result. The new shared-ranking provider's seven
specialized tests were nevertheless skipped in ordinary project CI because
the optional AMB adapters were absent. The CPU workflows correctly reproduced
older frozen retrieval versions; their 48 provider tests did not cover the
new guarded/shared implementations. Those historical checks remain unchanged.
The exact job identities, skip messages and historical version boundaries are
preserved in [latest-ci-audit.json](latest-ci-audit.json).

The new `AMB current native provider contracts` workflow builds this checkout's
native extension and prepares a separate AMB runtime from upstream
`595afd0c78c6721339880a2145b8087db6081310`. It retains the upstream tests and
fixtures unchanged, copies the current canonical adapters, checks loaded
module origins, and requires all three contract groups to run. Empty or
incomplete collections, import errors, duplicate test IDs, skips, expected
failures and non-native fallback all fail the gate.

## New opt-in implementation

`ai-memory-book-sections-batched` keeps the exact shared ranking, both
allocation formulas, source slices, budgets and adoption/fallback rule.
Its occurrence guard collects complete original-source words inside the
baseline spans, deduplicates only the request's normalization work, and calls
the original SQLite Porter normalizer in bounded batches. It then restores
every individual occurrence and its original offsets in the original order.

Unicode casefold expansion, words cut by a span, repeated words/numbers and
normalizer-cache eviction are covered by authored-data differential tests.
There is no answer cache, benchmark-ID branch, gold input or work moved out of
the measured allocation/guard call. The existing frozen implementations and
the project's default core behavior are unchanged.

## Completed local checks

| Check | Observed result |
| --- | --- |
| New batched native suite | 13 passed; zero failures, errors or skips |
| Current complete native contract gate | 72 passed: 52 pinned upstream, 7 shared-ranking and 13 batched |
| Gate negative controls | 12 passed; deliberately skipped, incomplete and failing fixtures are rejected |

The [13-test receipt](batched-unit-attempt1/result.json) and
[72-test result](current-contracts-local-attempt1/summary.json) retain exact
source/runtime identities. Test execution times are not performance evidence.
These local checks occurred before the final publication freeze; the captured
source hashes identify the actual tested files. The hosted gate will require
every source byte to match its committed revision.

## Frozen hosted measurement scope

The reviewed synthetic protocol compares the previous shared-ranking
implementation with the new batched guard on the same three authored sources,
two queries and two normalizer states: 12 groups, 12 balanced AB/BA rounds,
five repetitions per arm per round, **1,440 timed calls**. Each arm has 60
samples in each group. Every complete output/receipt must match the frozen
control; every raw call, including slow calls, is retained. SQLite connection
counts are a separate untimed diagnostic.

The complete 776-query source replay uses the unchanged original loader,
scorer, corpus, question/gold identities and frozen reference rows. It must
reproduce every complete scored row and guard receipt. This replay is not a
new official CLI or native-store ingestion run and cannot establish a new
quality score or hidden-set improvement.

At this publication checkpoint, **the 1,440-call measurement and the new
776-query replay have not executed**. There is no new latency claim yet.
The single bounded hosted execution will run the current native contracts,
synthetic timings and full replay serially, and preserve partial evidence on
failure.

The initial public freeze `110a859eaf1da61b541fc0447a6ce0429bff479a`
exposed a workflow deployment error: GitHub does not allow the `runner`
context in job-level `env`. Both new workflows failed validation before
creating any jobs, so no hosted contracts, timing or replay calls occurred.
The [original failure record](batched-guard/bootstrap-validation-failure/failure.json)
and original activation/plans remain intact. Temporary paths are now derived
in the first step using `RUNNER_TEMP` and exported through `GITHUB_ENV`.
This explicit bootstrap correction activates the first actual experiment on
the same byte-identical algorithm and workload plans; it does not retry scores.

## Local infrastructure incident

The shared execution volume temporarily reported ENOSPC before any new timing
or full replay began. The independent ADEBench baseline was interrupted while
writing an output report. Space returned without any deletion by this work;
the [incident record](environment/storage-incident.json) preserves the scope
and subsequent disk observation. No files outside the authorized workspace
were inspected or removed. The incomplete ADEBench cohort is preserved
separately from its explicit unchanged-source recovery.

## Ranking boundary

The already submitted guarded LegalBench result remains **86.72520423%** mean
marked-character recall@5. The comparable reference is **87.22407029%**,
leaving **0.49886606 percentage points**. An exact-output performance change
does not close that quality gap by itself.

Existing AMB, MemOS and PrecisionMemBench submissions are still awaiting
upstream acceptance. Formal LongMemEval-V2 requires its prescribed reader,
judge and both complete domains; neither `READER_BASE_URL` nor `OPENAI_API_KEY`
is configured in the current evaluation environment. No paid model request
has been made. A newly prepared ADEBench adapter is a community-scale public
memory diagnostic and must not be represented as an authoritative academic
first-place result.
