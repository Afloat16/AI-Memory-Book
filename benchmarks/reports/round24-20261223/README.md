# Round 24 · December 23, 2026

[Leaderboard snapshot and 17 submission records](boards.md) ·
[Source](../../round24) · [Synthetic tests](../../../tests/test_round24.py)

These optional profiles run from a source checkout based on
[v1.0.0](https://github.com/Afloat16/AI-Memory-Book/tree/f0f2bf5ab26e8976455cc248e3644dab4f332c52).
The installed library, default retrieval settings and release are unchanged.
All benchmark comparisons use public data previously seen during development.

| Track | Measurement | Previous | Round 24 | Change |
| --- | --- | ---: | ---: | ---: |
| [PersonaMem v2](pm/) | Matched answer, 5,000 items | 54.36% | 83.06% | +28.70 pp |
| [ATM-Bench Main](atm/) | Mean Recall@10, 1,013 items | 83.3917% | 83.7405% | +0.3488 pp |
| [ATM-Bench Hard](atm/) | Mean Recall@10, 31 items | 80.8311% | 81.1537% | +0.3226 pp |
| [LoCoMo](retrieval.md#locomo) | All annotated evidence visible | 1,470 / 1,540 | 1,476 / 1,540 | +6 questions |
| [HaluMem-Medium](retrieval.md#halumem-medium) | All mapped source sessions visible | 2,493 / 2,596 | 2,588 / 2,596 | +95 questions |

**Interpretation.** PersonaMem uses the same retrieved prompts as before.
The new supervised reader scores 81.22% even with history suppressed.
ATM-Bench Hard improves on one item, with no QS score. LoCoMo and HaluMem
measure source visibility under fixed byte budgets. Their published QA
scores have not changed. The incomplete BEAM 100K run remains excluded.

**Published context.** Before these updates, the OmniMemEval summary
already showed the highest numeric cells for AI-Memory-Book on LoCoMo,
LongMemEval, BEAM 10M and PersonaMem v2. Readers and budgets differ.
No additional official ranking follows from the local runs.
