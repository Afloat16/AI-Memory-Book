# Round 5: frozen development and reviewable evidence — 2026-12-11

**Current state: all three frozen ConvoMem regressions and independent audits
pass.** Every complete trial scores **91.7313% Hit@10 / 90.6977% macro evidence
recall@10 / 89.6641% all-evidence recall@10**. The three primary sample standard
deviations are zero. A separate newly built runtime completes all 525 inputs
with exactly matching ordered results and official quality fields against each
original trial. The complete three-trial candidate is now submitted through the
existing MemOS PR #129 with immutable evidence and a separate score-manifest commit. All predeclared attempts and failures remain
archived. External leaderboard acceptance and first-place rank are not implied.

The previous campaign is preserved in [Round 4](../round4-20261211/README.md).
The repository owner merged its project PR #10 on 11 December at 07:44:43 UTC.
The complete Git tree of merged main `5c9c2fa7` equals the actual development
base `e62b3014`; [the equivalence receipt](base-tree-equivalence.json) records
that check. The previous scientific freezes are unchanged.

## All development directions

| Direction | Fixed experiment | Observed result | Continuation |
|---|---|---|---|
| LoCoMo native anchors | Three policies using 1, 2 or 3 tail anchors; 304 development inputs / 302 scoreable | Every policy lowers all three recall metrics | Reject all three; no full run |
| Legal source boundaries | Six paragraph/sentence alignment policies at 32/64/128-token shifts; 267 development questions | Best 87.5646% is below sections-v2 87.7853%, with a MAUD regression | Reject all six; no full run |
| Exact semantic batch reuse | Fixed 64 MiB / 1,024-entry cache; source-only screen of all 525 inputs | Zero source batches reused | Reject at the unchanged 10% resource gate |
| Complete lexical coverage shortcut | Source-only screen; skip semantic encoding only if original lexical candidates cover every original source | 58 eligible inputs; 4.7311% source windows omittable | Reject at the unchanged 10% resource gate |
| ConvoMem context calibration | Six candidates declared before inference; source-corpus SHA split into 105 development / 420 historical-check inputs | Only context_mix=0.25, protected=5 improves the fixed development gate; all three complete fixed trials then pass | Selected, complete portable parity verified, submitted through existing PR #129 |

Detailed plans, original scores, source pins, complete per-question records and
failed attempts are in [LoCoMo anchors](quality/README.md),
[legal boundaries](legalbench-rag/README.md),
[batch reuse](dialogue/PERFORMANCE-RESULT.md),
[coverage screening](dialogue/COVERAGE-RESULT.md), and
[ConvoMem development](convomem-quality/plan.json).

The two performance experiments execute source-only counting and synthetic
contracts. They are neither model-quality comparisons nor measured speedups.
Their full JSON output is losslessly compressed with original-byte hashes in
[screen-packaging.json](dialogue/screen-packaging.json).

## ConvoMem development signal and full gate

All 525 original source corpora are distinct under the declared complete-
session SHA. Grouping and sorting those source-only hashes selects the fixed
105-question development population: 76 scoreable and 29 empty-gold inputs,
with 4,822 original messages. All six candidates and the unchanged control are
scored from one fresh, original-batch feature pass with the original metric
module. The full original data remain present throughout.

The selected candidate changes only context mixture from 0.75 to 0.25. Dense
candidate count 40, protected baseline count 5, zero fusion weight and zero
neighbor penalty stay fixed. Development Hit@10 is unchanged at 96.0526%;
macro evidence recall increases from 94.7368% to 95.3947%; complete-evidence
recall increases from 93.4211% to 94.7368%. This is **one improved complete
case, zero worse cases and 75 ties**. Four other configurations tie the control
on all primary recalls; the context=1.0 configuration regresses. Ties do not
pass the strict-improvement gate.

This is a small development signal. It is now **ConvoMem-specific parameter
selection**, unlike Round 4's unchanged transfer. Every public question was
already exposed in earlier work. Neither the 420 historical-check questions
nor a complete rerun is an unseen holdout or proof of generalization.

Before full inference, the selected implementation, input/model/metric hashes,
source closure, current native runtime and decision are frozen. A full run
must keep every original question and all 24,696 source messages, including
138 empty-gold inputs, fresh per-question stores and original source-ID maps.
The output cap remains `min(10, max(0, N-1))`. Inference receives only question
text and original speaker/text sessions; annotations stay in the scorer.

The first complete result must not reduce any of Hit@10, macro evidence recall
or all-evidence recall against the preserved Round 4 hybrid, within 1e-12
floating-point tolerance, and must strictly improve at least one. Only then
will exactly two unchanged fresh repeats run. All attempts and all repeats
will remain visible; no best-single-run selection is permitted.

