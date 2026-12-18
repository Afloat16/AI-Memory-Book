# Dated evidence and memory evaluations · December 18, 2026

[Product PR](https://github.com/Afloat16/AI-Memory-Book/pull/24) builds
on #23. It adds complete-turn selection with original source positions,
a date helper and bounded V2 action traces. The public corpus
informed development. External ranking and publication require review.

| Evaluation | Candidate | Published reference | Interpretation |
| --- | ---: | ---: | --- |
| [OmniMemEval LongMemEval-S](omni/) | 480/500, 96.00% | Maasv 91.20% | Contributor run, different reader and prompt |
| [LongMemEval original judge](original/) | 462/500, 92.40% | Chronos 95.60% | New raw count, up from 449/500 |
| [PersonaMem v2](pm/) | 2,718/5,000, 54.36% | MemOS 40.58% | Local supervised choice model |
| [LoCoMo four categories](locomo/) | 1,399/1,540, 90.84% | Counterparts 90.97% | One pass, different reader |
| [BEAM 100K](beam100k/) | 75.90 | Maasv 76.38 | Mean nugget score, different reader |
| [BEAM 10M](beam10m/) | 60.31 | Maasv 65.09 | Mean nugget score, different reader and time segmentation |
| [HaluMem-Medium](halumem/) | 2,840/3,467, 81.92% | EverOS 88.66% | QA only, different reader |
| [BEAM 100K source coverage](beam-retrieval/) | 289/355 | Prior 245/355 | All cited turns, excludes 45 unmarked items |
| [Source coverage](thread/) | 468/470 | Prior 458/470 | History only, no abstentions |
| [ATM Main Recall@10](atm/) | 83.3917% | RE-call 94.05% | Public set used for tuning, QS unavailable |
| [ATM Hard Recall@10](atm/) | 80.8311% | duorou-memory 80.76% | Public tuning, 31 questions, small margin |
| [MemSyco](memsyco/) | 7,132/7,132 statements | No score | Memory adapter only |

The two LongMemEval-S answer rows come from **one set of 500 predictions**. The judging
protocols differ. The [error analysis](residual/) checks which source
turns were present for the 38 errors under the original protocol. No item-level or run-level winner selection was used.
[LongMemEval V2](https://github.com/Afloat16/AI-Memory-Book/blob/7e89c08a231dc37d677a349f17e89846f1b4d015/docs/longmemeval-v2.md)
has three scored Small submissions, five operating points, and no Medium
submissions. The separate references and baselines do not count. Its
metric combines accuracy and query latency. We ran only a trace pilot
on four trajectories and validated both tier manifests. No V2 QA run.

See [submission status](submissions.md), [participation counts](boards.md), [additional checks](screen.md)
and [previous submissions](../round21-20261218/screen.md).
This evidence branch retains the earlier reports for cross-round
reproduction. Use the linked commits for product and pipeline code.

[Counting across dated reports](tally/) uses independent synthetic examples. It has no new benchmark score.

## Checks after scoring

The following diagnostics used the public data and have no new QA score.

| Experiment | Coverage result | Interpretation |
| --- | --- | --- |
| [LoCoMo](locomo/follow/) | 1,438 → 1,470 of 1,540 with all sources | At most 5,000 additional bytes |
| [HaluMem](halumem/follow/) | 2,203 → 2,489 of 2,596 with all source sessions | Recency alone reached 2,233 at the same extra budget |
| [BEAM 100K](beam100k/follow/) | 289 → 291 of 355 with all sources | Same budget, fewer individual sources retained |
| [BEAM 10M](beam10m/follow/) | 62 → 79 of 175 with all source positions | Larger budget, weaker than a simple control on synthetic data |
| [BEAM 10M compact](beam10m/compact/PUBLIC.md) | 6 → 13 of 20 multi-session questions with all sources | Different budget, ordering still incomplete |
