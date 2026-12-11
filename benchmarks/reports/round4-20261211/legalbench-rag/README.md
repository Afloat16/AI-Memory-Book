# General section aliases: frozen December 11 iteration

The optional `ai-memory-book-sections-v2` provider improves complete
LegalBench-RAG mini marked-character recall from **85.8008630% to
86.4070645%**, a **0.6062015 percentage-point** increase. A fresh hosted
invocation of the actual provider through the unchanged AMB CLI completed
native ingestion of all 714 original documents and all 776 questions. Its
scores, source routes and excerpt spans exactly match the previously frozen
complete source-ranker replay. Both response/source and persisted-store
audits passed.

The complete baseline ranker replay also matches all 776 previously archived
official score, correctness and reason fields. These are now verified
actual-provider results, with the original ranker replay retained as their
frozen parity reference. Upstream maintainer acceptance and a leaderboard
position remain separate; no first-place result is established here.

## What changed

The candidate adds only three small, public concept groups to the existing
lexical expansion: retention and recording; ordinary business and operations;
and auditing and inspection. These bridge ordinary wording differences such
as an audit question referring to a source that describes examination rights.
Direct query matches keep their larger original weight. Source routing,
section extraction, all numeric scoring weights, definition matching and
exact-source window packing retain the previous policy.

The optional provider reads the question and stored source content. It does
not use source identifiers, filenames, dataset groups, expected answers or
gold spans for retrieval. It returns at most five disjoint contiguous slices,
with at most 4,096 `cl100k_base` tokens in their joined content, and records
their actual source coordinates. The existing provider is unchanged.

## Selection and results

The prior 267-question development partition was the only selection data in
this iteration. An expanded-heading candidate decreased its score and was
rejected. A definition-phrase change had no measured incremental benefit and
was removed after an ablation. The simpler alias-only candidate was then
frozen in `freeze.json` before the complete 776-question replay. Every screen,
the ablation, their source snapshots and the archived-ablation reproduction
remain in `development-history.json`; unsuccessful attempts are retained.

| Partition | Questions | Sections v1 | Alias candidate | Difference |
|---|---:|---:|---:|---:|
| Development | 267 | 87.1043% | 87.7853% | +0.6810 pp |
| Historical check | 509 | 85.1171% | 85.6841% | +0.5670 pp |
| Complete mini suite | 776 | 85.8009% | 86.4071% | +0.6062 pp |

| Complete-suite group | Questions | Sections v1 | Alias candidate |
|---|---:|---:|---:|
| PrivacyQA | 194 | 88.8652% | 88.8872% |
| ContractNLI | 194 | 89.1753% | 89.1753% |
| MAUD | 194 | 79.8221% | 81.7095% |
| CUAD | 194 | 85.3409% | 85.8564% |

The paired full result has nine improvements, three losses and 764 ties. The
509-question check has four improvements, one loss and 504 ties. Losses remain
in the report. This is a small aggregate improvement, without a claim of
statistical significance. These public check questions were exposed in
earlier project work; they are not a fresh hidden holdout. No retrieval
parameters changed after this iteration's freeze or check access.

Five new synthetic integration contracts cover alias matching, exact returned
source coordinates, scope and external-identifier isolation, zero and tiny
Unicode budgets, reset of the stored-source cache, and query-history
independence. They all passed. The original six section-provider contracts
remain separate compatibility checks.

## Completed actual-provider verification

[GitHub Actions run 48710633761](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48710633761)
completed successfully on 2026-12-11 at 04:10 UTC (12:10 Asia/Shanghai).
The workflow used a fresh output/store directory, ingested the original
corpus, invoked the actual v2 provider through the unchanged official CLI,
and retained the result, retrieval receipts, source audits, complete original
document receipts and package versions in [hosted-v2/](hosted-v2/).

| Execution identity | Value |
|---|---|
| Evaluation source commit | `e2c67181250f302601c2b2b453bfcbbd6f81a41b` |
| Native core commit | `856775d4e0d7fde81fb7ccc922b9922dff2cdd7f` |
| AMB commit and unchanged scorer | `100c6c0725645b2a3199bf972fb0ad42ded1d0bd` |
| Actions artifact | `16486666220`, `sections-v2-48710633761`, 3,838,745 bytes |
| Artifact ZIP SHA-256 | `84d1ec5cae8a442bf40689a602ea37ebed4e53f97790dce1da8cf651a2927de1` |
| Runtime | Python 3.12.16; Linux x86_64 Azure runner; native text backend |

The download's byte length and SHA-256 matched the GitHub artifact metadata
before extraction. An independent check verified all eight file hashes in
[execution.json](hosted-v2/execution.json), both decompressed receipt/result
hashes, and exact score/correctness/reason/source-route/span parity for every
question. The 714-document content receipt is byte-identical to the archived
original receipt, with SHA-256
`4114dad7fdedff203766fa28427d29a618afb25ead9082a9895aa3480f650732`.
The original native sessions and directory contents both match their source
documents. [verification.json](hosted-v2/verification.json) records these
checks and distinguishes the downloaded ZIP verification from the independent
extracted-file checks.

Normal and optimized source audits produced identical reports. The recorded
12 audit contracts also passed under `python -OO`: one complete control and
11 deliberately altered receipt/result copies, all rejected as intended.
The original artifacts remained unchanged. These checks cover headline
metrics, query/gold identity, answer/context rendering, official scores,
caller scope, retrieval limits, source text, span types and missing receipts.
No additional full retrieval run was needed for this download verification.

