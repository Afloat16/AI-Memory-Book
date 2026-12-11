# General section aliases: frozen December 11 iteration

The optional `ai-memory-book-sections-v2` candidate improves the complete
LegalBench-RAG mini source-ranker replay from **85.8008630% to 86.4070645%**
marked-character recall, a **0.6062015 percentage-point** increase. All 714
original documents remain searchable, every one of the 776 questions is
included, and the unchanged AMB scorer is used. The baseline replay matches
all 776 previously archived official score, correctness and reason fields.

This is initially a **complete ranker replay**, not evidence of a newly
accepted leaderboard position. A fresh invocation of the actual provider
must also complete ingestion and pass the source and store audits below
before these results can replace an upstream submission. The source-ranker
outputs are the frozen parity reference for that run.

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
candidate for fresh provider execution and submission. No parameters changed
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

Only a completed actual-provider replay and accepted maintainer result can
establish a new official submission score or position. A retrieval recall
percentage does not establish answer accuracy.
