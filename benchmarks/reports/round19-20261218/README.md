# AI-Memory-Book · 18 December 2026

The results here are public development measurements. A submission can be
pending even after every local test passes. We found no new confirmed
first place. See the [organizer and duplicate checks](screen.md) and the
[per-board count ledger](../round18-20261217/README.md).

## Changes and evidence

- [Product PR 21](https://github.com/Afloat16/AI-Memory-Book/pull/21) at
  [13526a61](https://github.com/Afloat16/AI-Memory-Book/commit/13526a6133e46925b5d4dc304d21f1da533916de).
  The compact catalog accepts trusted explicit aliases. It follows only one
  unambiguous hop and keeps evidence IDs when hiding overlapping statements.
  This can omit qualifiers. Retrieval defaults and stored text are unchanged.
  The 88-file freeze and 64 focused tests per backend cover the new behavior. All 21 CI jobs passed, including [all six payload comparisons](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50208495228).
- [ADEBench PR 9](https://github.com/adecubed/adebench/pull/9) at
  [f2253e0d](https://github.com/Afloat16/adebench/tree/f2253e0d92538b35a7d3d07d919a964a49342b16/examples/ai_memory_book_report).
  Three fresh builds per set and mode. Quick Core stayed at 51.9/55,
  public2 increased from 53.3 to 55/55. With file search the figures are
  61.9 and 65 out of 65. Only quick Core sets the published order.
  Dakera's 51.9 is the same number as our local quick result.
  The [board](https://adebench.dev/) does not currently list this candidate.
  A question requests a telephone number absent from the supplied source.
- [ATM-Bench](atm/README.md) Main and Hard Recall@10 reached 82.84% and
  50.01% with the same offline system. These are retrieval metrics only.
  Neither indicates an answer score. The new selection uses the complete
  public splits for development. No personal records are distributed here.
  [Issue 18](https://github.com/atmbench/atmbench.github.io/issues/18) is
  the single entry for both splits.
- [AMA-Bench](ama/README.md) uses one fixed reader over disjoint batches. The self-score rose from 66.07% to 70.50% across all 2,496 questions. Five domains improved and Text2SQL regressed by 0.77 points.
  This candidate has not been submitted. The [submission policy](https://huggingface.co/spaces/AMA-bench/AMA-bench-Leaderboard/blob/da059ea46daf673df766510c121a075e9e97ba01/app.py)
  permits one entry per user per week. The 17 December receipt for the
  earlier 66.07% self-assessment remains separate.
