# PrecisionMemBench: independent local audit, 2026-12-09

**The local run completed every official case: 77 single-turn records and
12 scored session turns. It achieved 23/77 single-turn passes, including 6/43
active retrieval passes, and 0/12 session-turn passes. No official leaderboard
rank has been assigned to this result.**

As a purely numerical insertion into the current upstream README's 13 provider
rows, the local result would occupy **position 3 of 14** for mean precision,
active retrieval passes, and total single-turn passes. This is a comparison of
published values with a local run, not a maintainer-accepted entry or a matched
rerun of all systems. The session result remains zero.

The machine-readable [audit](precisionmem-local-audit.json) contains exact case
IDs, artifact hashes, metric denominators, per-source checks, all 13 baseline
rows and their provenance, and the complete inclusion/exclusion rules. This
review read existing artifacts; it did not change the retrieval algorithm or
run the benchmark again.

## Audited result and denominators

| Measurement | Local result | Exact denominator and interpretation |
|---|---:|---|
| Single-turn cases executed | 77/77 | Every fixture case ID appears exactly once, in fixture order. |
| Single-turn strict passes | 23/77 = 29.87% | All asserted requirements must pass; this is not answer accuracy. |
| Active retrieval passes | 6/43 = 13.95% | Query-dependent cases with a nonempty expected relevant-belief set. |
| Other single-turn passes | 11 structural + 6 trivially empty | These contribute to 23 total passes but do not establish active retrieval success. |
| Mean retrieval precision | 0.3195 | Mean of **61 non-null per-case precision values**; 16 cases are null. |
| Mean retrieval recall | 0.9468 | Mean of **43 non-null per-case recall values**; 34 cases are null. |
| Session cases / turns executed | 2 cases / 12 turns | The two fixture cases contain **11 and 1 turns**, despite one case ID mentioning ten turns. |
| Session strict passes | 0/12 | Both AVA session tests completed and failed their accumulated semantic assertions. |
| Session mean precision | 0.1968 | Mean over 12 non-null turn values. |
| Session mean recall | 1.0000 | Mean over **11** non-null turn values; one turn has no positive gold denominator. |
| Session mean drift score | 0.8032 | The official implementation defines this as one minus precision, with zero for null precision. |

All single-turn precision/recall values and all session precision/recall/drift
values were independently reconstructed from the official fixture expectations
and the reported belief IDs. There were **zero discrepancies**. The aggregate
means and the active/structural/trivial pass breakdown also match the reports.

The upstream README describes precision and recall as averages over 43 active
cases, but its [report builder](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/src/utils/buildRetrievalReport.ts)
actually averages each metric's non-null values separately. Its
[single-turn scorer](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/src/retrieval.external.eval.test.ts) can assign
precision zero to an empty-gold case that returns extra beliefs, while recall
is null. Consequently, precision denominators vary across providers. This
report follows the executable scorer and exposes both denominators; it does
not relabel an active-only average as the official mean.

## Static comparison with the current README

The comparison snapshot is upstream commit
[`61a712a1754e7d27b6dee42da32a2c214b003ece`](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/README.md),
whose current results describe the September corrected-adapter runs. Values
below come from the accompanying raw baseline JSON, avoiding rounding to two
decimal places in the README. Parentheses give the non-null metric count.
Rows are ordered by mean precision; ties should not be interpreted as distinct
rank positions.

