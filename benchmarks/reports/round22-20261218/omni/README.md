# LongMemEval-S · OmniMemEval reproduction

Run by Afloat16 on December 18, 2026. **480 correct out of 500 (96.00%)**.
This is a contributor-run result on the public development corpus.
[Existing reproduced results](https://github.com/MemTensor/OmniMemEval/blob/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7/docs/user_memory/benchmark_results/longmemeval.md)
include Maasv at 91.20%. The answer model, prompt, and context budget differ.
The comparison does not isolate the memory backend or establish an official rank.

| Question type | Correct | Total | Accuracy |
| --- | ---: | ---: | ---: |
| Single-session user | 70 | 70 | 100.00% |
| Single-session assistant | 56 | 56 | 100.00% |
| Single-session preference | 29 | 30 | 96.67% |
| Temporal reasoning | 128 | 133 | 96.24% |
| Multi-session | 120 | 133 | 90.23% |
| Knowledge update | 77 | 78 | 98.72% |

## What ran

- [AI-Memory-Book 0.14.0.dev1, frozen runner](https://github.com/Afloat16/AI-Memory-Book/tree/405299b978c5a01f7e6eb62ad494e5d9472fb59c/benchmarks/omni22)
  and [OmniMemEval with local adapter](https://github.com/Afloat16/OmniMemEval/tree/5b63b06416232e50b93c07e34193681d1ea90945).
  The [upstream version](https://github.com/MemTensor/OmniMemEval/tree/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7)
  supplied the ingestion, search, response, judge and scoring functions.
- Cleaned S release 98d7416c, original references, all 500 items, including
  abstentions. No corrections. Zero skipped, excluded, timed out or failed.
  The default sanitation and empty-message filtering are detailed in the
  [pipeline](PIPELINE.md). No oracle context. No model for memory writing.
- CPU SQLite FTS5 and native session recall, per-session ingest, complete
  thread selection, local date arithmetic. 58,000 bytes for selected history,
  with additional calendar hints and instructions. The [retention audit](../thread/)
  used the same selector. Only history, question, timestamp and selected
  derived calendar hints reach the reader.
- Backend answer through reflect_answer. Direct OpenAI gpt-6.2-sol, high
  reasoning, output cap 4,800. [Exact prompts and transport](https://github.com/Afloat16/AI-Memory-Book/blob/405299b978c5a01f7e6eb62ad494e5d9472fb59c/benchmarks/omni22/paid.py).
  **6,690,623** reader input tokens over **500** calls, 13,381.246 per call.
  61,448 output tokens. Counts include wrappers and instructions.
- Direct OpenAI gpt-4o-mini-2024-07-18, temperature zero, output cap 512.
  Original OmniMemEval JUDGE_SYSTEM_PROMPT and JUDGE_PROMPT. One verdict
  each, 248,102 prompt tokens and 3,000 completion tokens in 500 calls.
  Equal weight per question. No additional NLP metrics.
- [Run and stage digests](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50221767705/job/154890756774).
  All answers fixed before judgment. All requests completed on the first
  attempt. No selection, partial reuse, answer edits or manual grade changes.
  Archived result SHA-256 `1f48c31698d6e6b7fc4876b28ef90446332978e5d6513b321230939b6b010864`.
  Two offline scorers validated the same verdicts without new inference.
  The [second replay](grade_offline.py) additionally checks both request digests.
- This corpus informed prior retrieval development and an earlier end-to-end
  [JamJet submission](https://github.com/jamjet-labs/engram/issues/20).
  The earlier run used another reader, another selector and the original
  LongMemEval judge prompt. No scores from that run were carried over.

## Independent arithmetic check

Run `python -B verify_audit.py .` in this directory with Python 3.11+
for an offline count, or add the path of the cleaned S JSON to check
all 500 source IDs and categories. The [per-item records](audit.jsonl)
include verdicts, usage, prompt, answer and request digests. The
[summary](scores.json) contains category and question-weighted totals.
These files omit the original conversations, answers and references.
Arithmetic checks cannot independently verify model quality. See
[reproduction commands](PIPELINE.md) for fresh runs and limitations.
