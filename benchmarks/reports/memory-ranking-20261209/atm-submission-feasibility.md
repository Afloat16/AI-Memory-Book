# ATM-Bench submission feasibility — 2026-12-09

## Decision

**A model-free retrieval measurement is technically feasible, but acceptance of a Recall@10-only submission as a complete ranked leaderboard entry is not established by the public rules.** No ATM submission, retrieval experiment, answer generation, or judging was performed in this investigation. Do not describe editing the leaderboard's data array, or opening a proposed row, as obtaining an official rank.

This is an admission and execution feasibility review. It contains no AI-Memory-Book ATM score and no prediction of its position.

## Pinned primary sources

| Component | Inspected revision | Primary source |
|---|---|---|
| Official benchmark and evaluator | `ef4e5dff1a47ec71213a06e359f02753defa8fb1` (2026-08-13) | [Benchmark repository](https://github.com/JingbiaoMei/ATM-Bench/tree/ef4e5dff1a47ec71213a06e359f02753defa8fb1) |
| Maintainer's leaderboard | `33fa6738888ef855ffed97174b730ea6e92b2266` (2026-12-05) | [Leaderboard source](https://github.com/atmbench/atmbench.github.io/blob/33fa6738888ef855ffed97174b730ea6e92b2266/leaderboard.html), [Hard rows](https://github.com/atmbench/atmbench.github.io/blob/33fa6738888ef855ffed97174b730ea6e92b2266/static/js/atm_hard_rows.js) |
| Public dataset | `78e826dc07e97466b2f54443831ef9a83ab8b27c` (2026-04-10) | [Dataset](https://huggingface.co/datasets/Jingbiao/ATM-Bench/tree/78e826dc07e97466b2f54443831ef9a83ab8b27c), [dataset card](https://huggingface.co/datasets/Jingbiao/ATM-Bench) |

All sources were checked on **2026-12-09**. The leaderboard's displayed update label is older than its current Git commit; use the pinned revision when describing this inspection.

## Submission contract and existing partial rows

The [official submission section](https://atmbench.github.io/leaderboard.html#submit) invites a GitHub PR adding a data row, with reproducible system, harness, model/version, code/commit, logs and applicable token cost; an issue is an alternative. Acceptance remains a maintainer decision. It specifies no strict required-field validation schema and no explicit retrieval-only admission rule.

The source supports `null` for unreported fields. Both Main and Hard designate **QS as the primary ranking metric**; Recall@10 is a separate sortable column. Missing values sink on sorting. A numeric row position produced by this UI is not evidence of a separately governed retrieval-only track.

| Published table at the pinned revision | Data rows inspected | Rows without numeric QS | Rows without Recall@10 |
|---|---:|---:|---:|
| Main | 35 | 0 | 13 |
| Hard | 161 | 0 | 145 |

These are source-data counts, including Oracle/agent rows, not counts of comparable retrieval competitors. Missing Recall or cost fields do not establish acceptance of missing QS.

Additional primary evidence:

- [Merged submission PR #12](https://github.com/atmbench/atmbench.github.io/pull/12) documents a key-free retrieval-only reproduction, but its accepted rows also report answer-model QS and judge provenance. It supports model-free *retrieval measurement*, not a Recall-only admission precedent.
- [Submission issue #13](https://github.com/atmbench/atmbench.github.io/issues/13) explicitly asks whether a retrieval result with an alternate-judge QS can be accepted while standard rejudging is pending. The existence of that request does not constitute approval.
- The live board labels legacy results using a different judge as reference results. Thus neither a universal mandatory-judge rule nor a guaranteed QS-free admission rule should be inferred from the short submission instructions.

**Conservative outcome:** do not pursue a Recall-only row as a confirmed second official ranking route in this round. This is an unresolved admission condition, not an assertion that the maintainers forbid such submissions.

## Model-free evaluator and exact metric

The [official comprehensive retrieval evaluator](https://github.com/JingbiaoMei/ATM-Bench/blob/ef4e5dff1a47ec71213a06e359f02753defa8fb1/memqa/utils/evaluator/evaluate_retrieval/comprehensive_eval.py) imports only Python standard-library modules. It scores saved ranked evidence IDs and does not call an answer model, judge, embedding service, or API.

Its input is a JSON array containing each question's `id`, `gt_evidence_ids`, and ordered `retrieval_ids`. The documented command is:

```bash
python memqa/utils/evaluator/evaluate_retrieval/comprehensive_eval.py \
  --details retrieval_recall_details.json \
  --k-values 1,5,10 \
  --output retrieval_recall_comprehensive_summary.json
```

This command **scores an existing retrieval run**; it does not generate AI-Memory-Book rankings. A separate adapter would still have to ingest only released memory data, query the unchanged memory engine, map returned source references to official evidence IDs, and write every expected question record.

The implementation computes, for each question with gold evidence:

`recall@k = |set(gold IDs) intersect set(first k retrieved IDs)| / |set(gold IDs)|`

It then takes the mean across those questions. This is not the fraction of questions with any hit. The short [metrics overview](https://github.com/JingbiaoMei/ATM-Bench/blob/ef4e5dff1a47ec71213a06e359f02753defa8fb1/docs/metrics.md) contains a conflicting abbreviated description; the [detailed evaluator documentation](https://github.com/JingbiaoMei/ATM-Bench/blob/ef4e5dff1a47ec71213a06e359f02753defa8fb1/memqa/utils/evaluator/README.md), implementation, and accepted submissions use the gold-set fraction.

An eventual controller must independently enforce the exact question IDs and denominators: this evaluator accepts the supplied list and skips empty-gold rows; it does not itself prove full benchmark coverage. Deduplicate returned memory IDs before taking ten distinct sources and retain raw ranked evidence for audit. Do not expose gold IDs or answers to the retrieval adapter.

QS additionally evaluates answers: number questions use deterministic normalized matching, list questions use Jaccard overlap, and open-ended questions use an LLM judge (`gpt-5-mini` is the documented default). A Recall-only measurement cannot supply QS.

## CPU data feasibility

The dataset is public and ungated. Five files were downloaded from the pinned revision, checked against their recorded byte lengths and Git blob/LFS digests, and parsed solely for file shape and record counts. This was completed before the instruction to stop further ATM downloads. No raw photos/videos, embeddings, new captions, retrieval runs, or scores were generated.

| Input | Parsed records | Exact bytes |
|---|---:|---:|
| `data/processed_memory/image_batch_results.json` | 3,759 | 27,531,919 |
| `data/processed_memory/video_batch_results.json` | 533 | 1,742,096 |
| `data/raw_memory/email/emails.json` | 6,742 | 5,037,231 |
| `data/atm-bench/atm-bench.json` | 1,013 | 319,224 |
| `data/atm-bench/atm-bench-hard.json` | 31 | 21,342 |
| **Total input bytes** | **11,034 memory records; two QA files** | **34,651,812** |

Primary file listings: [processed SGM](https://huggingface.co/datasets/Jingbiao/ATM-Bench/tree/78e826dc07e97466b2f54443831ef9a83ab8b27c/data/processed_memory), [emails](https://huggingface.co/datasets/Jingbiao/ATM-Bench/tree/78e826dc07e97466b2f54443831ef9a83ab8b27c/data/raw_memory/email), [QA](https://huggingface.co/datasets/Jingbiao/ATM-Bench/tree/78e826dc07e97466b2f54443831ef9a83ab8b27c/data/atm-bench).

The released SGM contains model-generated captions/OCR and related metadata. Reusing it avoids *new* visual-model calls; it must not be described as a benchmark with no upstream model-generated input. A lexical implementation can consume these texts on CPU with no new model/API calls. The scale is one 11,034-record corpus and 1,013 Main queries plus a separate 31-question Hard evaluation. No index size, peak memory, throughput or execution-time guarantee was measured here. The download-and-parse durations are not retrieval benchmarks.

The [dataset license is CC BY-NC 4.0](https://huggingface.co/datasets/Jingbiao/ATM-Bench); the [benchmark code is MIT](https://github.com/JingbiaoMei/ATM-Bench/blob/ef4e5dff1a47ec71213a06e359f02753defa8fb1/LICENSE). Attribute the dataset and preserve its noncommercial condition in any reproduction package. No raw dataset content should be republished as if it were project-owned code.

Local read-only investigation receipts and downloaded primary sources are under `.artifacts/atm-feasibility-20261209/`; they are not submitted leaderboard evidence. No upstream messages, issues, or PRs were sent for ATM-Bench.
