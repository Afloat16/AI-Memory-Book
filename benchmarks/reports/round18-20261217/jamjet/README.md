# LongMemEval-S · 449/500 (89.8%)

This is a system developer's evaluation dated December 17, 2026. The
[JamJet leaderboard](https://jamjet.dev/benchmarks/engram-longmemeval/)
has its own review process. No official position is claimed.

| Question type | Passed | Total | Misses |
| --- | ---: | ---: | ---: |
| Single session, user | 67 | 70 | 3 |
| Single session, assistant | 55 | 56 | 1 |
| Single session, preference | 26 | 30 | 4 |
| Knowledge update | 74 | 78 | 4 |
| Temporal reasoning | 121 | 133 | 12 |
| Multi-session | 106 | 133 | 27 |
| **All** | **449** | **500** | **51** |

[Configuration and reproduction](https://github.com/Afloat16/AI-Memory-Book/tree/4c3a00ea8a67eeed40ef13ae29f40a64d9259b68/benchmarks/jamjet_20261217)
were frozen before this [single full run](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50071250489/job/154367042411).
The core is AI-Memory-Book 0.14.0.dev1 at 193d90d0. It uses a local CPU
index, dated evidence and one GPT-6.1 Terra answer per question. All 500
answers were frozen before grading. There were 500 judge responses, zero
skipped questions, zero empty outputs and zero retries. The reader and
official judge both used OpenAI directly. The judge payloads and
yes-substring parsing match the upstream LongMemEval script at 9e0b455f
for gpt-4o-mini-2024-07-18. No manual adjustments.

The full public benchmark had been used for retrieval development. See
[disclosure](https://github.com/Afloat16/AI-Memory-Book/blob/4c3a00ea8a67eeed40ef13ae29f40a64d9259b68/benchmarks/jamjet_20261217/CONTEXT.md).
There was no selection across end-to-end scores. Independent local
preparation of all inputs on a second machine gave the same SHA-256,
82afddc0a1aa4035f1a904d4c8da35605395f1fbb3dd00338eeffa67d82853e9.

## Recount without model calls

Download the pinned [public source](https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned/resolve/98d7416c24c778c2fee6e6f3006e7a073259d48f/longmemeval_s_cleaned.json).
From this folder run `python recount.py report.json longmemeval_s_cleaned.json`
using Python 3.12 without optimization flags. The verifier checks all 500
ordered question-ID hashes, per-category denominators and the count of
binary labels in [report.json](report.json). The middle field of each
row hashes the original model answer. Recounting labels verifies the
arithmetic and coverage only. Regenerating answers or judge verdicts
requires model calls and may yield different results. The report excludes
question text, reference answers, chat histories and generated answers.
