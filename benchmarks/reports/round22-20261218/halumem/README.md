# HaluMem-Medium QA · 18 December 2026

The [OmniMemEval harness](https://github.com/MemTensor/OmniMemEval/blob/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7/docs/user_memory/benchmark_results/halumem.md)
counted **2,840 of 3,467 correct (81.92%)**. The highest reproduced
row on that page is EverOS at 88.66%. This is a contributor run on
the public data with a different answer model. The original HaluMem
suite also evaluates extraction and updating. This record covers only
question answering under OmniMemEval, pending independent review.

| Category | Correct | Total | Accuracy |
| --- | ---: | ---: | ---: |
| Basic fact recall | 552 | 746 | 73.99% |
| Memory boundary | 772 | 828 | 93.24% |
| Memory conflict | 638 | 769 | 82.96% |
| Generalization and application | 646 | 746 | 86.60% |
| Multi-hop inference | 154 | 198 | 77.78% |
| Dynamic update | 78 | 180 | 43.33% |

## Provenance

- [AI-Memory-Book checkout](https://github.com/Afloat16/AI-Memory-Book/tree/d225f7adeeb098b22957bdb431046943eae22c82/benchmarks/omni_halu)
  with the [OmniMemEval client](https://github.com/Afloat16/OmniMemEval/tree/3fc4db621d72d8f9aa3e5c9f6c1607d6a7be7450).
  Noncommercial run using IAAR-Shanghai's original HaluMem-Medium file,
  CC BY-NC-ND 4.0. See [source, protocol and commands](PIPELINE.md).
  Local indexing of each of 20 users separately, top-k 200, up to
  14,600 UTF-8 history bytes. The first public user informed retrieval
  development. The 278 repeated prompt occurrences have separate answers
  and judgments. No edits to references, exclusions or model retries.
- [One complete generation and one judgment per row](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50226600614/job/154906501722).
  Standard prompt sent via Responses, gpt-6-luna, medium reasoning,
  8,192 output-token limit. 10,704,053 reader input tokens including
  instructions (mean 3,087.41 per question) and 365,230 output tokens.
  All answers were completed before evaluation. Original judge messages
  using gpt-4o-mini-2024-07-18 at temperature zero, output cap 512.
  Totals were 1,356,848 judge input tokens and 20,802 output tokens.
  All 6,934 request hashes verified. Private archive SHA-256
  `4a87bc86b100a051d050bda07be764d67ea32b395ea3650b5a17cecae18028ce`.
- Run `python -B verify.py audit.json` here to check [decisions and arithmetic](audit.json)
  with the standard library. The unmodified upstream grader and metric
  were separately replayed against the private results. The hashes permit
  consistency checks without sharing raw data.

A [larger retrieval budget](follow/) retained additional evidence
sessions for updates. The follow-up is a source-only diagnostic. Its
outputs did not enter the 3,467 predictions reported above.
