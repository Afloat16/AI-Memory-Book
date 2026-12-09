# Memory benchmark submission and implementation validation — 2026-12-09

## Current evidence and publication status

The complete **PrecisionMemBench** official suite has been executed locally
against AI-Memory-Book's native lexical retrieval API. The provider wrapper was
frozen before executing the official cases. No reader, judge, embedding model,
or paid inference endpoint was used. The upstream fixtures, adapters, tests,
and scoring code were left unchanged; only a provider registration was added.

These are locally reproduced official-protocol measurements. **They are not an
accepted leaderboard entry or an official rank.** PrecisionMemBench accepts a
source wrapper and produces its own scores after maintainer review and rerun.
The submission and independent container-validation receipts will be recorded
here after those steps finish.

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
the local result occupies **numerical position 3 of 14** for single-turn mean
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

The frozen comparison replays all 1,986 LoCoMo and 500 LongMemEval cleaned-S
questions under adaptive, turn, and session segmentation. It compares the
entire returned payload except the top-level elapsed-time field, warms both
arms, and performs four balanced paired timing rounds per query. The protocol
records actual loaded source hashes, fast-path eligibility, raw payloads, all
round timings, and failed-run evidence. Performance claims require complete
hosted receipts; they are not inferred from the code changes.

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

## Attribution

PrecisionMemBench: Jeffrey Flynt / Tenure, public benchmark repository and
MIT-licensed fixtures, pinned above. See the [official submission rules](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/SUBMITTING.md).
LoCoMo and LongMemEval attribution and data terms remain those recorded in the
earlier report and in each hosted artifact's license notice; the project code
license does not relicense benchmark text.
