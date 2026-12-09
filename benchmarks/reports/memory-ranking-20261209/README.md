# Memory benchmark submission and implementation validation — 2026-12-09

## Current evidence and publication status

**Later same-day update:** the [frozen optional precision comparison and
independent audit](../precision-recall-20261209/README.md) now preserve the
candidate's full 77-case and 12-turn results. Single-turn strict passes rise
from 23 to 27, but required evidence is lost in two compound questions and one
session turn; native retrieval remains the default and submitted provider.
The live official board and upstream submission were checked again, with
versioned source snapshots. There is still no accepted official rank.

The complete **PrecisionMemBench** official suite has been executed locally
and reproduced in a real pinned Docker container on GitHub Actions against
AI-Memory-Book's native lexical retrieval API. The provider wrapper was
frozen before executing the official cases. No reader, judge, embedding model,
or paid inference endpoint was used. The upstream fixtures, adapters, tests,
and scoring code were left unchanged; only a provider registration was added.

These are reproduced official-protocol measurements. **They are not an
accepted leaderboard entry or an official rank.** PrecisionMemBench accepts a
source wrapper and produces its own scores after maintainer review and rerun.
The formal submission is now open as
[tenurehq/precisionMemBench PR #22](https://github.com/tenurehq/precisionMemBench/pull/22),
with 15 wrapper/reproduction files and provider registration, at submission
commit `58c306f402adc949800de6930afb50c056df6a1a`. It is ready for maintainer
review, not a draft. No maintainer-run result or accepted public row has been
observed as of this report.

| Official output | Complete denominator | Passed | Mean precision | Mean recall |
|---|---:|---:|---:|---:|
| Single-turn retrieval | 77 cases | 23 / 77 | 0.3195 | 0.9468 |
| Active retrieval subset | 43 cases | 6 / 43 | See official aggregation note | See official aggregation note |
| Session retrieval | 12 turns across 2 sessions | 0 / 12 | 0.1968 | 1.0000 |

The official single-turn precision mean uses **61 non-null case values** in
this run; recall uses **43**. The upstream README's short statement that both
means use 43 active cases does not match the actual scoring code. We preserve
the unmodified official output and disclose its actual denominator. Session
precision uses 12 non-null values; session recall uses 11.

If inserted into the pinned upstream README's existing 13-provider table,
the reproduced result occupies **numerical position 3 of 14** for single-turn mean
precision, active passes, and total passes, behind Tenure and Open Knowledge
Format. Mean recall occupies position 9 of 14. All 13 existing systems remain
in this comparison. Session passes are zero, tied with ten existing systems;
that does not establish competitive session behavior.

These positions are a static comparison with historical published rows, not a
same-environment rerun or an accepted rank. Baseline provenance is incomplete
or records older dirty worktrees in several cases. The Hugging Face board's
July snapshot differs from the README's corrected September results and is
not mixed into this comparison. No cross-system latency rank is inferred.

The main observed failure is excess returned evidence: 54 single-turn cases
fail, with 151 unexpected-belief assertions and 4 missing-belief assertions.
All 12 session turns fail, with 66 unexpected-belief assertions and 4 explicit
noise assertions. These assertion counts are not additional independent cases.
High recall alone does not establish precise retrieval or noise isolation.

## Reproduction evidence

- [Formal submission PR #22](https://github.com/tenurehq/precisionMemBench/pull/22)
- [Successful real Docker reproduction](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48225017073)
- [Hosted reproduction analysis and audit](precisionmem-hosted-analysis.md)
- [Original local reports and manifest](precisionmem-local/manifest.json)
- [Single-turn official report](precisionmem-local/retrieval-report-ai-memory-book.json)
- [Session official report](precisionmem-local/session-retrieval-report-ai-memory-book.json)
- [Pre-evaluation source/configuration freeze](precisionmem-local/freeze.json)
- [Commands and complete execution receipt](precisionmem-local/execution.json)
- [Independent source, coverage, and metric audit](precisionmem-local-audit.json)
- [Comparative interpretation and detailed limitations](precisionmem-local-analysis.md)
- [Reproducible submission wrapper](../../competitors/precisionmembench/SUBMISSION.md)
- [Integration guide](../../../docs/precisionmem.md)

The core source commit is `38c4b88d9efb908f879e18f7a097aa8bbe15e8a9`;
the separately added wrapper source is identified by its SHA-256
`667ad0851a83196578e62fad3de80da071565f6c49834a73b97995cd7f217307`.
The benchmark commit is `61a712a1754e7d27b6dee42da32a2c214b003ece`.
The preflight receipt distinguishes local startup failures with zero scored
cases from the eventual complete run. No retrieval algorithm was changed
between those startup attempts and the scored run.

The hosted reproduction completed all 77 single-turn records and all 12 turn
records. Every per-case scoring field matched the local run, excluding only
retrieval latency. Its image ID, dependency receipts, original reports, TAP
logs, service operations, and file hashes are retained in the hosted evidence.
The workflow's success means execution and evidence are complete; measured
semantic assertion failures remain failures in the reports.

## Source validation and unchanged-policy regression

The tested project source commit is
`f9e8b8a42954637b1273bc038c9d82ab9a1da2b5`. GitHub's PR merge checkout
`55e5d7ae52829ab0249ca648758cc5bd3d2818fd` has the identical tree
`37491620c7b49005b30e4c6af34bead11ee310b8`; the source branch has not been
merged into the project's main branch.

[Full project CI](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48225023928)
passed all **11 jobs**, including supported Python versions, MCP, browser,
container, and installers. The Python 3.12 core job discovered 1,839 tests,
with 165 skips; the MCP job discovered 1,839, with 24 skips. These are test
discovery totals, not counts of executed assertions. See [CI receipt](ci-receipt.json).

[The eight fixed public retrieval replays](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48225023865)
also completed successfully. The independent audit verified 75 artifact file
hashes, 43 source hashes, all 4,972 method-query records, exact ordered query
IDs, complete denominators, and context/result budgets. Every retained prior
per-query diagnostic metric and context length matched the December 8 run.
This comparison does not assert byte equality with the prior full payloads;
the new paired implementation study below performs that separate check.
See [replay audit](public-replay/independent-audit.json) and the preserved
original [run matrix](public-replay/matrix.json).

The replay retains LoCoMo test complete-evidence counts of 969 to 1,047 out of
2,054 annotated units, and LongMemEval family-clean test counts of 213 to 222
out of 699. This is a regression confirmation on previously observed public
questions, not additional independent evidence for generalization.

## Equivalent execution optimization

The new opt-in `memory_book.evidence_pack_fast.recall` retains the frozen
`complete-turn-v2` policy. It defers unused lexical scoring work until after
source validation and accounts for trial context lengths without repeatedly
rendering all selected pages. It preserves source reads, integrity checks,
snapshot retries, original turn ordering, and fresh native fallback behavior.
Customized runtime behavior and cached requests use the reference path.

The implementation identifier is `complete-turn-v2-equivalent-v3`. It is also
available through the explicit `complete_turn_fast` packing option in the AML
and LongMemEval-V2 adapters. Native recall remains the default.

The [completed six-cell comparison](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48225024047)
replayed all 1,986 LoCoMo and 500 LongMemEval cleaned-S questions under adaptive,
turn, and session segmentation. All **7,458 question/segmentation pairs** passed
whole-payload equality after removing only the top-level elapsed-time field.
Both arms were warmed before four balanced paired timing rounds per question.
The frozen driver compared all 14,916 warmup and 59,664 timed responses. The
independent audit directly rechecked every archived warmup payload pair and
recomputed the complete timing statistics; individual timed payload bytes are
not archived on success, and their equality is enforced by the frozen driver.

| Dataset | Segmentation | v2 mean retrieval, ms | Equivalent implementation, ms | Observed mean change |
|---|---|---:|---:|---:|
| LoCoMo | adaptive | 11.477712 | 11.195432 | -2.459% |
| LoCoMo | turn | 6.102892 | 6.057892 | -0.737% |
| LoCoMo | session | 36.354417 | 33.967000 | -6.567% |
| LongMemEval cleaned-S | adaptive | 8.369372 | 8.306585 | -0.750% |
| LongMemEval cleaned-S | turn | 17.727939 | 17.518881 | -1.179% |
| LongMemEval cleaned-S | session | 104.201518 | 102.480145 | -1.652% |

These are descriptive measurements from one hosted run per cell, with a warmed
file-backed SQLite connection, Python backend, and result cache disabled.
They do not establish statistically significant gains, universal acceleration,
or end-to-end QA latency. Different modes used separate runners. LongMemEval's
adaptive development stratum has a slightly higher candidate mean (+0.088%);
its overall paired median ratio is almost 1. The optimization also does not
remove the independently observed overhead of the packer over native recall.
See [all timing and policy-path results](evidence-pack-performance.md) and
the [independent audit](evidence-pack-performance-audit.json).

These public questions have already been observed in the prior evaluation.
This replay is an equivalence/performance regression, **not a new independent
quality test**. PrecisionMemBench uses ordinary native recall and does not use
either complete-turn packer, so a packer speed change cannot be claimed as a
PrecisionMemBench quality improvement.

## Earlier retrieval diagnostics and other boards

The [2026-12-08 audited report](../memory-leaderboards-20261208/README.md)
documents complete source-evidence recall of 50.97% on LoCoMo's test partition
and 31.76% on the LongMemEval test stratum without development-family overlap.
Those are repository source-coverage metrics; no answers were generated or
judged, so they cannot be converted into official QA accuracy or rank.

The [current route assessment](../../../docs/open-memory-leaderboards-20261209.md)
records verified submission requirements for PrecisionMemBench, LongMemEval-V2,
GateMem, ATM-Bench, AMB, and additional community venues. AML's current intake
is closed. Broader answer-quality submissions still need the required model
endpoints, credentials, and inference budget. None of those missing stages is
represented as a completed leaderboard result.

The [additional ATM-Bench source review](atm-submission-feasibility.md) confirms
that its released text can support a CPU-only retrieval measurement, but a
Recall-only row's acceptance into the main QS-ranked board is not established.
No ATM retrieval or QA score is claimed. LongMemEval-V2 requires complete web
and enterprise runs with its designated Qwen3.5-9B reader and GPT-5.2 judge;
GateMem requires its GPT-4o judge before submission. Those stages remain blocked
by missing callable model credentials/runtime and a specified inference budget.

## Attribution

PrecisionMemBench: Jeffrey Flynt / Tenure, public benchmark repository and
MIT-licensed fixtures, pinned above. See the [official submission rules](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/SUBMITTING.md).
LoCoMo and LongMemEval attribution and data terms remain those recorded in the
earlier report and in each hosted artifact's license notice; the project code
license does not relicense benchmark text.
