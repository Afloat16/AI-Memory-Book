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
source hashes identify the actual tested files. The hosted gate subsequently
passed all 72 contracts on committed source `3662e8d0f599228cc84806d5a91ad2dd4dcfa5f4`.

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

[Hosted run 49301470784](https://github.com/Afloat16/AI-Memory-Book/actions/runs/49301470784)
passed **72 native contracts, all 1,440 timing calls and all 776 exact source
replays** on source `3662e8d0f599228cc84806d5a91ad2dd4dcfa5f4`. The original
[complete artifact](batched-guard/hosted-artifact/) and its
[download/integrity receipt](batched-guard/hosted-artifact-receipt.json) are
preserved. All 58 manifest entries match their original sizes and hashes.

The independent [raw-data analysis](batched-guard/hosted-analysis.md) rechecked
all 1,440 calls using arithmetic only, without repeating any ranker, scorer or
measurement. All 12 groups improve both p50 and p95; all 144 paired round
medians improve. Cold-normalizer p50 falls **31.16%–73.48%** and warm-normalizer
p50 falls **4.58%–14.84%**. Cold p95 falls **32.04%–73.33%** and warm p95 falls
**9.31%–19.12%**. With 60 samples per arm/group, nearest-rank p95 is the 57th
sorted sample, not the maximum.

All slow observations remain included: **8 of 720 repetition pairs are slower**
for the batched candidate. One group's maximum is **0.7899% higher**; the
slowest paired repetition is **31.1195% higher**, with a similar CPU increase.
No noise-only explanation or universal per-call improvement is claimed.
These timings cover prepared-index allocation plus the complete occurrence
guard on authored workloads. They do not measure ingestion, an end-to-end
application, model inference, or official CLI speedup. The all776 replay
matches every historical full scored row and guard receipt and makes no new
quality/generalization claim.

## Separate full official CLI activation

The reviewed [official plan](official-batched/plan.json) authorizes one later
fresh native-store run of all **714 documents and 776 queries**, using the
unchanged official loader/CLI/scorer and the same frozen candidate. The
[activation](official-batched/execution-freeze.json) binds the passing source,
seven prior evidence records, a single child commit and one workflow attempt.
[Official run 49304640228](https://github.com/Afloat16/AI-Memory-Book/actions/runs/49304640228)
completed successfully on source `945a7163d7584654447f8ca8ada486b2775cda2c`,
attempt 1. It ran **65 native contracts without skips**, ingested all **714**
original documents into a fresh store and retrieved all **776** queries through
the unchanged official CLI. The original response audit and actual SQLite/store
audit both passed. All source/runtime before-after snapshots are identical.

The [complete official artifact](official-batched/hosted-artifact/) and
[integrity receipt](official-batched/hosted-artifact-receipt.json) retain all 48
original files. The 47 payload hashes/sizes match the uploaded inventory; the
original downloaded ZIP digest was also verified. The actual 862,617,600-byte
native SQLite and 109,015,040-byte directory SQLite were audited read-only on
the hosted runner, then represented by file hashes and all714 full-content
receipts. Those databases are not bundled, so subsequent artifact review does
not claim a second native-store read.

The mean marked-character recall@5 remains **86.72520423%**, identical to the
old guarded quality. The original CLI serializes accuracy as
`0.8672520422724045`; the independent mean is `0.8672520422724044`, a one-ULP
floating-point aggregation difference. Original values are preserved.
Current-run cost is **69.0 ms mean retrieval**, **22,907.3 ms ingestion**, and
**3,435.6 mean rendered context tokens**. This official latency is a current-run
observation, not a controlled comparison to the old 90.2 ms result. The maximum
joined original excerpts remain 4,096 tokens; original rendering headers make
the maximum rendered context 4,172 tokens. No answer, judge or embedding model
was called. The old guarded results remain unchanged.

The initial public freeze `110a859eaf1da61b541fc0447a6ce0429bff479a`
exposed a workflow deployment error: GitHub does not allow the `runner`
context in job-level `env`. Both new workflows failed validation before
creating any jobs, so no hosted contracts, timing or replay calls occurred.
The [original failure record](batched-guard/bootstrap-validation-failure/failure.json)
and original activation/plans remain intact. Temporary paths are now derived
in the first step using `RUNNER_TEMP` and exported through `GITHUB_ENV`.
This explicit bootstrap correction activates the first actual experiment on
the same byte-identical algorithm and workload plans; it does not retry scores.

## Published AMB increment

The independently reviewed batched port and actual result are now part of
[existing upstream PR #112](https://github.com/hindsightai/agent-memory-benchmark/pull/112),
head `91eaaeac7491f194ca0288bdae0d327ec28ccd43`. The public tree exactly matches
the reviewed local tree. The increment adds one catalog variant and one result,
preserving all **96 prior manifest rows and 117 prior output blobs**. The final
manifest has 97 rows and the fork has 118 output files. Only 776 present/null
`raw_response` fields are removed for publication; every other actual result
field, all 776 rows and all costs are unchanged.

See [publication receipt](amb-batched-submission.json) and
[root packaging review](amb-publication-review.json). The normal registry import
and one unprepared provider instance also passed in an isolated source copy;
this was not a repeated provider suite or benchmark. Upstream acceptance and
website publication remain pending; the fork result is not an accepted rank.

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
has been made. The ADEBench adapter and complete repeated public baseline were submitted as
[upstream PR #8](https://github.com/adecubed/adebench/pull/8), source
`3007a22471555872ffdbbf8f755466cee3742f15`. Quick is **37.9/55** and public2 is
**38.8/55**, each reproduced in three independent fresh stores. All 198 scored
checks, including 69 failures, are retained; all six runs also
fail both unscored writeback checks (2/2). The interrupted disk-full cohort and complete unchanged-source
recovery remain separate. This covers the public Core 55 points, not a complete
100-point benchmark or private holdout. The upstream workflow awaits maintainer
approval. This community-scale diagnostic has no accepted ranking here; see
[submission receipt](adebench-submission.json).
