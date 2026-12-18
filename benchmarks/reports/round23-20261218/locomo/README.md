# LoCoMo · four-category question answering

AI-Memory-Book answered **1,419 of 1,540 questions correctly (92.14%)**
in a contributor-run evaluation on 18 December 2026. The previous run
scored 1,399/1,540 (90.84%). The gain was **20 questions, or 1.30
percentage points**. The organizers have not confirmed this result or
assigned an official rank.

The [OmniMemEval reproduced-results table](https://github.com/MemTensor/OmniMemEval/blob/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7/docs/user_memory/benchmark_results/locomo.md)
lists Counterparts at 90.97%. Our score is 1.17 percentage points above
that displayed figure. The deployments differ. Our reader used a mean
of 11,060 input tokens per question, compared with 3,868 reported for
Counterparts, and the answer models differ. The same page lists separately
sourced results under other protocols. This comparison applies only to
the reproduced-results table at the linked revision.

## What changed

| Question type | Previous | Current | Accuracy | Newly correct | Newly wrong |
| --- | ---: | ---: | ---: | ---: | ---: |
| Multi-hop | 240/282 | 250/282 | 88.65% | 21 | 11 |
| Temporal | 288/321 | 289/321 | 90.03% | 7 | 6 |
| Open-domain | 66/96 | 72/96 | 75.00% | 8 | 2 |
| Single-hop | 805/841 | 808/841 | 96.08% | 14 | 11 |
| **All questions** | **1,399/1,540** | **1,419/1,540** | **92.14%** | **50** | **30** |

The largest gain by count was in multi-hop questions, with ten more
correct answers. Open-domain accuracy rose the most, by 6.25 percentage
points. Of the [paired judgments](comparison-by-question.json), 1,460
were unchanged. The overall score weights every question equally.

The [previous run](../../round22-20261218/locomo/README.md) used
`gpt-6.1-terra` with a 2,600-token output limit. This run changed the
reader, instructions, output limit and retrieval strategy together.
The new selector links topics across dates and prioritizes the named
speakers' own reports. It kept the 45,000-byte maximum history size.
[Full coverage of annotated turns](paired.json) rose from 1,438 to 1,470
questions, with 43 gains and 11 losses. This diagnostic measures retrieval.
It cannot isolate the effect of retrieval on answer quality. Earlier
results and public annotations informed development, so these figures
describe performance on a known public dataset.

## Protocol and provenance

- [LoCoMo by Maharana et al.](https://github.com/snap-research/locomo/tree/3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376)
  was used for noncommercial research under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).
  We used all ten conversations and every question in categories 1–4.
  OmniMemEval excludes adversarial category 5. We made no manual edits to
  questions, references, generated answers or judge decisions.
- The [frozen system](https://github.com/Afloat16/AI-Memory-Book/tree/b5287e065f9334708859e5a90b115c2da16641e4/benchmarks/omni_locomo)
  used the [OmniMemEval adapter](https://github.com/Afloat16/OmniMemEval/tree/b8385a72132317c63a0a51c0b8c59fb0bfa6805c)
  with local SQLite FTS5 search, top-k 2,000 and no model for memory writing.
  Retrieval used the question and dated dialogue, including speaker names
  and supplied image captions. The reader received no images, reference
  answers, category labels, evidence annotations or prior judgments.
- The reader received the original OmniMemEval message via the Responses
  API and a separate [instruction file](https://github.com/Afloat16/AI-Memory-Book/blob/b5287e065f9334708859e5a90b115c2da16641e4/benchmarks/omni_locomo/reader.txt).
  It used `gpt-6.2-sol` at high reasoning effort with a 4,800-token output
  limit. This differs from the recommended `gpt-4.1-mini-2025-04-14` reader
  and Chat Completions transport.
- Each row received one completed answer, including all repeated prompts.
  There were 1,529 distinct prompt digests. The transport retried 650
  rate-limited reader requests. No question was skipped or selected
  among multiple completed answers.
- After generation, `gpt-4o-mini-2024-07-18` judged each answer once with
  the original judge messages, temperature zero and a 512-token output
  limit. The upstream grading and aggregation code reproduced every
  recorded label and count. The offline check verified all 3,080 completed
  request digests against the private receipt.

| Stage | Completed responses | Input tokens | Output tokens |
| --- | ---: | ---: | ---: |
| Reader | 1,540 | 17,032,980 | 101,080 |
| Judge | 1,540 | 686,093 | 9,240 |

## Verification

Run these commands from this report directory with Python 3.12 and both
rounds of reports available. They check the [public audit](audit.json)
and the paired comparison without contacting a model.

```bash
python -B verify.py
python -B ../compare.py locomo
```

The [reproduction guide](PIPELINE.md) covers the upstream pipeline,
independent queue rebuild, [transcript checks](integrity/README.md) and
private replay. The public audit supports arithmetic and digest checks.
It omits conversations, answers and raw judgments. Model outputs may
vary on a fresh run.

[Execution record](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50248348299/job/154977380802)
· SHA-256 of the decrypted canonical private response archive
`c7bdca71ad7498740fe1ecc8e8c2368660f03d492590924356915a0e76681a65`.
