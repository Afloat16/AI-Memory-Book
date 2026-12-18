# BEAM 10M · 18 December 2026

**60.3065 ± 38.2503** points on all 200 questions. The deviation is
the population standard deviation over individual scores. The
[OmniMemEval comparison](https://github.com/MemTensor/OmniMemEval/blob/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7/docs/user_memory/benchmark_results/beam.md)
shows Maasv at 65.09. Multi-session reasoning (24.87) and event ordering
(37.16) were the two weakest dimensions. The reader, context budget and
session boundaries differ across runs. This is a contributor result,
pending independent review.

## Retrieval and generation

- [AI-Memory-Book source and reproduction steps](https://github.com/Afloat16/AI-Memory-Book/tree/030b800fc940b5c60a3f6763d8e01bc98f850f79/benchmarks/omni_beam10/PIPELINE.md)
  with the [OmniMemEval adapter](https://github.com/Afloat16/OmniMemEval/tree/a44f24b2584012aceaf74a1826163bbb1bdaab09).
  Both original [BEAM-10M](https://huggingface.co/datasets/Mohammadta/BEAM-10M/tree/9b2096193fe74e2837e4713e483351e19817773c)
  shards by Tavakoli et al., [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
  All 208,696 messages from ten conversations were ingested into
  921 contiguous date blocks. The undated prefix of each original
  session follows the first available anchor. One user history at a
  time, top-k 200, up to 38,000 UTF-8 bytes of retrieved history.
  Independent generation reproduced the exact upstream reader inputs.
- The unmodified reader message went to gpt-6-luna with high reasoning
  via Responses. The [first attempt](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50225960481/job/154904403873)
  stopped when 2 of the first 20 requests returned no text with a
  2,600-token cap. No judgments had been made. We froze the 18 successful
  responses (indices 0–3 and 6–19) with their original request hashes.
  The entire first checkpoint has SHA-256
  `ba413967649c6dfb16f007823d2c5f319a3d718f2eb35ddc24ea9ae3fffc8610`.
- The [completion run](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50226350504/job/154905702285)
  retained those 18 verbatim. Only the 182 missing rows received new
  requests with an increased output cap of 12,288. No choice among
  competing answers. All 200 scored inputs total 1,968,740 tokens
  (9,843.70 on average, including instructions) and 173,253 output
  tokens. The two empty attempts added 20,773 input and 5,200 output
  tokens to the expense ledger only.
- All answers were fixed before the only judgment pass. Upstream
  prompts, gpt-4o-mini-2024-07-18 at temperature zero, limits of 512
  for 399 rubric calls and 1,536 for 20 ordering calls. Total 298,437
  input and 22,661 output tokens. No skipped rows or parse failures.
  Verified all 619 scored request digests and preserved all 18 initial
  responses. SHA-256 of the final private archive
  `1143af8e73191c92eb7e163cab1709a75847e2823682b905f8ee9d8ad34ec937`.

## Independent verification

Run `python -B verify.py audit.json` here to recalculate the ten
dimension means and [per-question scores](audit.json). Follow the
linked pipeline for private regeneration and grading. From the parent
of wide, run the task's verify_requests.py with the private archive
path to check the submitted caps and request order.

For independent paid reproduction use [transport](../transport.md)
with TASK=omni_beam10. Use a fresh local work directory with no
initial.json. The recovery transport defaults to the larger cap on
a fresh run. To reproduce the scored request settings exactly, replace
`query(reader(inputs[i]))` in the local copy with
`query(reader(inputs[i], 2600 if i < 20 and i not in (4, 5) else 12288))`.
The two empty attempts are excluded. Never reuse a private checkpoint
from another evaluator.

An [offline extension](follow/) measured coverage under a higher
retrieval budget. It left the scored input and scores here unchanged.

A second [source check](compact/PUBLIC.md) found more multi-session
evidence. The variant missed both predefined targets. It remains an
experimental selector with no QA result.
