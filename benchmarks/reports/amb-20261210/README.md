# Agent Memory Benchmark · 10 December 2026

[Second round, updated AMB submissions and LoCoMo](ROUND2.md). The following sections preserve the initial submission and its replication evidence.

[Upstream submission #112](https://github.com/hindsightai/agent-memory-benchmark/pull/112) proposes two complete CPU retrieval runs. [Submission tree](https://github.com/Afloat16/agent-memory-benchmark/tree/3fba26f11451e7f27c9864249523dccaef34c2ac) · [reproduction notes](https://github.com/Afloat16/agent-memory-benchmark/blob/3fba26f11451e7f27c9864249523dccaef34c2ac/AI_MEMORY_BOOK.md). Status at capture was open, with no official placement. [Tenure submission #22](https://github.com/tenurehq/precisionMemBench/pull/22) uses a different revision, adapter and scorer.

## PrecisionMemBench single-turn

All 35 documents, all 77 questions, no reader or judge. The optimization target here was exact compliance with all case assertions. The table links to every run's audit, including non-selected versions.

| Configuration | Strict | Active | Precision (non-null) | Precision (same 43) | Recall (same 43) |
|---|---:|---:|---:|---:|---:|
| [Unfiltered](precisionmembench/ai-memory-book-native/summary.json) | 17/77 | 4/43 | 24.75% (65) | 37.41% | 94.68% |
| [Caller tags with inferred subject and state](precisionmembench/ai-memory-book-tagged/summary.json) | 58/77 | 25/43 | 70.45% (44) | 72.09% | 69.88% |
| [Submitted with heading aliases](precisionmembench/ai-memory-book-subject/summary.json) | **59/77** | **26/43** | **72.73% (44)** | **74.42%** | 72.20% |

The final configuration passed 24/25 structural and 9/9 trivially empty questions. Against unfiltered search, 43 questions changed from fail to pass, 33 stayed the same and one regressed. Returned items fell from 290 to 55. The precision denominator shrinks when results are empty. For this reason the same 43 active questions are also shown. Losing 22.48 percentage points of average recall is a material limitation for any task that needs every fact.

The caller supplies scope tags and a request filter through [AMB's public interface](https://github.com/hindsightai/agent-memory-benchmark/blob/d0c47a0b5d84e06ffe4df0ebba1bee13d04c04b1/src/memory_bench/dataset/precisionmembench.py). The tagged provider derives name and state tags from supplied note text and filters the ranked native prefix without backfill. A second variant recognizes additional short headings. It can promote descriptive words to aliases or miss an implicitly named source. No case IDs, answer fields, corpus vocabulary or query-specific switches enter the provider. Cold or cross-user lookups never fall back to another user's history. The adapter does not change the product default.

[First development check](tagged-development.json) uses one synthetic question with eight filter settings. In the next [16 synthetic title queries](subject-development/result.json), heading aliases raised exact matches from 9 to 16, recovering 7 required hits without extra citations in these examples. The public task format and earlier aggregate scores were known. These external results describe iterative work on public data and cannot establish blind generalization.

## LegalBench-RAG mini

All 714 contracts with neutral filenames, all 776 questions, 194 per group. [Upstream character scorer](https://github.com/hindsightai/agent-memory-benchmark/blob/d0c47a0b5d84e06ffe4df0ebba1bee13d04c04b1/src/memory_bench/dataset/knowledge.py). The metric is mean question-level coverage of annotated characters in the first five hits.

| Configuration | Recall@5 | Precision@5 | Any overlap | Max returned text tokens |
|---|---:|---:|---:|---:|
| [Ordinary knowledge search](legalbench-rag/ai-memory-book-native/summary.json) | 21.42% | 2.84% | 230/776 | 1,197 |
| [Submitted document routing](legalbench-rag/ai-memory-book-routed/summary.json) | **44.82%** | 2.74% | 378/776 | 3,712 |

| Group | Ordinary | Routed |
|---|---:|---:|
| PrivacyQA | 24.21% | 35.58% |
| ContractNLI | 41.97% | 66.77% |
| MAUD | 4.45% | 9.25% |
| CUAD | 15.07% | 67.69% |

There were 281 increases, 436 ties and 59 decreases. The baseline searches across documents. The routed provider uses FTS5 on text with extra weight for the opening section. It prefers capitalized words and numbers, then runs MemoryBook page retrieval in a single selected document. It expands neighboring source windows within the 4,096-token cap. This change combines document selection and larger excerpts, so the gain cannot be attributed to either change alone. In six synthetic field manuals each method found all six requested vault numbers. Only routing returned their associated curator codes in the same window. A wrong document choice prevents all later recovery and the method cannot answer multi-document questions. MAUD remains particularly weak.

Both runs used exact input slices. The upstream text locator reported 21,186 and 33,503 unplaced characters respectively. It strips whitespace and can place identical passages at their first occurrence. The official metric is retained as computed. The source audit separately verifies every returned span against the original document and counts joined text with cl100k_base.

## Verification and replay

All five runs were replayed with [the source auditor](../../audit_amb.py). Each run directory here includes a summary and a gzip JSONL with question IDs, ranks, spans, response digests, metrics and budgets. The auditor checks input hashes, full ordered question sets, project isolation, text, budget, output rendering, original per-question scores and summary fields. The harness skips four blank queries per single-turn run, which accounts for 73 provider receipts per set of 77 results. The 1,783 scored rows refer to 853 distinct questions across repeated configurations. Independent rescoring verifies internal consistency of supplied artifacts. It cannot authenticate the host. The full returned contexts for the submitted variants are in the upstream PR.

Use a fresh directory, Python 3.12, Git, uv, SQLite FTS5 and a C compiler. From the project root with core commit `856775d4e0d7fde81fb7ccc922b9922dff2cdd7f` available locally, run

```bash
bash benchmarks/replay_amb.sh all ../amb-new-run
```

The script uses the submitted AMB code, checks all provider copies byte for byte, loads the frozen core, runs 19 integration contracts, executes all five full runs sequentially and audits each. Use `precisionmembench` or `legalbench-rag` in place of `all` to repeat one track. A separate [workflow](../../../.github/workflows/amb-retrieval.yml) runs the short track on relevant PRs and allows manual full replay. For the small alias development comparison, copy `subject-development` to a fresh directory and run its compare.py with the repository root on PYTHONPATH in the same environment. It writes result.json beside the script.

[Inputs](input-freeze.json) · [tag rules](tagged-freeze.json) · [alias expansion](subject-freeze.json) · [document routing](routed-freeze.json) · [execution](execution.json) · [packages](runtime-packages.json). The registry grew as variants were registered. The original loader, runner, scoring mode and dataset sources stayed byte-identical. A full dependency install exhausted local disk while installing unrelated GPU libraries. The local [import patch](optional-imports.patch) defers Mem0 and Qdrant model imports. Installed retrieval dependencies match the upstream lock. The patch is confined to local reproduction. A disconnected first native LegalBench attempt stopped at 295 responses. All its rows were excluded and a fresh full run replaced it. Runs overlapped on shared hardware and included logging. No speed comparison is warranted.

For scale, the [pinned upstream manifest](https://github.com/hindsightai/agent-memory-benchmark/blob/d0c47a0b5d84e06ffe4df0ebba1bee13d04c04b1/results-manifest.json) records Hindsight at 66/77 and 87.22% neutral-filename recall@5. These are external reference values under different systems and compute budgets. The two submitted runs do not exceed them.
