# LoCoMo · four non-adversarial categories

Afloat16, 18 December 2026. **1,399/1,540 (90.84%)** in a single
contributor-run research evaluation. The [reproduced comparison](https://github.com/MemTensor/OmniMemEval/blob/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7/docs/user_memory/benchmark_results/locomo.md)
shows Counterparts at 90.97%. Three more correct would exceed that
rounded number. Different readers and budgets limit the comparison.
No host acceptance, new ranking or held-out generalization is claimed.

| Upstream category | Correct | Total | Accuracy |
| --- | ---: | ---: | ---: |
| Single-hop | 805 | 841 | 95.72% |
| Multi-hop | 240 | 282 | 85.11% |
| Temporal | 288 | 321 | 89.72% |
| Open-domain | 66 | 96 | 68.75% |

## Scope and settings

- [LoCoMo by Maharana et al.](https://github.com/snap-research/locomo/tree/3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376)
  under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).
  Noncommercial evaluation using original answers, speaker attribution,
  chronological selection and image captions, without images. No answer
  key changes. All ten conversations. Category 5 excluded by protocol.
  All eligible rows completed, including repeated prompts, without
  retries, skip, timeout, failed call, cache reuse or replacement.
- [AI-Memory-Book 0.14.0.dev1 and frozen client](https://github.com/Afloat16/AI-Memory-Book/tree/d4d5d26da7850c4bb05d7cb0801b7400dda090cb/benchmarks/omni_locomo)
  with [OmniMemEval plus adapter](https://github.com/Afloat16/OmniMemEval/tree/ec6f701f6dff47f4581093a49c87a521584df463).
  CPU-local SQLite FTS5, no memory-writing model. Shared speaker history,
  top-k 2000, up to 45,000 UTF-8 bytes of history in a 48,000-byte reader
  message. Two public retrieval diagnostics informed development. Full cited
  lines rose from 1,315/1,540 questions at a narrower budget to
  [1,438/1,540](results.json) with linked exchanges and more space.
  The [local protocol](protocol.md) was recorded before the second audit.
- Original OmniMemEval reader message as one Responses API input to
  gpt-6.1-terra with high reasoning and a 2,600 output-token cap.
  This differs from the recommended answer model and chat transport.
  1,540 requests, 16,834,254 input tokens (mean 10,931.33), 111,230 output.
  Templates include context and instructions. [Run receipt](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50223373937/job/154895974666).
- Original OmniMemEval judgment messages, gpt-4o-mini-2024-07-18,
  temperature 0, output cap 512. One judgment per answer in a separate
  pass. 682,762 input and 9,240 output tokens. Upstream grading and
  question-weighted metric. No post-hoc regrading. All 3,080 requests
  were checked against their captured digests. Private response archive
  SHA-256 `a3bec8c6ea858c4fb4a98a735f8e6bf92f430d98adf3acfb521dd2953664c85e`.

## Reproduce

Run `python -B verify.py` here to verify the [anonymous per-row audit](audit.json)
including counts, label hashes and token sums. This does not reproduce
model quality. See [pipeline commands](PIPELINE.md) for full preparation
and replay. For paid regeneration use [model-run instructions](../transport.md)
with TASK=omni_locomo from the working directory containing wide.

## Further work after the scored run

The [optional supplement](follow/) preserved every previously visible
citation and raised complete source coverage from 1,438 to 1,470 of
1,540 questions. It adds up to 5,000 UTF-8 bytes per history. No answers
or judgments were regenerated for this variant. The result above still
belongs to the original shared speaker history.
