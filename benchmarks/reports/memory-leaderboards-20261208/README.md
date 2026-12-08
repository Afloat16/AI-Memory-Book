# Memory leaderboard campaign — 2026-12-08

**Status: executable adapters, public retrieval measurements, and an opt-in
packing improvement. No official leaderboard score or rank has been obtained.**
No answer model or judge was called in these local experiments.

Implementation and reproduction: [external evaluation guide](../../../docs/memory-leaderboards.md),
[AML adapter](../../../docs/aml.md), [LongMemEval-V2 adapter](../../../docs/longmemeval-v2.md).

## Measured LoCoMo result

The source was frozen before testing eight complete conversations (1,682
questions). Both arms use adaptive segmentation, a 2,400-character final
context including citations, at most five returned pages, original questions,
exact project scope, relevance ordering and no result cache. The candidate
retrieves up to 20 pages internally, so it performs more retrieval work.

| Independent conversation test | Native baseline | Complete-turn v2 | Change |
|---|---:|---:|---:|
| Complete original evidence units | 969 / 2,054 (47.18%) | 1,047 / 2,054 (50.97%) | +78 units; +3.80 percentage points |
| Questions with all required evidence complete | 700 / 1,305 | 781 / 1,305 | +81 questions |
| At least partial original evidence units | 1,111 / 2,054 | 1,047 / 2,054 | **−64 units** |
| Mean context characters | 2,386.17 | 2,349.75 | −36.42 |
| Mean retrieval time, local single pass | 4.38 ms | 10.32 ms | **about 2.4×** |
| Retrieval p95, local single pass | 6.12 ms | 14.72 ms | **higher latency** |

The denominator excludes 375 unanswerable controls and two answerable
questions without source-unit annotations. Those questions remain in the full
trace and query count. Five unresolved annotations remain misses rather than
being dropped. Full source-unit coverage is stricter than answer correctness;
a partial hit may or may not contain the answer. Neither number is QA accuracy.

Across the eight test conversations, full-unit coverage improves in seven and
ties in one. At the question level, all-full outcomes improve on 130 questions,
regress on 49, and tie on 1,126. Thus the aggregate gain is not universal.
See [paired conversation analysis](locomo-heldout-paired-analysis.json) for all
groups, paired wins/losses and an exploratory conversation-cluster interval.
Eight conversations are a small sample; no broad superiority claim follows.

Sources: [baseline summary](locomo-test-native-v2/summary.json),
[candidate summary](locomo-test-complete-turn-v2/summary.json), and their
compressed per-query metrics in the same folders.

## Why this optimization was selected

Only the two development conversations (304 questions) informed selection.
With corrected annotation parsing there are 231 eligible questions and 309
required source units.

| Development configuration | Complete units / 309 | All-full questions / 231 |
|---|---:|---:|
| Native adaptive, five pages | 147 | 118 |
| Native turn segmentation | 135 | 113 |
| Native session segmentation | 120 | 97 |
| Native adaptive with coverage routing | 148 | 118 |
| Native adaptive, ten returned pages | 37 | 30 |
| Native adaptive, twenty returned pages | 25 | 20 |
| Complete-turn v2, five returned pages / twenty candidates | 175 | 141 |

Increasing the number of returned pages under the same character ceiling
fragmented the evidence. Complete-turn packing instead retains exact source
units and accounts for citation costs. It uses candidate-local BM25 with real
term frequencies and a fixed 0.25 native page-score prior. Source text is
never generated or rewritten.

An independent synthetic regression found that a relevant long turn split
across pages could be displaced by an irrelevant complete short turn. The v2
guard retains native recall when the top-ranked candidate contains a split
source turn. This fix occurred before any test execution and did not change
the development coverage counts. The original v1 freeze remains in the tree;
[the superseding v2 freeze](../../memory_candidate_freeze_v2.json) records the
reason and exact method SHA-256:

`bed65c5356196e980765f6fc5ed3a69bffd05c089a3134bdce1efdde5f6f6fdf`

The method stays **opt-in**, including in both external adapters. Reader/judge
accuracy has not established that this packing tradeoff helps final answers.

## LongMemEval status

The corrected local native baseline completed all 100 development questions:

| Development diagnostic | Result |
|---|---:|
| Complete source units | 53 / 176 (30.11%) |
| Partial source units | 100 / 176 (56.82%) |
| All-full questions | 16 / 90 eligible |
| Weak answer-session hits | 134 / 172 (77.91%) |

See [the valid attempt-5 summary](longmemeval-baseline-adaptive-attempt5/summary.json).
The gap between session hits and retained answer-bearing text is a concrete
limitation. It does not imply a 69.89% wrong-answer rate: entire annotated
messages can be much longer than a 2,400-character retrieval budget.

The local candidate run stopped after 49 questions when the shared execution
volume filled. It has no complete summary and is **not** included as a scored
comparison. A dedicated hosted workflow is provided to replay both datasets,
both splits and both arms using the unchanged file-backed SQLite protocol.
Hosted results must be checked and recorded before a full-500 claim is made.

The historical LongMemEval split used complete question IDs, which placed
11 answerable/abstention question families across development and test. The
[pre-score strata](../../longmemeval_family_strata.json) identify the 389 test
IDs without development-family overlap and the 11 paired-family diagnostics.
The full public benchmark remains 500 questions; the original 400-question
test set is not entirely family-independent.

## Data and scoring corrections retained in the audit

All inputs use exact public revisions and uncompressed SHA-256 in
[the original protocol](../../public_memory_protocol.json). Subsequent
[protocol addenda](../../public_memory_protocol_addendum.json) are explicit;
the original protocol and failed attempts have not been silently replaced.

1. LongMemEval repeats some source session IDs. Each occurrence now gets a
   unique physical session by history position, so no source is overwritten.
2. Original LongMemEval IDs can contain `answer_` or `_abs`. They are excluded
   from memory titles, project names and returned evidence headers. Original
   identities exist only in scorer-side mappings and output bookkeeping.
   Earlier attempts are explicitly invalidated for final use.
3. LoCoMo sometimes encodes two evidence IDs in one string. Conservative
   separator parsing corrected the development denominator from 308 to 309;
   old traces were rescored without changing their retrieval outputs.
4. Session pages can exceed 100,000 characters. Source authentication now
   follows paginated reads while preserving original absolute coordinates.
5. The scorer distinguishes whole-page hits, actual returned spans, complete
   source units, partial units and weak session hits. It validates full query
   coverage and never substitutes an incomplete run for a full result.

[Attempt audit](attempt-audit.json) preserves completion states, invalidations,
error signatures, source-run hashes and per-query metric hashes. This public
report contains no dataset conversation bodies or reference-answer text.
Original text-bearing local traces are separate from these sanitized records.
LoCoMo data is by Maharana et al., Snap Research, under
[CC BY-NC 4.0](https://github.com/snap-research/locomo/blob/main/LICENSE.txt);
the project MIT license does not relicense those data.

## Validation and submission boundary

The local focused suite passed **131 tests**, including source-coordinate
checks, user isolation, concurrent/idempotent AML writes, source revision
races, full-dataset completeness, input leakage guards, downloader integrity,
reader call-budget/resume behavior and real upstream V2 adapter contracts.
[Validation records](validation/) retain the original log and its checksum.
The V2 contract tests execute the pinned official registry/trajectory/runner
interfaces while replacing the final model invocation; they are not official
reader/judge evaluations.

As verified on 2026-12-08:

- [AML Cycle 2](https://agentmemoryleaderboard.ai/results/cycle-2/) is closed.
  Its open-source Textual winner is Resurface at 61.22; the Coding winner is
  InsightMem at 63.33% resolved. These use AML's official suites and cannot be
  compared numerically with the evidence-recall percentages above.
- [LongMemEval-V2](https://xiaowu0162.github.io/longmemeval-v2/) has a formal
  submission process. It ranks LAFS gain over accuracy/latency operating
  points, with mandatory reader/judge settings and complete two-domain runs.
- No public deployment, Eval Key, reader/judge credential or inference budget
  was available. No admission form or leaderboard package was submitted.

The immediate next milestones are a verified hosted full retrieval replay,
fixed-model QA/judge runs with usage records, and an official submission once
the relevant admission and deployment requirements are satisfied.
