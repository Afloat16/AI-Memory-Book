# Round 5: frozen development and reviewable evidence — 2026-12-11

**Current state: one ConvoMem configuration selected on development; complete
525-question regression has not yet run.** This report will retain every
predeclared attempt, including failed candidates. Existing accepted results
are not implied: the three external submission PRs remain subject to their
maintainers' reproduction and acceptance.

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
| ConvoMem context calibration | Six candidates declared before inference; source-corpus SHA split into 105 development / 420 historical-check inputs | Only context_mix=0.25, protected=5 improves the fixed development gate | Freeze for one full run; two further runs only if the full gate passes |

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

## Ordinary-text identity diagnosis

The [read-only diagnosis](identity-diagnosis.md) traces why six existing AMB
stress requests fail explicit subject-resolution filters. Simply treating
arbitrary content as a subject name would conflict with existing negative
cases and scope rules. No adapter behavior, test expectation or score changes
in this round. The native PrecisionMemBench service does not use that AMB
post-filter; this diagnosis cannot be reported as a native benchmark gain.

## Existing submission evidence

The existing MemOS PR #129 exceeded an automated review tool's diff-size
limit. A separate lossless packaging change retains all 399 original artifact
files, all original frozen sources and all three active score manifests. Its
restorer preserves original bytes, modes, launcher arguments and sibling
helpers. Original immutable commits remain available. The packaging is published at
`7562fe0b1289be9b9813520671326e616d0e5856`; its remote tree exactly matches the
reviewed local tree. The full PR falls from 402 files / 122,748 added lines to
194 files / 24,217 lines, a reduction of 80.27% in added text.

At the [recorded live checkpoint](submission-packaging.json), Devin has entered
actual analysis after previously skipping the oversized diff. CodeRabbit
still skips because its 146 counted files exceed a 100-file limit. Neither
status is an approved review or an accepted leaderboard entry. The complete
[packaging report](https://github.com/Afloat16/memos/blob/7562fe0b1289be9b9813520671326e616d0e5856/benchmarks/leaderboard/artifacts/ai-memory-book-evidence/REPORT.md)
records restored hashes/modes, 20 contract controls and all six original
ConvoMem offline score replays. There is no new inference in this change.

No new score manifest has been promoted at this checkpoint. Legal sections-v2,
LoCoMo's three hybrid trials, ConvoMem's three Round 4 transfer trials and
LongMemEval-S's original native trials remain the current complete evidence.
