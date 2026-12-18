# HaluMem-Medium QA · 18 December 2026

AI-Memory-Book answered **2,904 of 3,467 questions correctly (83.76%)** in
this contributor run on public data. That is 64 more correct answers than
the [previous run](../../round22-20261218/halumem/), a gain of 1.846 percentage
points. The organizers have not confirmed a ranking for this run. This
evaluation covers the OmniMemEval question-answering task only. HaluMem
also has separate extraction and updating evaluations.

The highest entry in the [OmniMemEval reproduced results](https://github.com/MemTensor/OmniMemEval/blob/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7/docs/user_memory/benchmark_results/halumem.md#reproduced-results)
is EverOS at 88.66%. With 3,467 binary decisions, 3,074 is the only
correct count that rounds to that figure. On that basis, the gap is
**170 correct answers (4.903 percentage points)**. Surpassing it would
require 3,075 correct answers, 171 more than this run. The same page lists
93.04% for EverOS separately as an external reference under potentially
different conditions. Reader models, prompts and context budgets vary
across systems.

## Changes by question

| Category | Earlier correct | Current correct | Accuracy | Gained | Lost | Net | Change (pp) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Basic fact recall | 552 | 578/746 | 77.48% | 60 | 34 | +26 | +3.485 |
| Memory boundary | 772 | 784/828 | 94.69% | 24 | 12 | +12 | +1.449 |
| Memory conflict | 638 | 632/769 | 82.18% | 50 | 56 | −6 | −0.780 |
| Generalization and application | 646 | 645/746 | 86.46% | 44 | 45 | −1 | −0.134 |
| Multi-hop inference | 154 | 162/198 | 81.82% | 16 | 8 | +8 | +4.040 |
| Dynamic update | 78 | 103/180 | 57.22% | 31 | 6 | +25 | +13.889 |
| **Overall** | **2,840** | **2,904/3,467** | **83.76%** | **225** | **161** | **+64** | **+1.846** |

The [paired comparison](comparison-by-question.json) aligns all questions
by index, user group and category. Gained and lost count changes in binary
judgment. The other 3,081 judgments stayed the same. Percentage-point
changes use the exact counts. Dynamic update showed the largest rate
increase. Conflict and generalization both declined. Retrieval, reader
model and instructions changed together, so this comparison cannot
attribute the changes to any single factor.

The [error breakdown](outcomes.json) shows that 442 of the 563 incorrect
answers had a user statement from every identified source session in
context. Another 72 lacked at least one source session. The remaining 49
had no unambiguous source mapping. Session presence alone cannot
distinguish a missing detail from a reasoning error.

## Run details

- The [frozen driver](https://github.com/Afloat16/AI-Memory-Book/tree/6e7f84e2312eee83b6b3e501125c788daba38668/benchmarks/omni_halu)
  indexes each of 20 histories separately. Retrieval uses up to 200 dated
  session groups and 24,600 UTF-8 bytes. The public corpus informed
  development. The [source audit](coverage.json) found at least one user
  statement from every identifiable evidence session on 2,493/2,596
  eligible questions, including 143/174 dynamic updates. This measures
  session coverage. A retrieved session may omit the relevant fact.
- The [run](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50248749153/job/154978683045)
  used the original answer template plus separate fixed instructions with
  gpt-6.1-terra via Responses, high reasoning effort and a 4,800-token
  output cap. Four of 3,471 reader attempts returned no answer and were
  retried unchanged. All 3,467 indices received answers before judging,
  including 278 repeated prompt occurrences. Reader usage was 19,424,066
  input tokens (5,602.56 per question including instructions) and 273,260
  output tokens. The [local estimate](profile.json) excludes API framing.
- The original judge prompt went to gpt-4o-mini-2024-07-18 at temperature
  zero with a 512-token limit. The 3,467 judgments used 1,318,906 input and
  20,802 output tokens. There were no exclusions or manual overrides.
  All 6,934 request hashes were checked. The canonical private result
  array has SHA-256
  `7b6939364d237662915ca395ca1c4da5c00034d954bcd201b7c45e8fb7d9ab7c`.

## Verification

Run these commands here with Python 3.12 and both report directories in
the checkout. They check the [public audit](audit.json) and paired
comparison without network access. See the [pipeline](PIPELINE.md) for
the source license, retrieval, prompt reconstruction and private replay.

```bash
python -B verify.py audit.json
python -B ../compare.py halumem
```
