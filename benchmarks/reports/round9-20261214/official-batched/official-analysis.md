# Round9 official artifact: independent read-only review

**PASS_READ_ONLY_ARTIFACT_REVIEW.** The complete downloaded artifact and its repository copy are internally consistent with the frozen source, original recorded rows and hosted native-store audit.

Run [49304640228](https://github.com/Afloat16/AI-Memory-Book/actions/runs/49304640228); source `945a7163d7584654447f8ca8ada486b2775cda2c`; GitHub artifact `16762510352`.

## Integrity and execution

All 47 payload files plus the inventory match their hashes, all 48 ZIP members match the extracted files, and the repository copy is byte identical. The ZIP is 4,691,264 bytes with SHA256 `96f0f9506dce21211881094d26e2eb55d8201277e2a6ebb8f23fe3b6fe2ef1dd`.

The review checked 26 project-source pins, six frozen evidence files and 33 native source files. Preparation, before-run and after-run runtime/source records agree. The actual 52 upstream + 13 portable contracts all passed, with no failures, errors, skips, expected failures or unexpected successes. The 16 auditor controls and 12 host controls also passed. Exactly one unchanged official CLI invocation ran with fresh output and corpus paths; all six recorded subprocesses completed successfully.

## Actual results and costs

| Population | Queries | Mean recorded score | Versus historical v2: wins / losses / ties |
|---|---:|---:|---:|
| all776 | 776 | 0.8672520422724044 | 17 / 15 / 744 |
| development267 | 267 | 0.8807298613177945 | 6 / 8 / 253 |
| historical509 | 509 | 0.8601821450521310 | 11 / 7 / 491 |

The raw official accuracy remains **0.8672520422724045**. The arithmetic audit's `statistics.mean` is **0.8672520422724044**. The difference is one floating-point ULP (1.1102230246251565e-16); all 776 per-query scores are identical to the frozen guarded reference. Neither number has been substituted into the original result.

All 776 recorded score/correctness/reason rows and guard receipts match the original records. All 776 rendered contexts were reconstructed directly from the recorded returned documents and compared verbatim. The returned source IDs, scope, coordinates and content lengths match their frozen mappings. All 15 individual losses against historical v2 remain present. The hosted frozen response auditor separately reported exact original-source slices and tokenizer checks; this review did not rerun that scorer or ranker.

The original current-run costs are retained: **22,907.3 ms ingestion for 714 documents**, **69.0 ms mean retrieval**, and **3,435.6 mean rendered context tokens**. The CLI wall time was 80.029623 seconds. These are observations from one host/run, including receipt overhead, and do not establish a controlled speedup against earlier hosts or the old 90.2 ms figure.

## Actual store evidence and its limit

All 714 source mappings and full-original-content receipt rows match the historical originals exactly. The hosted read-only SQLite audit recorded 714 sessions, 714 turns, 714 projects and 96,820 indexed pages. Its two database identities agree with the lossless archive manifest: **862,617,600 bytes** native database and **109,015,040 bytes** source directory, totaling **971,632,640 bytes**.

**Those SQLite databases are not in the downloaded artifact.** They were read on the hosted runner by the frozen store auditor. This local review verified the auditor's output, database identities and all 714 original-content receipts; it did not re-open or independently re-read the absent databases. This distinction also applies to original full-source slice validation reported by the hosted response auditor.

## Interpretation

This is a successful actual CLI/native-store transfer check with complete parity on the already exposed historical 776-query regression set. It establishes no new hidden-holdout result, no quality gain over the prior guarded reference, and no organizer acceptance or leaderboard position.

The review used Python's standard library for reading, hashing, exact text/row comparisons and arithmetic. It made zero scorer/ranker calls, zero native ingestions and zero SQLite reads, and changed no frozen source, plan or artifact file.
