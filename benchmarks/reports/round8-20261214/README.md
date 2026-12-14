# Round 8 — complete the official submission and share repeated ranking work

Date: 2026-12-14. This continues project PR #12 from source
`fee80a8d0cc390a18d81fb9b25e6bb345bb0da32` rather than repeating the older
Round 5 state on `main`. Existing external submissions remain the submission
routes. No organizer-confirmed first place has been established.

## Completed Round 7 result recovered

The previously pending official job
[49075657672](https://github.com/Afloat16/AI-Memory-Book/actions/runs/49075657672)
actually completed successfully on 13 December. Its original ZIP and all
necessary frozen references are now preserved in
[official-recovery](official-recovery/README.md). The independent receipt
verifier checks its original bytes, all 776 scored records and complete guard
receipts, the complete loss inventory, and all 714 source-content receipts.

| LegalBench-RAG mini, neutral filenames | Sections v2 | Guarded frontload |
|---|---:|---:|
| Mean marked-character recall at five | 86.40706448% | 86.72520423% |
| Complete marked-character coverage | 534 / 776 | 538 / 776 |
| Positive marked-character overlap | 703 / 776 | 703 / 776 |
| Original documents | 714 | 714 |

The mean increases by **0.31813975 percentage points**, with **17 wins,
15 losses and 744 ties**. The complete four group means are nondecreasing;
the historical509 PrivacyQA subgroup still decreases by 0.06900650 points.
The complete data are already exposed historical regression material.

The original actual-provider/native-store audit passed in the hosted job.
Local recovery independently checks archived receipts; it does not claim a
second read of the unarchived original SQLite files. The archived official
mean retrieval time is **90.2 ms**, including provider receipt logging. This
is not a controlled comparison to the earlier v2 timing.

## New optimization and execution boundary

The frozen guarded allocator evaluates the same source/query ranking once
for v2 packing and again for frontloaded packing. The new opt-in
`amb_sections_optimized_core.py` shares that ranking while retaining the
original floating-point accumulation order, tie ordering, allocation
formulas and complete occurrence guard. It adds no answer cache, benchmark
ID branch or access to gold evidence. The frozen guarded implementation and
the project's default retrieval policy remain available unchanged.

Validation is separated into real persisted-provider contracts, authored
synthetic paired timings, and a complete original-source historical replay.
The synthetic timing boundary starts after source-index construction; it
does not measure ingestion, routing, source reads, official CLI overhead or
answer generation. A complete replay must match every frozen source span,
guard receipt, score and token count before this optimization is considered
equivalent on the existing benchmark.

The dedicated optimized-provider native suite passed **7 tests with zero
failures or skips**. The published frozen tree passed all **11 project CI
jobs and both CPU retrieval/audit jobs**; their exact source and job identities
are in [publication-and-ci.json](publication-and-ci.json).

The first local synthetic execution ended with **exit 120 after 833.869
seconds** and empty result/log files. The immediate filesystem observation
was 100% usage with 80 KiB available. No raw timing result survived, so this
attempt proves neither a speed gain nor a completed 432-call parity gate.
Its receipt, empty files, storage diagnosis and recovery policy are preserved
under [shared-ranking](shared-ranking/RECOVERY-POLICY.md). The whole authorized
workspace occupied only about 537 MiB; free space later returned without any
deletion. No out-of-workspace files were inspected or removed.

Recovery completed on a clean standard hosted runner using the unchanged
implementation and plans. [Run 49200232525](https://github.com/Afloat16/AI-Memory-Book/actions/runs/49200232525)
completed both serial stages and uploaded the complete artifact from source
`0291ddbd022fb0b4819f845d4f27449b11a1db28`. The exact 386,633-byte ZIP is
preserved with SHA256
`66f7d42607efd1d4528b7fa61285023c876b8a3b94a8d595060424a78faa6d72`.

## Completed hosted verification

| Verification | Observed result |
|---|---|
| Complete original-source replay | **776/776 scored query objects and complete guard objects exactly match frozen history** |
| Original inputs and budgets | 714 document identities, 776 question/gold identities, all 36,616 protected occurrences and maximum 4,096 joined tokens verified |
| Dedicated optimized-provider unit tests | **7 passed, zero skips** |
| Submitted guarded-provider unit tests | **52 passed, zero failures/errors/skips** |
| Hosted source CI | **All 11 project jobs and both CPU retrieval/audit jobs passed** |
| Independent complete artifact audit | **7,092 data assertions passed**; no unit tests, retriever, scorer or benchmark rerun by the auditor |
| Complete synthetic timings | **12 groups, 432 calls, 216 repetition pairs and 72 group-round pairs** |

The complete source replay retains **86.7252%** mean marked-character recall.
Every per-question score is identical. `statistics.mean` and the original
`sum(scores)/776` aggregate differ by one floating-point ULP
(`0.8672520422724044` versus `0.8672520422724045`); this is rounding of the same
scores, not a quality change. No new native ingestion or official CLI run is
part of this source replay. The [independent audit](shared-ranking/hosted-run-49200232525/audit/audit.json)
states its exact evidence scope and limits.

All 12 synthetic groups have lower median (p50) allocation/guard time, with
reductions of **1.2356%–13.1206%**. Across the six paired rounds per group,
70 round medians are lower and two are higher. For the largest authored
source with the warm normalization dictionary and auditor query, p50 changes
from **63.9525 ms to 55.5616 ms**. The full
[timing report](shared-ranking/hosted-run-49200232525/timing-analysis/RESULTS.md)
retains every group, call, min/max and paired ratio.

Tail observations are mixed: p95 is lower in nine groups and higher in three
small-source groups. The worst is the 16-section auditor query with a cold
normalization dictionary: **16.5086 ms to 61.1895 ms**, a **3.7065x** ratio.
Each arm has only 18 samples, so this nearest-rank p95 is the observed maximum.
The cause of that slow call was not measured and it was not removed. These
single-host, prepared-index synthetic results do not establish an end-to-end
or production tail improvement. The optimized provider remains **opt-in**;
the core default and submitted guarded implementation are unchanged.

The [complete hosted evidence](shared-ranking/hosted-run-49200232525/), its
[CI checkpoint](shared-ranking/hosted-run-49200232525/ci-checkpoint.json),
the artifact auditor and timing analyzer are preserved for reproduction.

## Submission and ranking boundary

The completed official guarded result was published to the existing
[AMB PR #112](https://github.com/hindsightai/agent-memory-benchmark/pull/112),
at submission commit `595afd0c78c6721339880a2145b8087db6081310`. The title and
description were updated and verified in the signed-in GitHub page after the
connector denied that upstream metadata operation. The code/result branch
update itself succeeded through the authenticated GitHub connector.

The full submitted provider suite passed **52 native tests, zero failures,
errors or skips**. All previous 95 result-manifest rows and 116 output Git
blobs/modes are preserved; the manifest now has 96 rows. Publication removes
only 776 null `raw_response` fields, preserving every other official result
field. Only the already officially executed guarded provider is included;
the shared-ranking implementation is not substituted into the submitted score.

PR #112 remains open and unmerged. Its two optional Vercel preview checks
state **Authorization required to deploy**; deployment requires the upstream
team. This is separate from the passed provider contracts and source audits.

The official neutral-filename Hindsight reference was rechecked on
14 December: **87.22407029%**, still **0.49886606 points above** the guarded
result. The separate original-filenames profile is 94.96615423% and provides
different information. The current official manifest has no accepted
AI-Memory-Book row. Three existing external PRs were open and unmerged at
the start of this round; their exact heads are retained in the recovery
checkpoint.

LongMemEval-V2 is an author-maintained formal submission target. It requires
the prescribed Qwen3.5-9B reader and GPT-5.2 judge, both complete domains and
an official validated package; the existing retrieval scores cannot replace
those runs. No such model service credentials are configured in this
environment. AML's current published Cycle 2 has closed; a new admission
window was not established. This round used local retrieval work and a
standard public-repository hosted runner, with no paid model requests. The
latest source requirements and external PR states are in the
[entry checkpoint](entry-checkpoint.json).