The [independent audit](convomem-quality-independent-audit.json) separately
checks the split, full source/model closure, executable source contracts,
selector replay, original scoring and control agreement with historical ranks.

## Three complete frozen ConvoMem results

The selected candidate was published before full inference at scientific source
`33b2dd402067dbedc42658830634a81fb6a18f99`. Each trial retained all 525 inputs,
387 scoreable questions, 138 empty-gold questions and 24,696 source messages.
All original scopes, source coordinates, message text and strict output caps
passed the original checks. The independent audit recomputed all three full
score objects and the complete aggregate with the unchanged official scorer.

| Complete result | Hit@10 | Macro evidence recall@10 | All-evidence recall@10 |
|---|---:|---:|---:|
| Preserved Round 4 hybrid, three-run mean | 89.6641% | 87.9845% | 86.3049% |
| New fixed candidate, each of three trials | **91.7313%** | **90.6977%** | **89.6641%** |
| Gain against the prior hybrid | **+2.0672 pp** | **+2.7132 pp** | **+3.3592 pp** |
| Previously frozen published reference | 90.9561% | 89.4057% | 87.8553% |
| Difference from that reference snapshot | +0.7752 pp | +1.2920 pp | +1.8088 pp |

These reference comparisons do not establish a current official leaderboard
position. The public reference lacks historical text hashes for five of its
six data files; current input/model/scorer pins and question/gold-ID parity are
verified, but complete historical source-byte identity cannot be established.

All three complete ordered rankings are identical. Against the prior hybrid,
Hit has 8 improved questions, 0 worse and 379 ties; macro and all-evidence have
14 improved questions, **1 worse** and 372 ties. The loss remains visible: one
changing-evidence question falls from both gold sources to one. No category
routing or post-full parameter change was added. Every category's three recall
means is nondecreasing, with gains concentrated in preference and changing
information. Preference all-evidence improves from 63.8554% to 72.2892%;
changing all-evidence improves from 81.8182% to 89.6104%. Implicit connections
remain at 50% complete recall and are an unresolved weakness.

The source-only split's 420 historical-check inputs also improve on all three
primary metrics; they were already exposed in earlier work and remain historical
regression evidence. Actual full output prefixes confirm that the first five
returned IDs and all at-five metrics match the previous hybrid on all 525
questions in each trial. The inference pipeline, models, candidate count and
returned-source budget are unchanged. The new mixture puts more weight on a
message's own relevance when selecting the remaining candidate positions.

Observed durations are **692.129 / 713.444 / 716.068 seconds**. Trials 2 and 3
run concurrently as two fresh processes after trial 1 passes. Their timings are
shared-host observations, not controlled speed comparisons. There is no new
speed claim or added paid API/reader/judge usage.

[Complete frozen results](convomem-quality/FULL-RESULTS.md) ·
[All-three aggregate](convomem-quality/full-regression/summary.json) ·
[Independent final audit](convomem-quality-full-independent-audit.json) ·
[Publication receipt](publication-receipt.json) ·
[Eleven successful source-CI jobs](source-ci.json).

A separately published portable wrapper and newly built private runtime now
complete all 525 inputs in 707.145416 seconds. The fixed validator independently
rehashes the actual installed runtime and confirms exact ordered-list and full
quality-field parity against **each** original trial. The actual native binary
has a different hash from the original binary, while all 32 core source hashes
and five model-file hashes match. The original scientific freeze remains
unchanged. This run is not counted as a fourth frozen trial.

The [complete portable result](convomem-quality/portable-validation/README.md),
[all raw receipts and actual process exits](convomem-quality/portable-validation/run-1/),
and [separate independent audit](convomem-quality-portable-result-audit.json)
record the complete comparison and all retained audit-tool failures. This is a
newly installed environment on the same host; it does not establish cross-host
or unseen-input equivalence, identical internal logits, or a speed advantage.
The [portability notes](convomem-quality/PORTABILITY-NOTES.md) remain the unchanged
pre-execution explanation. Both scientific and portable source commits each
pass all 11 CI jobs; [the portable publication record](portable-source-publication.json)
links the latter exact source run.

## Ordinary-text identity diagnosis

The [read-only diagnosis](identity-diagnosis.md) traces why six existing AMB
stress requests fail explicit subject-resolution filters. Simply treating
arbitrary content as a subject name would conflict with existing negative
cases and scope rules. No adapter behavior, test expectation or score changes
in this round. The native PrecisionMemBench service does not use that AMB
post-filter; this diagnosis cannot be reported as a native benchmark gain.

## Existing submission evidence

