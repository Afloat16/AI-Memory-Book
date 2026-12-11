# Frozen optional neural dialogue candidate

This candidate was frozen on conversations 0–1 before the current full evaluation. `neural-freeze.json` preserves source/model hashes and all development metrics. The underlying public data was used in earlier project rounds; this is a current-round holdout, not a new private benchmark.

Development Hit@10 is 90.0662%, evidence recall 85.9327%, and all-evidence recall 82.1192%. These remain development scores, separate from the completed full evaluation below.

## Completed hosted evaluation

[Workflow 48510514667](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48510514667) completed three fresh CPU inference runs at source `e2c58e5ff9f330b7cf051ca57124b35c464f25f5`. Each queried all 1,986 inputs; the unchanged MemOS scorer excludes four questions without annotated evidence, leaving 1,982 scoreable questions.

| Configuration | Hit@10 | Evidence recall@10 | All-evidence recall@10 |
|---|---:|---:|---:|
| Frozen lexical dialogue baseline | 82.4924% | 77.2001% | 72.6034% |
| Frozen neural candidate, mean of three runs | **88.0928%** | **82.8773%** | **78.2375%** |

The three neural Hit@10 values agree. Evidence recall ranges from 82.8566% to 82.8877%; all-evidence recall ranges from 78.2038% to 78.2543%. One AMD EPYC 7763 run and two EPYC 9V74 runs produce different ordered lists on 1,107 questions. Hardware-associated differences are observed, without establishing their cause. Exact cross-machine neural ranking determinism is not claimed.

The [hosted receipt audit](hosted-receipt-audit-20261211.json) and [preserved original archives](hosted-receipts-20261211) retain source hashes, complete per-question outputs, independent scoring, regressions and hardware. On the 282 multi-hop questions, all-evidence recall is 26.2411% in every neural run, compared with 22.6950% for the lexical baseline. This remains a substantial retrieval limitation.

To rescore the preserved evidence without downloading a model or rerunning inference:

```bash
python benchmarks/reports/round3-20261210/dialogue-neural/audit_neural_repeats.py \
  benchmarks/reports/round3-20261210/dialogue-neural/hosted-receipts-20261211/neural-repeat-1.zip \
  benchmarks/reports/round3-20261210/dialogue-neural/hosted-receipts-20261211/neural-repeat-2.zip \
  benchmarks/reports/round3-20261210/dialogue-neural/hosted-receipts-20261211/neural-repeat-3.zip \
  --output /absolute/new-neural-audit.json
```

The output path must be new. This verifies archived receipts; it is not a fresh inference run. Full per-question artifacts and reproduction instructions are included in [MemOS submission PR #129](https://github.com/Markgatcha/memos/pull/129). Submission and local score do not establish an accepted leaderboard position. Conversations 2–9 have now been inspected; subsequent iterations must describe them as previously exposed regression material, not a fresh hidden holdout.

## Retrieval and reproduction

Retrieval supplies forty raw utterance candidates, computes local cross-encoder scores for each utterance and its neighboring context, and returns at most ten individual original utterances. It never receives benchmark IDs, answers, evidence labels, or previous QA history.

The frozen model is Apache-2.0 `cross-encoder/ms-marco-MiniLM-L6-v2` revision `233902d25c440f23af6f7d6e94d2946bac0bee0a`, using its quantized ONNX export. Weights are fetched from the immutable revision and verified by SHA-256; they are not committed here. Inference uses CPU only, two threads, 384 tokens, and batches of sixteen. Reader, judge, embeddings, and remote inference APIs are absent.

Run `.github/workflows/dialogue-neural.yml` for three isolated fresh inferences. Each run validates the unchanged MemOS input and scorer, source-coordinate membership and uniqueness, all 1,986 inputs, and independent metrics for the 1,982 scoreable questions.
