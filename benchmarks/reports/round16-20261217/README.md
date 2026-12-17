# Public memory evaluations · 2026-12-17

These are public development runs. The organizer recomputes scores separately.
A green CI check, a self-judgment and an uploaded file each establish different
facts. None establishes a verified position.

## AMA-Bench

The [release](https://huggingface.co/datasets/AMA-bench/AMA-bench/resolve/a5777378066f53229a94557a7b192435cd027909/test/open_end_qa_set.jsonl)
contains 208 trajectories and 2,496 questions. Each run used the complete set.
Reference answers enter only the separate judgment request, which uses the same
model family as the reader. The self-judge is therefore potentially biased.
The public QA set has been used for development and selection. The methods
differ in retrieval, batching, prompt and reasoning settings. The comparisons
cannot isolate their individual effects. We compare entire runs without
mixing answers, per-question selections or changes to any model outputs.

| Method | Source snapshot | Workflow |
| --- | --- | --- |
| Initial, 4 questions per request | [DocumentIndex with selected observations](https://github.com/Afloat16/AI-Memory-Book/tree/58a1a7c802cd9aef567c75a5c0c30d9c08b44990/benchmarks/ama_public_20261217) | [Run 1](https://github.com/Afloat16/AI-Memory-Book/actions/runs/49963273492) |
| Timeline, 6 questions | [Chronological excerpts and repeated observations](https://github.com/Afloat16/AI-Memory-Book/tree/239848def4ca2a4122a0400cc5dbae1e6fac5ff5/benchmarks/ama_public_20261217) | [Run 2](https://github.com/Afloat16/AI-Memory-Book/actions/runs/49964661523) |
| Full, 12 questions | [Complete records where possible, trajectory_evidence otherwise](https://github.com/Afloat16/AI-Memory-Book/tree/a23e88e77eb1ffd4708d833a16ab78f85df28320/benchmarks/ama_public_20261217) | [Run 3](https://github.com/Afloat16/AI-Memory-Book/actions/runs/49966691957) |

The first two runs use the same package source as main at debe2043. The
[PR 19 implementation](https://github.com/Afloat16/AI-Memory-Book/pull/19)
reproduced all 416 timeline windows with both text backends on CPython 3.12.
Run 3 uses the package directly at 5b7d55d. Every reader used gpt-6.1-terra.

## Audit procedure

The aggregate score averages 24 domain and capability cells, after rounding
by the [Space validator](https://huggingface.co/spaces/AMA-bench/AMA-bench-Leaderboard/blob/main/submission.py).
The raw per-question fraction weights questions equally instead. All submitted
fields, IDs and positions are checked. A literal string such as "null" can
answer a question asking for a recorded value. JSON null and empty strings
are rejected. Public summaries omit answers and contact details.

For a local audit with the original predictions, place the linked upstream
submission.py next to verify17.py. The validator is pinned by SHA-256.
Use Python 3.12 and the original JSONL release. No API calls are needed.

```sh
python verify17.py predictions.jsonl open_end_qa_set.jsonl
python pair17.py open_end_qa_set.jsonl first.jsonl second.jsonl
```

The paired interval uses 5,000 resamples of whole episodes within domains
with the original domain/capability weights held fixed. It describes variation
within these data and ignores selection effects and model randomness.

## Retrieval diagnostics

[Eight fixed evaluations](https://github.com/Afloat16/AI-Memory-Book/actions/runs/49965565400)
on the PR 19 source produced public-retrieval.json. The complete-turn and native
policies are existing controls, separate from the trajectory adapter. Test
full-unit macro recall was 64.61% versus 59.30% on LoCoMo and 34.91% versus
32.67% on LongMemEval. Denominators were 1,305 and 380 eligible queries.
These measure retrieval only. No external QA or leaderboard score is implied.

## Complete-run selection

| Run | Self-judged passes | Mean of cells | Software | Game | Web | Text2SQL | Embodied AI | Open-world QA |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| initial | 1655/2496 | 65.32% | 39.12% | 61.87% | 68.14% | 71.34% | 77.80% | 73.64% |
| timeline | 1667/2496 | 65.57% | 38.00% | 54.10% | 70.04% | 74.91% | 78.20% | 78.14% |
| full | 1681/2496 | 66.07% | 36.89% | 53.89% | 71.24% | 77.76% | 81.32% | 75.30% |

The highest mean self-score came from **full**. See summary.json for
file digests, question coverage, domain results and usage. The charged_bound
field records a conservative local guard in microdollars, distinct from any
invoiced amount. The model availability probe is excluded from the run totals.
