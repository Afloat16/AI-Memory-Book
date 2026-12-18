# Long-term memory benchmarks checked on 18 December 2026

The entry screen requires an open route to a public comparison and six
distinct measured projects. Count projects once per track. Group variants
under one project, remove controls, leave missing cells out and keep
imported references separate from reproduced runs. Published comparison
tables without a rank column supply numeric targets only.

## One submission route across six tasks

[MemTensor/OmniMemEval](https://github.com/MemTensor/OmniMemEval/blob/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7/docs/user_memory/results.md)
has 21 measured backends across its User Memory tracks. The table groups
Zep and Graphiti. The counts below cover Reproduced Results only, with
one row per backend and each dash excluded. Settings differ across rows.

| Task | Measured projects | Highest displayed value | Project |
| --- | ---: | ---: | --- |
| LoCoMo | 20 | 90.97 | Counterparts |
| LongMemEval-S | 18 | 91.20 | Maasv |
| BEAM 100K | 17 | 76.38 | Maasv |
| BEAM 10M | 14 | 65.09 | Maasv |
| PersonaMem v2 | 15 | 40.58 | MemOS |
| HaluMem | 16 | 88.66 | EverOS |

[Contribution rules](https://github.com/MemTensor/OmniMemEval/blob/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7/CONTRIBUTING.md#submitting-benchmark-results)
allow one supported benchmark at a time. They require a reviewable adapter,
the harness pipeline, complete settings, stable evidence, scoring rules,
and item-level records sufficient for recomputation. Alternative answer
models or backend-generated answers require disclosure. The recommended
answer model is GPT-4.1 mini and the recommended judge is GPT-4o mini.
[LongMemEval-S](https://github.com/MemTensor/OmniMemEval/blob/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7/docs/user_memory/benchmark_results/longmemeval.md)
weights all 500 items equally. A sole lead in one complete run would
require at least 457 correct. A public row still needs maintainer review.
This comparison belongs to MemTensor and confers no ranking from the
original authors of each dataset.

## Other routes

- [KaLM LMEB](https://github.com/KaLM-Embedding/LMEB) directs results to
  [MTEB](https://leaderboard.mteb.org/benchmark/LMEB). This covers 22
  retrieval tasks, including [ConvoMem](https://leaderboard.mteb.org/tasks/ConvoMem).
  [Merged results](https://github.com/embeddings-benchmark/results/pull/689)
  show a working public route. MTEB requires
  [model registration and installable dependencies](https://docs.mteb.org/contributing/adding_a_model/)
  before the [results PR](https://docs.mteb.org/contributing/submitting_results/).
  The [existing local experiment](https://github.com/Afloat16/AI-Memory-Book/pull/17)
  covered LoCoMo and SciFact only. Its sparse retriever uses a local
  descriptor and a source dependency absent from PyPI on this check.
  Its NDCG@10 does not measure answer accuracy.
- [WizeMe](https://github.com/zrk222/wizeme-benchmarks/blob/main/CONTRIBUTING.md)
  accepts normalized records. Its [comparison groups](https://github.com/zrk222/wizeme-benchmarks/blob/main/results/comparison-latest.json)
  list at most four systems together on LongMemEval and one on LoCoMo
  after merging the prior gate. [Glasshouse](https://github.com/wontopos/glasshouse)
  advertises submissions with no verified entries in its submissions folder.
- [Agent Memory Leaderboard](https://agentmemories.ai/evaluation) marks
  Cycle 2 materials closed. [BEAM & LIGHT](https://mohammadtavakoli78.github.io/beam-light/),
  [LoCoMo](https://touchstoneai.org/locomo.html),
  [LongMemEval v1](https://github.com/xiaowu0162/LongMemEval),
  [Salesforce ConvoMem](https://huggingface.co/datasets/Salesforce/ConvoMem)
  and [MemoryAgentBench](https://github.com/HUST-AI-HYZ/MemoryAgentBench)
  provide research resources. I found no open public system-ranking
  submission procedure in those specific author pages. Separate third-party
  tracks remain distinct.