| Provider / result source | Active passes | Total single-turn passes | Mean precision (n) | Mean recall (n) | Session passes |
|---|---:|---:|---:|---:|---:|
| [tenure](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/test-results/baseline/retrieval-report-tenure.json) | 43/43 | 77/77 | 1.0000 (43) | 1.0000 (43) | 12/12 |
| [open-knowledge-format](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/test-results/baseline/retrieval-report-open-knowledge-format.json) | 18/43 | 36/77 | 0.4685 (59) | 0.9147 (43) | 2/12 |
| **AI-Memory-Book (local, unverified)** | 6/43 | 23/77 | 0.3195 (61) | 0.9468 (43) | 0/12 |
| [atomicmemory](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/test-results/baseline/retrieval-report-atomicmemory.json) | 5/43 | 16/77 | 0.2269 (67) | 0.5421 (43) | 0/12 |
| [supermemory](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/test-results/baseline/retrieval-report-supermemory.json) | 2/43 | 15/77 | 0.1800 (65) | 0.8223 (43) | 1/12 |
| [yourmemory](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/test-results/baseline/retrieval-report-yourmemory.json) | 0/43 | 21/77 | 0.1690 (57) | 0.8782 (43) | 0/12 |
| [vector](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/test-results/baseline/retrieval-report-vector.json) | 0/43 | 11/77 | 0.0876 (67) | 1.0000 (43) | 0/12 |
| [gbrain](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/test-results/baseline/retrieval-report-gbrain.json) | 0/43 | 11/77 | 0.0663 (67) | 1.0000 (43) | 0/12 |
| [hindsight](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/test-results/baseline/retrieval-report-hindsight.json) | 0/43 | 11/77 | 0.0663 (67) | 1.0000 (43) | 0/12 |
| [zep](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/test-results/baseline/retrieval-report-zep.json) | 0/43 | 9/77 | 0.0616 (69) | 0.6606 (43) | 0/12 |
| [agentmemory](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/test-results/baseline/retrieval-report-agentmemory.json) | 0/43 | 9/77 | 0.0552 (69) | 0.9884 (43) | 0/12 |
| [cognee](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/test-results/baseline/retrieval-report-cognee.json) | 0/43 | 9/77 | 0.0552 (69) | 0.9767 (43) | 0/12 |
| [mem0](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/test-results/baseline/retrieval-report-mem0.json) | 0/43 | 9/77 | 0.0552 (69) | 0.9884 (43) | 0/12 |
| [a-mem](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/test-results/baseline/retrieval-report-a-mem.json) | 0/43 | 7/77 | 0.0544 (70) | 0.9884 (43) | 0/12 |

| Metric used for insertion | Numerical position after adding the local row | Interpretation |
|---|---|---|
| Mean single-turn precision | 3/14 | Tenure and Open Knowledge Format have larger published values. |
| Active retrieval passes | 3/14 | 6 exceeds the next published value, 5; it remains far below 18 and 43. |
| Total single-turn passes | 3/14 | 23 is below 36 and 77. |
| Mean single-turn recall | 9/14 | Eight existing rows have larger values; precision and recall rank differently. |
| Session strict passes | Eleven-way tie at zero | Three published rows have nonzero scores. Under competition ranking the tie begins at position 4 and occupies positions 4–14. |

**No provider from the current 13-row README table was excluded.** Tenure,
Open Knowledge Format, and the vector baseline remain included even though
their implementations and access patterns differ from the local wrapper.

The following records are excluded from this particular comparison:

| Excluded source | Reason |
|---|---|
| The older Hugging Face results snapshot | Its dataset revision `bf1a508a14fd38e4d316ff8932e8b9c4dea2a394` was generated on 2026-07-28, before the corrected September table. |
| `test-results/baseline/original/` | The upstream repository explicitly archives these earlier runs as superseded. |
| The three embedding-invariance rows | They are separate configurations of the vector baseline, not three additional memory-system providers. |
| Other systems or self-reported runs absent from the chosen upstream table | They have no row in this snapshot. Their absence does not establish that AI-Memory-Book outperforms them. |
| Cross-provider latency ranking | Hardware, network, caches, model settings, and repeated-run conditions are not matched. |