| Actual-provider result or cost | Recorded value |
|---|---:|
| Mean marked-character recall (`recall@5`) | **0.8640706447935782** |
| Complete queries / original documents ingested | 776 / 714 |
| Official `correct` flags | 703 |
| Native ingestion time | 44.0858 seconds |
| Mean retrieval time | 58.4 ms |
| Mean rendered context size | 3,434.5 tokens |
| Maximum joined source-excerpt size | 4,096 tokens |
| Inference API calls | 0 |

The headline score is the mean of per-question marked-character recall;
it is not `703 / 776`. The official rendered context includes presentation
headers, so its maximum is 4,172 tokens while the joined source excerpts
remain within their 4,096-token budget. Timing is from this recorded hosted
execution, not a same-machine latency comparison with the earlier baseline.
The full package snapshot is preserved in [packages.txt](hosted-v2/packages.txt).

The earlier [workflow attempt 48710065644](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48710065644)
at source `47b08f6a` failed workflow validation because of an invalid job
environment expression before benchmark execution. That configuration was
corrected; the failure remains visible and is not a rejected retrieval score.
Earlier frozen development/replay JSON files retain their original
"ingestion pending" wording as historical snapshots; the completed actual
execution is documented by the separate hosted receipts above.

## Reproduction

### Follow-up allocation experiment: v3 rejected

After freezing v2, six bounded architecture probes were evaluated on the
same development partition: source-distance penalties of 0.15 and 0.35,
query-facet novelty penalties of 0.20 and 0.40, and passage-count fractions
of 0.80 and 0.60, which produce fewer wider excerpts within the same budget.
No additional synonym groups or dataset-specific query cases were added.

The 0.15 distance penalty was best on development at 88.3329%, with all four
development group means at least as high as v2. It preserves the first
excerpt, then discounts neighboring subsequent candidates by at most 15%.
The separately packaged v3 matched the selected probe on every development
row, retained the same first excerpt as v2 on all 267 questions, passed five
source contracts and was frozen in `v3-freeze.json` before its single complete
historical check.

V3 then scored **86.3803%** on the complete suite, below v2's **86.4071%**.
Its 509-question historical-check score also fell below v2. It therefore
**failed its predeclared promotion rule and was rejected**. V2 remains the
selected provider, with its completed hosted execution reported above.
No parameters changed
after this result, and no additional configurations were tried. The v3 source,
freeze, all six probe outputs and the complete paired regressions are retained
in `packing-probe-history.json`, `v3-full/` and `v3-paired.json`; v3 is not a
default or promoted replacement.

### Execute the selected v2

Use the exact AMB revision in `freeze.json`, the recorded retrieval dependency
constraints in `../../amb-20261210/`, the recorded optional-import patch, and
the original 714-document corpus. `freeze.json` records the downloaded archive
hash and a digest over all neutral source IDs and exact original contents.
The corpus itself is not copied into this report.

From the AI-Memory-Book repository with the AMB package available on
`PYTHONPATH`, replay the ranker in a new output directory:

```bash
python benchmarks/reports/round4-20261211/legalbench-rag/develop.py \
  --module benchmarks.amb_sections_v2_provider --partition all \
  --output /path/to/fresh-ranker-output
```

For an actual fresh provider run, set `AI_MEMORY_BOOK_REPO` to the checked-out
core source, `MEMORY_BOOK_TEXT_BACKEND=native`, `AMB_KNOWLEDGE_CACHE` to the
canonical dataset cache, and include both the AMB `src` and AI-Memory-Book
repository on `PYTHONPATH`. Run from the AMB checkout:

```bash
python "$CORE_REPO/benchmarks/reports/round4-20261211/legalbench-rag/run_official.py" \
  run --dataset legalbench-rag --split mini \
  --memory ai-memory-book-sections-v2 --name ai-memory-book-sections-v2
```

`run_official.py` registers only the candidate and then invokes the unmodified
AMB CLI. It does not replace a dataset loader, evaluator, scorer or result
renderer. Use a fresh output/store directory and sufficient disk space; the
prior full source-store replay required at least 1,200 MiB free before starting.

Pass its actual receipt stream and standard result file to `audit_official.py`:

```bash
python "$CORE_REPO/benchmarks/reports/round4-20261211/legalbench-rag/audit_official.py" \
  outputs/legalbench-rag/ai-memory-book-sections-v2/_store/mini/all/ai-memory-book-retrieval.jsonl \
  outputs/legalbench-rag/ai-memory-book-sections-v2/retrieval/mini.json
```

Also verify every stored native session against the original document through
the existing `round3-20261210/legalbench-rag/portable_audit_store.py`. A claimed
ingestion count in result metadata alone is not a source-store audit.

## Evidence files

- `freeze.json`: candidate, test, runner, dataset and partition identities,
  written before this iteration's complete replay.
- `baseline-development/`: exact parity with all prior 267 development rows.
- `development-history.json`: all selection screens and their source snapshots.
- `baseline-full/` and `candidate-full/`: all 776 per-question ranker results.
- `paired.json` and `paired.jsonl.gz`: all deltas, including regressions.
- `run_official.py` and `audit_official.py`: actual-provider execution and audit.
- `hosted-v2/`: completed fresh actual-provider result, source/store audits,
  integrity verification, original document receipts and execution identity.

The completed actual-provider replay establishes this reproducible submission
result. Upstream acceptance and an official leaderboard position still require
maintainer review. A retrieval recall percentage does not establish answer
accuracy.
