# Round 6 development result — 2026-12-12

Frozen source: e7244d8495e9cbfa0e6def47487e0354c82a5150. Hosted run: https://github.com/Afloat16/AI-Memory-Book/actions/runs/48911174122 (success). Artifact: https://github.com/Afloat16/AI-Memory-Book/actions/runs/48911174122/artifacts/16588614973. Downloaded ZIP SHA256 059f8011ece28d40e748f46b73e4b8d9174698c4a75ce02ddd50da8f07c4b47a, 44,453 bytes, 11 members; all 10 manifest file hashes independently verified. The archive job preserves the identical zip (including all candidates and per-question results) on the isolated branch.

105 exposed source-hash development examples, 76 scoreable, 29 empty gold, 4822 source messages, original scorer, no new inference, exact baseline ordered-coordinate and score parity. 12 synthetic contracts passed. All candidate decisions were fixed before the run.

| Policy | Hit@10 | Macro evidence recall | All evidence recall | Gate |
| --- | ---: | ---: | ---: | --- |
| control | 96.05263158% | 95.39473684% | 94.73684211% | baseline |
| discount-overlapping-context | 97.36842105% | 96.71052632% | 96.05263158% | pass |
| boost-isolated-context | 96.05263158% | 94.73684211% | 93.42105263% | fail |
| combined-context-novelty | 96.05263158% | 95.39473684% | 94.73684211% | tie, fail |

Selected discount policy has one win, zero losses and 75 ties for each primary metric (+1.31578947 percentage points each). The win is a preference evidence question; the boost policy loses one changing-evidence question (2/2 to 1/2). Full IDs and rankings are retained in the archive. These are diagnostic results, never ranking rules. No new timing or model inference measurement, no full 525 run, no independent validation, no score promotion or external submission change. The next full scientific execution must freeze source and models and meet the original plan's gates; prior public data are not hidden holdout.