The [public Hugging Face dataset card](https://huggingface.co/datasets/tenurehq/precisionmembench)
still shows, for example, gbrain at 5 active / 34 total passes and supermemory
at 4 / 21. The current GitHub table has 0 / 11 and 2 / 15 respectively.
The [Space application](https://huggingface.co/spaces/tenurehq/precisionmembench/blob/8e4deeceb828c16fca6bca784c945c5bf07c1bfa/app.py)
loads the Hugging Face CSV and defaults to sorting by mean precision. These
two publication snapshots must not be combined into one alleged current rank.

## Why this is a complete scored run despite exit code 1

Both official commands returned exit code 1 because their assertions failed.
The final single-turn log ends with **54 tests failed**; 23 other cases passed.
The final session log ends with **2 tests failed**, one for each fully executed
session case. The raw session report contains all 12 turn records.

The final logs contain no hook-failure, failed-fetch, connection-refusal,
timeout, uncaught-exception, or type-error markers checked by this audit.
Every failed record has semantic failure messages; pass flags agree with
whether those message lists are empty. Report hashes exactly match
`execution.json`.

| Final report | Semantic failure messages | Missing or duplicate records |
|---|---|---|
| Single-turn | 151 unexpected-belief messages and 4 missing-belief messages, across 54 failed cases | None |
| Session | 66 unexpected-belief messages and 4 explicit noise violations, across 12 failed turns | None |

The four missing-belief messages occur in three single-turn cases: two missing
beliefs in the capacity-stress case and one in each of two fuzzy-match cases.
Most failures concern returning additional beliefs. Session recall of 1.0
does not rescue those strict failures: every session turn still contains
unacceptable extra content under the official assertions.

Earlier startup, temporary-directory, test-path, and isolated-server failures
remain preserved separately. The isolated-server failed reports contain
**zero** records, and their logs show before-hook fetch failures. They are
not counted as benchmark scores. The complete final reports, their hashes,
and all earlier failure receipts are identified separately in the audit.

## Source and configuration integrity

The official fixtures, both evaluation suites, adapter files, report builder,
provenance helper, package lock, README, and submission rules match their
committed bytes at `61a712a1754e7d27b6dee42da32a2c214b003ece`.
The only tracked modification in the upstream checkout is an additional
`ai-memory-book` entry in `providers.config.json`; existing provider entries
are unchanged. Its values match the pre-run freeze: canonical-name/alias
serialization, zero seed delay, no update support, no multi-scope extension,
and no extra wait after seeding.

Both suites ingested exactly the 35 official seed belief IDs, including the
secondary-user and superseded-belief fixtures. The wrapper uses the ordinary
MemoryBook API, preserves original belief IDs through a mapping, and does not
import benchmark fixtures or scorer labels. This run uses the native MemoryBook
recall policy with the Python text backend; it does not use either complete-turn
evidence packer. The recorded model-call count is zero.

The freeze was created at `2026-12-09T03:39:03Z`. It names core
commit `38c4b88d9efb908f879e18f7a097aa8bbe15e8a9`, but that commit alone is
not the complete executed source tree: the new transport adapter and optional
fast packer were not yet present in that commit. Their file hashes are included
in the original freeze. The optional packer is not used by this PMB path.

At audit time, all eight files in the wrapper/native recall dependency set
match their frozen SHA-256 values. The sole later difference among the
32 frozen source files is `src/memory_book/aml.py`, changed for a separate AML
integration after this run. The PMB native path does not import it. The original
freeze is retained unchanged rather than rewritten to describe later work.

Local retrieval p50 was 9.34 ms for single-turn cases and 31.15 ms for session
turns. These are observations from this one local HTTP-harness run, not
controlled speed comparisons with the published providers.

## Limits of the published baseline comparison

All 13 baseline reports cover the same 77 case IDs and 12 session-turn IDs.
That supports an explicit comparison of the table values, but does not prove
that every provider executed the same bytes under the same conditions:

- Nine providers record benchmark commit `85b48d5...` with
  `workingTreeClean: false`. Supermemory records `2209e60...` with the same
  dirty-tree flag. The actual uncommitted trees are not captured in those
  provenance records.
- The [committed change from the common earlier revision](https://github.com/tenurehq/precisionMemBench/compare/85b48d5fd1b38babc7fe922f3beb0308cf3aa6cb...61a712a1754e7d27b6dee42da32a2c214b003ece)
  includes adapter and evaluator changes. The authors describe the published
  rows as corrected reruns, but the commit fields alone cannot establish
  byte-for-byte equivalence with this local evaluation.
- Tenure's report supplies an evaluation date without a benchmark commit and
  uses its own internal evaluation entry point. One shared case has a different
  category label in that report; its ID and score are retained.
- Open Knowledge Format and the vector baseline have no run-provenance object
  in these reports. The README describes OKF as model-guided access to a file
  bundle. Neither row is removed to improve the local numerical placement.

The full benchmark has 35 fixed seed beliefs and 89 scored assertions. It is
a small public diagnostic, and the measured local result is still far below
the leading complete-pass result. The priority exposed by these artifacts is
better selective retrieval and session-noise handling while preserving useful
recall. Future changes should be developed on separate cases and frozen before
evaluation; tuning on this now-inspected diagnostic must not be presented as
new independent holdout validation.

The earlier 50.97% LoCoMo and 31.76% LongMemEval source-unit recall diagnostics
measure a different task and are not used anywhere in the placement calculation.
Only a maintainer-run evaluation and published entry can establish an official
PrecisionMemBench rank.
