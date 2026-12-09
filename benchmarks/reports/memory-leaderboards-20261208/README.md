# Memory leaderboard campaign — 2026-12-08

**Status: executable adapters, public retrieval measurements, and an opt-in
packing improvement. No official leaderboard score or rank has been obtained.**
The hosted replay completed both methods on all 1,986 LoCoMo and 500
LongMemEval cleaned-S questions: 4,972 method-run records over 2,486 distinct
dataset questions. No answer model or judge was called.

[Draft PR #5](https://github.com/Afloat16/AI-Memory-Book/pull/5) contains the work.
Evaluated source commit: `767d203a78ca32118cfd14e0f62f48be7f3d9185`;
GitHub checked out merge commit `ace041eb0e6ad1676306f1c48a764d8038a83a06`.
The final report-only commit does not modify the evaluated implementation,
protocol or workflow; its own HEAD was not rerun through CI.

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
| Mean retrieval time, hosted single pass | 4.21 ms | 9.29 ms | **about 2.2×** |
| Retrieval p95, hosted single pass | 5.83 ms | 10.55 ms | **higher latency** |

The denominator excludes 375 unanswerable controls and two answerable
questions without source-unit annotations. Those questions remain in the full
trace and query count. Five unresolved annotations remain misses rather than
being dropped. Full source-unit coverage requires the entire annotated message or turn.
A partial hit can contain the answer, and a complete hit does not ensure that
a reader answers correctly. Neither number is QA accuracy.

Across the eight test conversations, full-unit coverage improves in seven and
ties in one. At the question level, all-full outcomes improve on 130 questions,
regress on 49, and tie on 1,126. Thus the aggregate gain is not universal.
See [paired conversation analysis](locomo-heldout-paired-analysis.json) for all
groups, paired wins/losses and an exploratory conversation-cluster interval.
Eight conversations are a small sample; no broad superiority claim follows.

Sources: hosted [baseline summary](hosted-48083513388/locomo-test-native/summary.json),
[candidate summary](hosted-48083513388/locomo-test-complete_turn/summary.json), and
their compressed per-query metrics. The hosted replay reproduced the local
coverage and context-size counts exactly. Original local [baseline](locomo-test-native-v2/summary.json)
and [candidate](locomo-test-complete-turn-v2/summary.json) records are retained;
local mean times were 4.38 and 10.32 ms. These are sequential single-pass
measurements on different hosts, not a repeated controlled latency study.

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

## LongMemEval full hosted result

Both methods completed all 500 cleaned-S questions under the same final
2,400-character budget and five-page limit. All runs are complete, and original
question IDs/order and trace SHA-256 match the frozen protocol. Development
and test records remain separate; they are not combined into an independent
held-out score.

| Partition | Questions | Complete units, native → candidate | All-full questions, native → candidate | Partial units, native → candidate |
|---|---:|---:|---:|---:|
| Development | 100 | 53 → 53 / 176 | 16 → 18 / 90 eligible | 100 → 97 |
| Original test, including family overlap | 400 | 214 → 223 / 710 | 71 → 79 / 380 eligible | 407 → 402 |
| Test without development-family overlap | 389 | **213 → 222 / 699** | **71 → 79 / 374 eligible** | **402 → 397** |
| Test with development-family overlap | 11 | 1 → 1 / 11 | 0 → 0 / 6 eligible | 5 → 5 |

The last two rows partition the 400-question test row, rather than adding more
questions. The [pre-score strata](../../longmemeval_family_strata.json) were
frozen before test execution. Fifteen of the 389 family-clean cases and five of
the 11 overlapping cases are unanswerable controls; all remain in the traces.

On the 389 family-clean test cases, complete-unit recall rises from **30.47% to
31.76% (+1.29 percentage points)**. Mean retrieval time rises from **6.32 to
13.79 ms**; p95 rises from **10.47 to 20.12 ms**. Weak session hits decline from
537 to 529 / 707. The candidate therefore trades some broad/partial coverage and
latency for a small gain in complete evidence. This is not evidence of improved
reader accuracy or frontier performance. Entire annotated messages can exceed
the final retrieval budget, so a missing complete unit is not automatically a
wrong answer.

At the eligible question level, complete-unit counts improve on 11 cases,
regress on two and tie on 361. All-full outcomes improve on nine, regress on
one and tie on 364. The native and candidate context strings are identical on
364 / 389 questions (93.57%), despite the higher mean latency. This is an
observed output-equality rate, not an instrumented fallback rate. See the
[paired analysis](hosted-48083513388/longmemeval-paired-analysis.json).

Sources: hosted [native](hosted-48083513388/longmemeval-test-native/summary.json)
and [candidate](hosted-48083513388/longmemeval-test-complete_turn/summary.json)
summaries, including `family_strata`, and compressed per-query metrics.

The valid local [native development baseline](longmemeval-baseline-adaptive-attempt5/summary.json)
is retained, as is the local candidate attempt interrupted after 49 questions
by a full shared volume. That interrupted attempt has no complete summary and
is excluded from scored comparisons. The hosted run completed the unchanged
file-backed SQLite protocol, and reproduced the local native development
coverage counts.

## Hosted verification and preserved evidence

[The successful hosted workflow](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48083513388)
ran all eight predefined dataset/split/method combinations. The downloaded ZIP
matched GitHub's artifact digest:

`842251b38e6eb1a8f2b83a285f84815060208e8232dd14c2294f844228667ed3`

The independent download audit checked all artifact file hashes, all 42 source
snapshot hashes against the current checkout, all eight gzip roundtrips, exact
frozen ID order/uniqueness, completion receipts and recomputed overall metrics.
A second [independent audit](hosted-48083513388/independent-audit.json) recomputed
overall, category and family-stratum statistics without calling the harness's
summary function. Both LoCoMo arms match the original local metrics, contexts
and result objects on all 1,682 test questions; timing/runtime details differ.
[The extraction audit](hosted-48083513388/audit.json), source/trace manifests, original
summaries and sanitized per-query records are preserved in this report. The
full text-bearing trace artifact is attached to the workflow (artifact
`16179620923`, retention until 2027-01-07); it carries the upstream data terms.
The version-pinned workflow can reproduce those traces after artifact expiry.
No raw datasets, SQLite databases, query text, context text or reference answers
are included in the committed report records.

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
The [full GitHub CI](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48083513400)
completed all **11 jobs successfully**, including Python 3.10/3.12/3.13/3.14/3.15,
MCP dependencies, browser behavior, container and three platform installers.
Python 3.12 discovered 1,787 tests with 156 skips; the MCP environment discovered
1,787 with 15 skips. Non-skipped tests passed. These totals overlap across
runtimes and must not be added as distinct tests. [The CI receipt](validation/github-ci.json)
records jobs, exact counts and original log hashes for the evaluated source
commit above. The final report-only commit uses `[skip ci]` after verifying
that every evaluated source/protocol/workflow hash is unchanged.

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

The remaining milestones are fixed-model QA/judge runs with usage records,
quality/latency operating-point comparisons on independent development data,
and an official submission once the relevant admission and deployment
requirements are satisfied. No later tuning has used these test results; a
future method-selection cycle must account for these now-observed test sets.
