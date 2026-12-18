# BEAM 100K · 18 December 2026

**75.9016 ± 30.5485** points across 400 questions from 20 conversations.
The deviation describes the distribution of individual nugget scores.
The [published comparison](https://github.com/MemTensor/OmniMemEval/blob/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7/docs/user_memory/benchmark_results/beam.md)
lists Maasv at 76.38. This is a contributor run with a different reader
and context budget. Selection used the public split during development.
The organizer has not reviewed the score.

## Reproduction record

- [AI-Memory-Book with the paired selector](https://github.com/Afloat16/AI-Memory-Book/tree/2280a46bff680ba4fab9ff72e0de2c82dcff2d09/benchmarks/omni_beam)
  and [OmniMemEval adapter](https://github.com/Afloat16/OmniMemEval/tree/1653dd4f612c60cf2db16f34e8f37cd162c50810).
  The CPU-only index uses all 90 sessions, top-k 200 and a 58,000-byte
  context limit. Paired dialogue raised [full source coverage](../beam-retrieval/)
  from 245 to 289 of 355 questions with marked sources. Fifty improved
  and six lost full coverage. These annotations were excluded from search.
- [Execution record](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50224359597/job/154899192216).
  Unmodified upstream answer prompt sent to gpt-6.1-terra via Responses
  with high reasoning and at most 2,600 output tokens. 400 requests,
  5,341,361 input tokens (mean 13,353.40 including instructions) and
  270,234 output tokens. The answer set was fixed before grading.
- A single grading pass with the original judge prompts and
  gpt-4o-mini-2024-07-18, temperature zero. 838 rubric checks and
  40 event ordering checks, with output limits of 512 and 1,536.
  654,616 input and 42,184 output tokens. No failed calls, replacements,
  retries or parse failures. All 1,278 request hashes matched.
  The private result file has SHA-256
  `daf70f046b79431fecaca0fb9a12efca9ba50f343b5978a0158bf4665266ffc7`.

## Verification

Run `python -B verify.py audit.json` here to recompute the public
[per-question report](audit.json). Event ordering (58.97) was the weakest
of the ten dimensions. [Pipeline and attribution](PIPELINE.md) covers
input generation, source checks and replay using the upstream metrics.
For a new paid run see [transport](../transport.md) with TASK=omni_beam.

A [follow-up development experiment](follow/) increased complete
coverage slightly but lost individual sources. It did not replace the
scored paired selector.
