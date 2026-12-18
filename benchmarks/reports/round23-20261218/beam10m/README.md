# BEAM 10M · AI-Memory-Book · 18 December 2026

**68.2852% mean nugget score across all 200 questions**, up 7.9786 percentage
points from the [previous run](../../round22-20261218/beam10m/README.md).
The population standard deviation across questions was 36.2184 points.
This is a contributor-run evaluation on public data. The organizer has
not confirmed a rank for this result.

The highest 10M mean in the [pinned OmniMemEval comparison](https://github.com/MemTensor/OmniMemEval/blob/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7/docs/user_memory/benchmark_results/beam.md)
is Maasv's 65.09. The observed difference is +3.20 points. That table
reports 8,656 context tokens for Maasv. Our full reader input averaged
26,540.24 tokens, including instructions. The model, context allocation
and history processing differ across systems. This comparison does not
isolate memory quality or establish a statistically significant lead.

## Paired results

All 200 questions use the original split order. **60 scores increased,
112 stayed equal and 28 decreased.** Each dimension contains 20 questions.
Changes use unrounded means. The prior run remains available in full,
including its original reader settings and recovery history.

| Dimension | Previous % | Current % | Change in points |
| --- | ---: | ---: | ---: |
| Instruction following | 62.50 | 82.50 | +20.00 |
| Temporal reasoning | 51.25 | 68.75 | +17.50 |
| Multi-session reasoning | 24.88 | 39.42 | +14.54 |
| Event ordering | 37.16 | 49.95 | +12.79 |
| Knowledge update | 76.25 | 87.50 | +11.25 |
| Contradiction resolution | 71.25 | 80.63 | +9.38 |
| Preference following | 69.17 | 77.50 | +8.33 |
| Summarization | 63.11 | 64.11 | +1.00 |
| Information extraction | 75.00 | 70.00 | −5.00 |
| Abstention | 72.50 | 62.50 | −10.00 |
| **Overall** | **60.31** | **68.29** | **+7.98** |

Multi-session reasoning and ordering remain the weakest dimensions.
The largest regression is abstention. The reader, its instructions and
the retrieval budget changed together, so the paired comparison measures
the combined effect. Prior public diagnostics informed development. This
split was available to the developers throughout.

## Run configuration

- Both original [BEAM-10M shards by Tavakoli et al.](https://huggingface.co/datasets/Mohammadta/BEAM-10M/tree/9b2096193fe74e2837e4713e483351e19817773c)
  under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)
  yielded 208,696 messages across ten conversations. Local ingestion
  divided the sessions into 921 contiguous date blocks. Each conversation
  used its own store.
- The [frozen source](https://github.com/Afloat16/AI-Memory-Book/tree/b022caefe6962454b7d752210537256a7212168d/benchmarks/omni_beam10)
  retrieves at most 200 blocks and 104,000 UTF-8 history bytes per query,
  up from 38,000 bytes in the previous scored run. Compact arrays retain
  speaker and position and leave space for related mentions and corrections.
  Retrieval receives the current question and its conversation. Reference
  IDs, categories and rubrics stay out of retrieval and answer generation.
- The previous reader was `gpt-6-luna`. The [new run](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50248581603/job/154978160505)
  used `gpt-6.2-sol` with high reasoning and a 12,288-token output cap.
  The upstream user message was unchanged. We added [reader instructions](https://github.com/Afloat16/AI-Memory-Book/blob/b022caefe6962454b7d752210537256a7212168d/benchmarks/omni_beam10/reader.txt)
  through the Responses API. This custom reader differs from a default
  harness run. There were 327 reader attempts, including 127 throttled
  requests and one completed answer per question. All answers were fixed
  before grading. Reader usage was 5,308,048 input and 181,016 output tokens.
- The judge used `gpt-4o-mini-2024-07-18` at temperature zero for one pass,
  with the original prompts and scoring code. There were 399 rubric-item
  calls capped at 512 tokens and 20 ordering calls capped at 1,536. All
  419 returned, with zero parse failures. Judge usage was 356,497 input
  and 22,805 output tokens. Each question has equal weight. Ordinary
  question scores average full, partial or missing credit per item.
  Ordering uses event coverage and Kendall's tau-b. The result is a nugget
  score and permits partial credit.

## Verification

From this report directory, use Python 3.12 and the complete report tree.
These checks need no credentials, downloads or model calls.

```bash
python -B verify.py audit.json
python -B verify.py ../../round22-20261218/beam10m/audit.json
python -B ../compare.py beam10m
```

The [audit](audit.json) contains scores, ordering positions, usage and
hashes. The [paired comparison](comparison-by-question.json) checks aligned
question indices, conversation groups and dimensions. The SHA-256 of
`audit.json` is `05c0c1a9eccdcebfc9d34fced98a2b1f661ec5d5778c761a72f937b06358cf45`.
The private canonical response array has SHA-256
`7cf8de86cf1c2652b676dce642e330725cb08239ecf5be6613a83995d95d3995`.
Public verification checks arithmetic. It cannot independently authenticate
provider responses or resolve whether judgments were correct.

The [pipeline](PIPELINE.md) describes input reconstruction and private
replay. Both reconstruction paths produced identical files. The separate
[retrieval diagnostic](comparison.json) found 445 of 1,307 annotated
source positions, up from 305, with full coverage on 83 of 175 eligible
questions, up from 62. All 200 questions count in QA. More history can
improve position coverage while an excerpt still omits the relevant detail.
See the [stage digests](measured.json) and [generated lexical control](control.json)
for checks that do not involve model grading.
