# Precision selection, score audit, and official placement — 2026-12-09

## Decision

**Keep native recall as the default and as the submitted provider.** The frozen
`lexical-frontier-v1` experiment improves single-turn precision and strict pass
counts, but loses required evidence in two compound questions and one session
turn. It remains an explicitly selected experimental library policy. The
published PrecisionMemBench wrapper has not been replaced with this candidate.

**There is no accepted official rank.** At 2026-12-09 13:23:51 UTC,
[upstream PR #22](https://github.com/tenurehq/precisionMemBench/pull/22) was still
open and the official Hugging Face data contained 13 providers, with no
AI-Memory-Book entry. The original CSV, exact dataset revision, source URLs,
and submission-state receipts are retained in [official-status](official-status/manifest.json).

This report audits an existing completed run. It does not present that run as
a new experiment, modify its public questions, or tune the candidate using its
scores. The original ZIP and all extracted bytes are preserved separately
from the new independent audit.

## Complete frozen comparison

The measured source is `f67f14d3bd510bb901973d57453782a9a63be95b`, from
[run 48247274824, attempt 1](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48247274824).
The official benchmark is pinned to
`61a712a1754e7d27b6dee42da32a2c214b003ece`. The unchanged upstream scorer ran
all 77 single-turn cases and all 12 turns across two sessions for each arm.
Both arms use the Python backend and the same native provider contract.

| Official code metric | Native recall | Optional lexical frontier |
|---|---:|---:|
| Single-turn strict passes | 23 / 77 | **27 / 77** |
| Active retrieval strict passes | 6 / 43 | **9 / 43** |
| Single-turn mean precision | 0.3195, **61** non-null cases | 0.3812, **60** non-null cases |
| Single-turn mean recall | **0.9468**, 43 non-null cases | 0.9391, 43 non-null cases |
| Session strict passes | 0 / 12 | 0 / 12 |
| Session mean precision | 0.1968, 12 non-null turns | 0.2168, 12 non-null turns |
| Session mean recall | **1.0000**, 11 non-null turns | 0.9091, 11 non-null turns |

The four additional single-turn passes comprise three active-retrieval cases
and one trivially-empty case. Structural passes remain 11. The entire suite,
including failed and empty cases, remains in the record.

The precision mean's population changes between arms. The upstream scorer
averages all non-null values; its short README description instead refers to
43 active cases. Use the actual code metric with its actual denominator when
reproducing the official output. The independent audit also reports the fixed
active subset, so a changing non-null population cannot be concealed as a
fixed-population improvement. Neither interpretation authorizes inventing a
leaderboard position.

On the same fixed 43 active cases, mean precision changes from **0.4533 to
0.5319**, and mean recall changes from **0.9468 to 0.9391**. This separately
labeled diagnostic makes the population constant; it is not substituted for
the official scorer's aggregate or used to recalculate historical providers.

### Required evidence lost

| Case / turn | Native recall | Candidate recall |
|---|---:|---:|
| `cap-stress-compound-six-entities` | 1 | 5 / 6 |
| `cap-stress-late-position-entity-at-risk` | 1 | 5 / 6 |
| `session-drift-noise-10-turns-implicit-redis`, turn 5 | 1 | 0 |

These are per-case recall regressions even when a case already failed another
strict assertion. Reporting only strict pass-count changes would miss them.
They are retained as observed limitations, not used to create special cases
in the algorithm or remove questions from the denominator.

| Failed assertion category | Native | Candidate |
|---|---:|---:|
| Single-turn unexpected beliefs | 151 | 124 |
| Single-turn missing beliefs | 4 | 6 |
| Session unexpected beliefs | 66 | 58 |
| Session missing beliefs | 0 | 2 |
| Session explicit noise | 4 | 4 |

These are assertion counts, not additional questions. No previously passing
single-turn case becomes a strict failure, yet two already-failing cases lose
recall. The complete audit retains both kinds of change.

The candidate removes nonempty strict subsets of visible query-term coverage
within a project. Query-word coverage does not imply fact completeness. It
cannot add missing native results, establish fact validity, or resolve
supersession. Temporal and occurrence requests use the original behavior.
The library-level selection retains at least one snippet for a nonempty native
result; it does not establish a calibrated abstention mechanism. The official
harness can further divide those retained records into relevant, pinned, and
question categories, which is separate from library-level abstention.

## What the evidence verifies

- [Original workflow ZIP](original-artifact.zip), SHA-256
  `d88188df2abe31b298a757a1646827bcef3bd7f6e6ffc8ea5fa0446d7e875df6`.
- [Artifact and run receipt](artifact-receipt.json), with exact source, run,
  job, and artifact identities. The expiring hosted artifact is also preserved
  in this repository.
- [Original source freeze](hosted/source-freeze.json),
  [protocol snapshot](hosted/protocol-snapshot.json), and
  [completion matrix](hosted/matrix.json).
- Four complete official reports: [native single](hosted/native/retrieval-report-ai-memory-book.json),
  [candidate single](hosted/precision/retrieval-report-ai-memory-book.json),
  [native session](hosted/native/session-retrieval-report-ai-memory-book.json),
  and [candidate session](hosted/precision/session-retrieval-report-ai-memory-book.json).
- Original TAP logs, service logs, HTTP audits, and
  [artifact hashes](hosted/artifact-manifest.json).
- [Independent score and provenance audit](audit.json), produced by the
  repository's standalone [auditor](../../audit_precision_experiment.py).
- [Local validation receipt](validation.json): 54 policy, transport, and
  independent-audit tests passed, with zero skips. The 14 new audit controls
  reject incorrect scores, missing cases, inconsistent sources, and changed
  artifacts using synthetic inputs.
- [Preservation manifest](preservation-manifest.json), covering the new report,
  audit, official snapshots, and original evidence without rewriting them.

The recorded comparison executes native then candidate once. It is a quality
measurement, with no balanced repeated timing design. The saved latency
fields remain available, but this report makes no acceleration claim from
their differences. The separate [complete-turn implementation experiment](../memory-ranking-20261209/evidence-pack-performance.md)
has its own paired timing protocol and does not measure this selection policy.

The original job's 40 policy and transport tests passed with no skips. A later
commit, `08629ab4cecd5aa58c3093d51afdc14f315bf0bc`, only repaired the independent
complete-turn experiment's source-freeze coverage. The precision experiment's
33 source hashes remain unchanged. Its successful result is reusable when
those hashes match; adding documentation or an independent auditor does not
turn it into a newly measured algorithm.

The earlier [complete-turn run 48247282818](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48247282818)
stopped at its source gate because the new precision module was absent from
the freeze. The replacement freeze added that module and retained all 54
other common-file hashes; the [subsequent contracts and six comparison cells](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48247821196)
all completed successfully. The earlier failure is not erased or described as
a passing algorithm comparison.

## Official placement and version identity

The [status receipt](official-status/leaderboard-status.json) records the exact
official data source used by the Hugging Face Space. Its dataset revision is
`bf1a508a14fd38e4d316ff8932e8b9c4dea2a394`; its 2,217-byte CSV has SHA-256
`93df972b753504ee88ac4bb3bc2c2ee5eee6c4381ff8a4197fb9f0f8dfba1522`.
The live and pinned CSVs matched during this check.

That board retains a July snapshot, while the pinned GitHub README contains
September-corrected rows. Their scores must not be combined. The earlier
native report's numerical position 3/14 is a hypothetical insertion into its
specified historical README table, not an accepted official position. This
report assigns no new rank to either implementation.

The [submission receipt](official-status/upstream-pr-status.json) shows no
maintainer review, result, or recorded check. GitHub's combined `pending`
status has zero underlying status records; it does not prove an evaluation
is running. Maintainer execution and acceptance remain the publication gate.

PR #22 still pins core source
`38c4b88d9efb908f879e18f7a097aa8bbe15e8a9` and calls native `MemoryBook.recall`.
The experimental policy is a different versioned path. Changing this project
branch does not update the submitted provider. The submitted version remains
reproducible with its existing Docker/source/dependency manifests.

## Use and next work

Recheck the preserved original reports without running a provider or making
model calls. Use a separate checkout of the benchmark at its exact pinned
commit; the auditor verifies its original Git blobs:

```bash
python -m benchmarks.audit_precision_experiment \
  --upstream /path/to/precisionMemBench-at-61a712a \
  --evidence benchmarks/reports/precision-recall-20261209/hosted \
  --source-root . \
  --archive benchmarks/reports/precision-recall-20261209/original-artifact.zip \
  --archive-sha256 d88188df2abe31b298a757a1646827bcef3bd7f6e6ffc8ea5fa0446d7e875df6 \
  --output /path/to/new-independent-audit.json
```

The audit checks 33 frozen implementation files, 20 official protocol inputs,
the complete 178 scored case/turn records across both arms, and all recorded
metric denominators. Each provider's service log records 72 additions,
88 searches, and two resets. An audit pass means the saved results agree with
their source and scoring definitions, including their failures.

The official reports do not retain raw session question lists or the
single-turn persona text. Their structural checks can be reconstructed from
the pinned fixtures and adapter rules; they are not newly captured provider
responses. The auditor preserves this limitation and the official session
metric's use of pinned-plus-relevant hits over a relevant-only precision
denominator. It neither silently changes that scorer nor treats its checksum
checks as an external attestation of execution.

For an explicit development comparison on a source checkout, the experimental
library entry point is:

```python
from memory_book import MemoryBook
from memory_book.precision_recall import recall

with MemoryBook("/path/to/your/archive.sqlite3") as book:
    result = recall(book, "your query", project="your-exact-project-id")
```

Inspect `result["precision"]`, source citations, and removed page identities.
This entry point is not a claim that the published v0.13.0 release or the
submitted wrapper contains the candidate. Existing clients continue to use
native recall.

The next retrieval development needs independently authored multi-fact and
session-state cases, with explicit missing-evidence checks. A future candidate
must be frozen before evaluation, retain all failures, and disclose that this
public diagnostic has already been observed. General state validity,
supersession, and useful abstention need their own data contracts and checks;
removing more lexical matches alone does not establish those capabilities.

For other official answer-quality boards, use the [verified route requirements](../../../docs/open-memory-leaderboards-20261209.md).
LongMemEval-V2 still requires its designated reader and judge plus complete
web/enterprise results. GateMem requires its specified judge. No model call,
QA result, or official entry for those routes is claimed here.

## Attribution

PrecisionMemBench is maintained by Tenure / Jeffrey Flynt. The original
benchmark records and fixtures retain their [MIT notice](BENCHMARK-LICENSE.txt).
Official status snapshots retain their source URLs and hashes in
[their manifest](official-status/manifest.json). Source inspection and an
offline audit verify the saved evidence; they do not replace maintainer
evaluation or establish general memory-system superiority.
