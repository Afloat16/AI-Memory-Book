# Equivalent complete-turn packer: observed performance

The frozen `complete-turn-v2-equivalent-v3` implementation passed all six cells of [GitHub Actions run 48225024047](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48225024047). Across 7,458 question/segmentation pairs, the complete returned payload matched the frozen v2 implementation after removing only the top-level `latency_ms` field. This is an implementation regression and warmed retrieval timing check on already-observed public questions. It does not establish a new quality result or leaderboard rank.

## Method and provenance

- Published source: [`f9e8b8a42954637b1273bc038c9d82ab9a1da2b5`](https://github.com/Afloat16/AI-Memory-Book/commit/f9e8b8a42954637b1273bc038c9d82ab9a1da2b5).
- Actual pull-request merge checkout: `55e5d7ae52829ab0249ca648758cc5bd3d2818fd`; its verified parents include the published source commit.
- Freeze: [`memory_fast_freeze_20261209.json`](../../memory_fast_freeze_20261209.json), SHA-256 `a33472194164d7401f571facf69d7b0da647aae6192e9a01fbe51e7189f3cba5`. All 55 frozen sources matched before and after execution and in each downloaded source snapshot.
- Reference: `memory_book.evidence_pack:recall` (`complete-turn-v2`). Candidate: `memory_book.evidence_pack_fast:recall` (`complete-turn-v2-equivalent-v3`). The candidate retains the returned v2 policy/version and is opt-in; this report does not change the default.
- Every mode uses all 1,986 LoCoMo questions and all 500 cleaned LongMemEval-S questions. Modes are `adaptive`, `turn`, and `session`; the original 304/1,682 and 100/400 development/test memberships are retained.
- Retrieval budget: 2,400 Python characters and at most 5 returned pages; candidate pool 20, page prior 0.25, relevance ordering, coverage off. Ingestion uses max/min page characters 900/400 and cache size 0.
- Timing: Python backend, Python 3.12, file-backed SQLite, warmed connection, result cache disabled. Each question has one seeded randomized warmup pair and four timed pairs, with exactly two reference-first and two candidate-first rounds. Seed and `PYTHONHASHSEED` are `20261209`. Questions are sequential within each runner; matrix cells may run on separate concurrent hosted runners.
- All 74,580 recall responses were subject to the driver's strict comparison: 14,916 warmup calls plus 59,664 timed calls. The contract gate passed 43 packing/harness tests and 23 input tests. No answer model or judge was called.

The whole-payload comparison includes context, scores, ordering, source references, offsets, metadata, warnings, and nested fields. Only top-level latency is excluded. On successful runs the archive retains both warmup payloads and all timing samples; individual timed payload bytes are not retained. The independent audit directly rechecked every archived pair and the source-hashed driver/trace receipts for every timed comparison.

## Overall timing

All latency columns below are milliseconds. Mean and p95 use all four measured calls per question per arm; p95 is the nearest-rank 95th percentile. The paired ratio is the median across questions of `(candidate median of four calls) / (reference median of four calls)`. A ratio below 1 means the candidate was faster in that measurement. These are descriptive single-run statistics, not significance estimates.

| Dataset | Segmentation | Questions | v2 mean ms | Candidate mean ms | Mean change | v2 p95 ms | Candidate p95 ms | Median paired ratio |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| LoCoMo | adaptive | 1,986 | 11.477712 | 11.195432 | -2.459% | 13.296334 | 12.990011 | 0.977705 |
| LoCoMo | turn | 1,986 | 6.102892 | 6.057892 | -0.737% | 7.114613 | 7.066533 | 0.994218 |
| LoCoMo | session | 1,986 | 36.354417 | 33.967000 | -6.567% | 46.068686 | 43.027921 | 0.949951 |
| LongMemEval-S | adaptive | 500 | 8.369372 | 8.306585 | -0.750% | 12.461647 | 11.892707 | 0.999417 |
| LongMemEval-S | turn | 500 | 17.727939 | 17.518881 | -1.179% | 24.743238 | 24.455278 | 0.988449 |
| LongMemEval-S | session | 500 | 104.201518 | 102.480145 | -1.652% | 127.513811 | 125.815505 | 0.982524 |

## Development/test performance strata

These partitions describe latency only. The questions were already observed in the earlier work; calling a partition `test` here does not make this a fresh quality holdout, and no parameter was selected from these timings.

| Dataset | Segmentation | Split | Questions | v2 mean ms | Candidate mean ms | Mean change | v2 p95 ms | Candidate p95 ms | Median paired ratio |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| LoCoMo | adaptive | development | 304 | 10.306170 | 10.013392 | -2.841% | 11.484013 | 11.122864 | 0.976150 |
| LoCoMo | adaptive | test | 1,682 | 11.689454 | 11.409071 | -2.399% | 13.374622 | 13.058044 | 0.977881 |
| LoCoMo | turn | development | 304 | 5.335669 | 5.292342 | -0.812% | 6.072189 | 6.022604 | 0.993718 |
| LoCoMo | turn | test | 1,682 | 6.241557 | 6.196255 | -0.726% | 7.165011 | 7.110736 | 0.994273 |
| LoCoMo | session | development | 304 | 34.290462 | 31.754701 | -7.395% | 41.115680 | 36.654310 | 0.942815 |
| LoCoMo | session | test | 1,682 | 36.727450 | 34.366845 | -6.427% | 46.565451 | 43.380829 | 0.950935 |
| LongMemEval-S | adaptive | development | 100 | 8.210963 | 8.218160 | +0.088% | 11.278441 | 11.233305 | 0.999967 |
| LongMemEval-S | adaptive | test | 400 | 8.408974 | 8.328692 | -0.955% | 12.636211 | 12.557697 | 0.999222 |
| LongMemEval-S | turn | development | 100 | 17.701549 | 17.566977 | -0.760% | 24.916460 | 24.688131 | 0.988916 |
| LongMemEval-S | turn | test | 400 | 17.734536 | 17.506858 | -1.284% | 24.572909 | 24.336392 | 0.988345 |
| LongMemEval-S | session | development | 100 | 101.747365 | 100.413053 | -1.311% | 123.164440 | 121.271369 | 0.982672 |
| LongMemEval-S | session | test | 400 | 104.815056 | 102.996917 | -1.735% | 128.843715 | 126.537707 | 0.982489 |

## Paired distribution and policy paths

A lower aggregate mean does not imply that every question improved. Faster/slower counts compare each question's median across its four measured calls. The unchanged policy's fallback reason comes from the returned payload, so these counts do not require answers or evidence labels.

| Dataset | Segmentation | Candidate faster | Equal medians | Candidate slower | Observed policy paths |
|---|---|---:|---:|---:|---|
| LoCoMo | adaptive | 1972 | 0 | 14 | `complete_turn_packing`: 1986 |
| LoCoMo | turn | 1680 | 0 | 306 | `complete_turn_packing`: 1986 |
| LoCoMo | session | 1978 | 0 | 8 | `complete_turn_packing`: 1986 |
| LongMemEval-S | adaptive | 258 | 0 | 242 | `complete_turn_packing`: 31; `top_candidate_has_split_turn`: 469 |
| LongMemEval-S | turn | 496 | 0 | 4 | `complete_turn_packing`: 499; `no_complete_turn_fits`: 1 |
| LongMemEval-S | session | 491 | 0 | 9 | `complete_turn_packing`: 500 |

## Interpretation and limits

The strongest result is payload preservation across all observed inputs and modes. Speed changes should be assessed separately for each row. Four balanced rounds reduce first/second ordering bias, but this is still one hosted run per cell, with no independent runner replication or confidence interval. Small changes near a ratio of 1 can reflect execution noise; an isolated p95 change is not evidence of a stable tail-latency gain.

The largest observed difference is LoCoMo session mode: mean retrieval time decreases from 36.354417 to 33.967000 ms (6.567%), with a median paired ratio of 0.949951. Both of its original split strata show lower means. All six overall means are lower in this run, but the remaining changes range from 0.737% to 2.459%, so the data do not justify a broad or large speedup claim.

In particular, LongMemEval adaptive routes 469/500 questions through the unchanged `top_candidate_has_split_turn` fallback. Its overall paired ratio is close to 1, and the development-set mean slightly increases. The conservative optimization retains source validation, revision checks, transaction boundaries, and a fresh native fallback call. This run compares v2 with the equivalent implementation; it does not compare either arm with `MemoryBook.recall` alone and therefore does not demonstrate removal of the previously observed native-versus-packer overhead.

The equality scope covers these valid, stable archives, the frozen API configuration, and the Python backend. Synthetic tests cover custom API delegation, source corruption, budgets, cache behavior, and revision/transaction scenarios; this performance run itself is sequential and does not establish universal equivalence under resource exhaustion or arbitrary concurrent monkeypatching. The measurements exclude ingestion, cold start, network/model inference, and end-to-end question answering. Segmentation variants and repeated calls are not independent quality samples; absolute times from different matrix runners should not be treated as a controlled comparison between modes.

## Artifact audit and retention

The independent audit verified official ZIP digests and CRCs, exact ZIP-to-extracted file hashes, manifest completeness, frozen source/module bindings, pinned input receipts, ordered unique question IDs and denominators, every archived payload pair, budget/page constraints, balanced orders, and the independently recomputed overall and split timing summaries. The workflow completed successfully with no failure or mismatch artifact. Exact values, hashes, branch strata, paired counts, and audit scope are in [`evidence-pack-performance-audit.json`](evidence-pack-performance-audit.json).

A second read-only review independently verified all 7,458 ordered question/segmentation IDs, 402 ZIP-to-extracted file hashes, and 468 numeric timing-summary checks. It also repeated the whole archived warmup-payload comparison for the two session cells (2,486 pairs). All checks passed; neither audit reran retrieval or downloaded the original datasets.

| Artifact | ID | Official ZIP SHA-256 |
|---|---:|---|
| [evidence-pack-contracts-48225024047-1](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48225024047/artifacts/16248265180) | 16248265180 | `cdf1ed95be41837370ac9bb54e91b57a3689931252718eae17e397559dc54efb` |
| [evidence-pack-locomo-adaptive-48225024047-1](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48225024047/artifacts/16247830993) | 16247830993 | `059e44617cec7f8bd2a0397e464d2cdfa44ea3147d89db03cc5869cee82e5990` |
| [evidence-pack-locomo-session-48225024047-1](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48225024047/artifacts/16246629884) | 16246629884 | `38d09e43307ffd99be3fc3d71c5b2793b62e4b5e6d755ca317e1120d6c0e18a8` |
| [evidence-pack-locomo-turn-48225024047-1](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48225024047/artifacts/16246313796) | 16246313796 | `a92bb7d190f4d2a35809072bb6f380a23ae8091531b73a287ab7ba859b856a0d` |
| [evidence-pack-longmemeval-adaptive-48225024047-1](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48225024047/artifacts/16247147721) | 16247147721 | `2dd4e613f8487e308a7e549f8e0c3ca5b72bed776ec51255b0b1040f6b5b75b4` |
| [evidence-pack-longmemeval-session-48225024047-1](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48225024047/artifacts/16247794403) | 16247794403 | `42b00954eeb0dd17c61579b7a9676a79ebf26689b9565422f83c09b8437a8428` |
| [evidence-pack-longmemeval-turn-48225024047-1](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48225024047/artifacts/16247618140) | 16247618140 | `805ee6b1b3c8c5836a449b43a832ebac5e7ee6081e772517cb84d74cd42b8510` |

The original four-round timing records are preserved in the repository as byte-exact JSONL after decompression, using gzip with `mtime=0`. Each cell directory also contains the original `summary.json`, `source-receipt.json`, and `metadata.json`, plus an official artifact receipt. The [preservation manifest](evidence-pack-performance/preservation-manifest.json) records original and stored byte lengths and SHA-256 hashes for all 30 files. This permits future timing-summary recalculation after hosted artifacts expire.

| Dataset | Segmentation | Original timing rows | Original summary |
|---|---|---|---|
| LoCoMo | adaptive | [per-query.jsonl.gz](evidence-pack-performance/locomo-adaptive/per-query.jsonl.gz) | [summary.json](evidence-pack-performance/locomo-adaptive/summary.json) |
| LoCoMo | turn | [per-query.jsonl.gz](evidence-pack-performance/locomo-turn/per-query.jsonl.gz) | [summary.json](evidence-pack-performance/locomo-turn/summary.json) |
| LoCoMo | session | [per-query.jsonl.gz](evidence-pack-performance/locomo-session/per-query.jsonl.gz) | [summary.json](evidence-pack-performance/locomo-session/summary.json) |
| LongMemEval-S | adaptive | [per-query.jsonl.gz](evidence-pack-performance/longmemeval-adaptive/per-query.jsonl.gz) | [summary.json](evidence-pack-performance/longmemeval-adaptive/summary.json) |
| LongMemEval-S | turn | [per-query.jsonl.gz](evidence-pack-performance/longmemeval-turn/per-query.jsonl.gz) | [summary.json](evidence-pack-performance/longmemeval-turn/summary.json) |
| LongMemEval-S | session | [per-query.jsonl.gz](evidence-pack-performance/longmemeval-session/per-query.jsonl.gz) | [summary.json](evidence-pack-performance/longmemeval-session/summary.json) |

Hosted artifacts have the workflow's 30-day retention period (exact expiration is in the audit receipt). Local ZIPs and full payload archives are retained under the gitignored run directory `.artifacts/evidence-pack-48225024047`. This committed report contains metrics, identifiers, and hashes only; source conversations, question text, and full payloads are excluded. The original upstream data licenses and artifact notices continue to apply.
