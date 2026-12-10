# LegalBench-RAG: frozen section ranker evaluation

The fresh official AMB run completed all 776 questions against all 714 ingested documents. Mean character recall@5 increased from **78.4196% to 85.8009%**, an improvement of **7.3813 percentage points**. The independent source replay and complete native-store content audit passed.

The selected code was frozen before this run. The 267-question development score was 87.1043%; the subsequent 509-question check score was 85.1171%. No ranking parameters changed after the check was opened.

## Development and check separation

| Partition | Questions | Prior passage provider | Selected section provider | Change, percentage points |
|---|---:|---:|---:|---:|
| Development | 267 | 76.0476% | 87.1043% | +11.0567 |
| Check | 509 | 79.6638% | 85.1171% | +5.4533 |
| Full official set | 776 | 78.4196% | 85.8009% | +7.3813 |

Documents were partitioned by a fixed SHA256 order within each of the four groups. The development questions cover 23 source documents. All 714 corpus documents remained searchable in both partitions. The repeated development output was identical to the frozen local result, query by query.

Earlier complete public benchmark evidence was already available before this round. The current check was first scored after selection, but it is a check on public documents rather than a private unseen test. This limitation applies to any generalization claim.

## Group results

Each official group has 194 questions and therefore contributes equal weight to the full score.

| Group | Prior full recall | Selected full recall | Change, percentage points | Check improvement, percentage points |
|---|---:|---:|---:|---:|
| ContractNLI | 81.9588% | 89.1753% | +7.2165 | +0.0000 |
| CUAD | 84.4345% | 85.3409% | +0.9064 | +0.2360 |
| MAUD | 60.2360% | 79.8221% | +19.5861 | +18.4902 |
| PrivacyQA | 87.0490% | 88.8652% | +1.8162 | +1.7485 |

MAUD supplies most of the transferable improvement, consistent with the intended behavior of preserving section openings and nearby relevant blocks in long documents. ContractNLI's gain occurred entirely in development, where generic multi-initialism routing recovered a source previously missed by the baseline. The check set receives no ContractNLI gain. CUAD improves only slightly overall and retains meaningful regressions.

Across the complete set, 115 questions improved, 35 regressed and 626 were unchanged. Within the check, these counts are 65, 22 and 422. All 35 regressions remain in `full-comparison.json`; all 248 questions with less than full marked-character coverage remain in `full-incomplete-coverage.jsonl.gz`. The official result retains every query, context and score.

The official `correct` count is 698/776 and means any marked-character overlap. It must not be interpreted as 698 fully correct answers: 528 questions attained complete marked-character coverage. The task uses retrieval only, without an answer model or judge model.

## Provenance and verification

The registered provider is `ai-memory-book-sections`, with frozen source SHA256 `035bf2b0184c9ecc9d599a85ddda7e2c709264cd58add1650911a3cfb06ac4e4`. The pinned MemoryBook core remains `856775d4e0d7fde81fb7ccc922b9922dff2cdd7f`. The official scorer and dataset loader were unchanged.

The official command ran against a previously absent output directory and performed full native ingestion. It took 32.458 seconds to ingest 714 documents. The full subprocess finished in 95.027 seconds. Mean retrieval time was 71.0 ms, compared with 29.6 ms for the earlier passage provider; these timings were measured in separate local runs and are not a controlled latency comparison.

The independent audit replayed all 776 routes and selections and checked the following:

- Original query order, caller scope, result count and budget filters.
- Actual contiguous source coordinates, exact text equality and disjointness.
- At most five returned spans and at most 4,096 cl100k tokens in their joined text.
- Exact response context rendering and token accounting.
- The unchanged official score, reason, metadata and aggregate for every query.

The maximum joined source budget was exactly 4,096 tokens. A separate store audit read all 714 native MemoryBook sessions and every directory entry and verified equality with the original corpus. Its content receipt SHA256 is `4114dad7fdedff203766fa28427d29a618afb25ead9082a9895aa3480f650732`.

The six synthetic contracts also passed, including scope isolation, opaque IDs, section context, Unicode and small budgets, and mixed cached/new tokens after 65,536 Porter-cache entries. The cache eviction fix preserved all development outputs exactly.

## Artifacts

The official result is `agent-memory-benchmark/outputs/legalbench-rag/ai-memory-book-sections/retrieval/mini.json`. The new store's `ai-memory-book-retrieval.jsonl` contains actual retrieval receipts. `full-source-audit.json` and `full-store-audit.json` record the two successful audits. `full-run-provenance.json` records the exact command, environment paths and source hashes; `disk-watch.jsonl` records storage monitoring. No disk guard interruption occurred.

This is a verified local benchmark improvement. It does not establish a published leaderboard placement. The earlier neutral-name Hindsight reference supplied to this task was 87.2241%, so the selected provider remains approximately 1.4232 percentage points below that reference. No first-place claim is supported by this run.
