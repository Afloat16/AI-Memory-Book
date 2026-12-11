# Legal retrieval: bounded boundary alignment rejected

**No candidate is promoted.** Six predeclared source-boundary policies all
score below the existing sections-v2 provider on the original 267-question
development partition. The best candidate reaches **87.5646%**, below v2's
**87.7853%**. The selected official v2 full-suite result remains **86.4071%**;
this experiment provides no replacement full-suite score.

The [plan](plan.json) was written at **2026-12-11 07:49:04 UTC**, before any
candidate development query, with all candidate, runner, test and baseline
source hashes. Its SHA-256 is
`3acc8c0a8a576857ec669d07b3fafa12e26fea6caf54307aceec2da775ad3256`.
No additional policy or parameter was tried after these six outcomes.

## Hypothesis and unchanged constraints

The previous packer returns fixed-width original-source windows centered on
the strongest v2 relevance anchors. The hypothesis was that small shifts to
nearby paragraph or sentence boundaries could reduce clipped legal evidence
while keeping the same ranking and context budget.

The candidate keeps the **same source router, lexical glossary, section
scores, density adjustment, nominal window widths, ranked-anchor order and
packing algorithm**. It
adds only source-text boundary positions. For each window, eligible starts
are the original start and starts/ends aligned to a source boundary, within
at most 32, 64 or 128 tokens and no more than a quarter of that window's width.
The chosen relevance anchor must remain inside the span. The objective
minimizes the sum of both edges' distance to the nearest source boundary;
ties favor less movement and then the earlier start.

A shifted window changes the remaining source gaps, so a later feasible
anchor can differ from the baseline's later anchor. The bound applies to each
chosen window's start relative to its own unshifted start; it is not a claim
that every final span stays within 128 tokens of the baseline result.

The complete **714-document original corpus** remains searchable. Every
returned result is a disjoint contiguous original-source slice, with at most
**five slices** and **4,096 joined `cl100k_base` tokens**. The source text is
unchanged. Query IDs, gold spans, expected answers, categories, filenames and
internal source identifiers never enter boundary selection or ranking. The worker
receives only source text, question text and caller limits.

This family differs from the previously rejected v3 distance/diversity and
passage-count probes. It adds no synonyms, neural model, paid API or
dataset-specific routing.

## Complete development outcomes

All scores are mean question-level marked-character recall from the unchanged
official AMB scorer. They are **development scores**, not new full-suite
leaderboard results.

| Policy | Development recall | Change from v2 | Improved / worse / tied questions |
|---|---:|---:|---:|
| Frozen v2 baseline | **87.7853%** | — | 0 / 0 / 267 |
| Paragraph, max shift 32 | 87.4582% | −0.3271 pp | 3 / 3 / 261 |
| Paragraph, max shift 64 | 87.5065% | −0.2787 pp | 5 / 3 / 259 |
| Paragraph, max shift 128 | 87.5646% | −0.2207 pp | 5 / 3 / 259 |
| Sentence, max shift 32 | 87.1654% | −0.6199 pp | 7 / 22 / 238 |
| Sentence, max shift 64 | 87.0217% | −0.7636 pp | 12 / 24 / 231 |
| Sentence, max shift 128 | 86.0646% | −1.7207 pp | 14 / 33 / 220 |

The best aggregate candidate improves CUAD development recall from 86.9358%
to 87.7846%, but lowers MAUD from 83.2879% to 81.2118%. Its remaining two group
means are unchanged. A local gain does not satisfy the predeclared overall
and per-group selection gate. Sentence alignment also introduces more losses
than gains. All question rows and all group results are retained in
[development/summary.json](development/summary.json) and its seven policy
directories.

The selection rule required a strict increase in development mean with no
decrease in any of its four group means. No candidate passes. In accordance
with the plan, **no candidate was frozen for full evaluation, no selected
candidate ran on the 509 historical-check or 776 complete questions, and no
fresh provider ingestion or new leaderboard submission followed**. The full
gate is implemented in the runner for auditability but was not executed.

## Source and execution verification

All 714 downloaded source texts match the SHA-256 values in the prior official
stored-source receipts. This verifies the current documents, not a new native
store ingestion. The unmodified AMB loader deletes its ZIP after extraction;
therefore no new downloaded-ZIP hash is claimed. The first preparation's final
statistics statement tried to stat that already deleted ZIP and raised an
error after successful data preparation, before any candidate evaluation.
The completed corpus was then verified against every original content hash.

The fresh v2 replay reproduces **all fields of all 267 archived v2 development
rows**, including score, correctness, source route, exact spans, token count
and official reason. A separate zero-shift control matches every original v2
window. The actual imported baseline source is byte-identical to the hashed
repository copy. Seven loaded upstream source/evaluator files remain
byte-identical to pinned AMB commit
`100c6c0725645b2a3199bf972fb0ad42ded1d0bd`.

Five synthetic contract tests pass under Python `-O`, covering exact zero-shift
parity, source coordinates and disjointness, caller limits including tiny
Unicode budgets, bounded movement, empty inputs, invalid policies and query
order independence. These tests ran before development. The
[validation receipt](validation.json) records source identities, runtime
versions and the actual scope of the checks.

The seven-policy development pass took **24.84 seconds** on the shared host.
Its per-policy window timers are diagnostic only: the baseline timer includes
an extra zero-shift control invocation, whereas each candidate has one window
call. They are **not** a speed comparison. This is a source-ranker screen,
with no model inference or newly executed official provider ingestion.

All public questions were exposed in earlier project work. Only the declared
267 development questions selected this experiment, but that does not make
the unused historical-check set an unseen holdout.

## Reproduce the rejected screen

Use the pinned AMB checkout with the previously documented optional-import
patch, the original corpus cache, Python 3.12 and `tiktoken==0.12.0`. The actual
run used the repository checkout at `e62b3014f606049ecd03352148d3f3440e8bfcf8`
plus only these new experimental files.

```sh
export AMB_KNOWLEDGE_CACHE=/absolute/path/to/original-knowledge-cache
export PYTHONPATH=/absolute/path/to/amb/src:/absolute/path/to/AI-Memory-Book
cd /absolute/path/to/AI-Memory-Book/benchmarks/reports/round5-20261211/legalbench-rag
python -O test_boundary_contracts.py
python run_boundary.py --stage development --output /absolute/path/to/new-development
```

The runner refuses an existing output directory, verifies source and partition
hashes before retrieval, verifies all original source documents, and retains
every declared candidate. `plan.json` and all scientific source files are
unchanged after this execution.