The existing MemOS PR #129 exceeded an automated review tool's diff-size
limit. Lossless packaging retains all 399 original artifact files, frozen
sources, original launchers and modes, and all three previously active score
manifests. Its initial reduction was 402 files / 122,748 added lines to
194 files / 24,217 lines. Two follow-up fixes address actual reviewer findings
in prepared replay, read-only checkout handling, executable modes and output-path
protection. The verified repair head is
`612079cba754a4318cc4b4544c3e449471b04a05`, with 195 files / 25,246 added lines.

At that head, all 33 packaging contracts pass; all 399 restored files have their
original hashes and modes, and all six earlier native/transfer ConvoMem reports
recompute exactly. The actual Devin review completes successfully and marks its
remaining reported write-path issue resolved, with no new issue in that review.
CodeRabbit still skips because its 147 counted files exceed its 100-file limit.
No review-tool configuration was changed and no maintainer was pinged. Neither
review completion nor packaging establishes an accepted leaderboard entry.
The [original packaging checkpoint](submission-packaging.json) is preserved;
the [final packaging receipt](submission-packaging-final.json) and
[updated upstream report](https://github.com/Afloat16/memos/blob/612079cba754a4318cc4b4544c3e449471b04a05/benchmarks/leaderboard/artifacts/ai-memory-book-evidence/REPORT.md)
retains the full reconstruction and verification protocol. There is no new
inference in that packaging repair.

## Best verified ConvoMem result submitted

The complete verified three-trial candidate is now submitted through
[existing MemOS PR #129](https://github.com/Markgatcha/memos/pull/129). Publication
uses two separate commits: the [immutable evidence artifact](https://github.com/Afloat16/memos/tree/084c25a980714da2fed705972b2fc4afb54b512a/benchmarks/leaderboard/artifacts/ai-memory-book-convomem-context025)
first, then [only the ConvoMem active score manifest](https://github.com/Afloat16/memos/blob/96e32e1849d6d5c3723cc2aa750e77e90d66d91a/benchmarks/leaderboard/ai-memory-book-convomem-retrieval.json).
The remote complete trees match their reviewed local trees. Updates use
expected-head checks without force. The published manifest SHA-256 is
`970ae942437896773dc568212a3cbc4ba3e99d7c0c1e83a86a4235ba630c9309`.
It reports the mean of all three original trials; the portable run is separate.

The new package reconstructs 160 original evidence files, 2,923,021 bytes, with
original SHA-256 and Git modes. Seven development policies, all three full runs,
the separate portable replay, complete independent audits and failed attempts
remain included. Its actual prepared-mode preflight and 18 package contracts
pass without extra model queries. The measured full replay uses the same pinned
runner and validator; the new cold download/install/inference entrypoint has
not separately been exercised end to end. The earlier 399-file artifact
population and the LoCoMo/LongMemEval active manifests remain preserved.

The [scientific submission checkpoint](convomem-submission-publication.json)
records the actual first publication and readback. At manifest head `96e32e18`,
Devin skips the enlarged diff for its size limit, and CodeRabbit skips 200 files
against its 100-file limit. These are review-size restrictions, not failed
model tests. A separate lossless packaging follow-up is tracked in the existing
PR; read its latest head and review status for the current review outcome.
This historical checkpoint is retained rather than overwritten by later review
results. No review-tool configuration is changed and no maintainer is pinged.

Legal sections-v2, LoCoMo and LongMemEval-S retain their prior best complete
configurations. The prior ConvoMem native and hybrid-transfer trials remain
archived as historical baselines. Submission does not imply maintainer
acceptance or official rank.

## Current organizer sources and comparison conditions

The [read-only organizer checkpoint](official-results-checkpoint.json) records
three current official repository sources. None of the inspected result tables
lists AI-Memory-Book at this checkpoint. A score manifest in our fork and an open
submission PR are not organizer acceptance or an official first-place ranking.

Legal sections-v2 uses **neutral/no-filenames** inputs: the actual source audit
requires generated document-ID filenames, and true contract names are excluded
from searchable text. Its 86.4071% recall remains below the official historical
no-filenames profile at 87.2241%, a 0.8170 percentage-point difference. The same
official AMB manifest also contains a different **filenames** profile at 94.9662%.
Those input conditions must be disclosed separately; 87.2241% is not the maximum
across all organizer profiles. The original neutral-name experimental reports
remain unchanged.

The two current official MemOS source tables disagree on LongMemEval-S
all-evidence@20: the repository document says 96.4%, while the website source
says 97.8%. This is recorded as an unresolved reference discrepancy. The campaign
preserves its exact historical reference and measured configuration; it does not
choose a display value to claim a new official rank. PrecisionMemBench requires
the organizer to run submitted wrappers and publish results; a separate AMB
identity score cannot establish a native PrecisionMemBench ranking.
