# AMA-Bench public development run

The fixed reader and separate self-judge returned **1782/2,496**.
The [Space scoring code](https://huggingface.co/spaces/AMA-bench/AMA-bench-Leaderboard/blob/da059ea46daf673df766510c121a075e9e97ba01/submission.py)
averages 24 rounded domain and capability cells for **70.50%**.
This is a self-assessment on public data used during development.
The earlier 66.07% entry remains pending. The new file was not submitted.
The organizer performs separate weekly grading. A different reader backbone
and self-judge make published scores unsuitable for inferring a placement.

| Domain | Earlier self-score | Current self-score | Change in points |
| --- | ---: | ---: | ---: |
| GAME | 53.89% | 64.65% | +10.77 |
| SOFTWARE | 36.89% | 39.19% | +2.30 |
| WEB | 71.24% | 76.16% | +4.92 |
| TEXT2SQL | 77.76% | 76.99% | -0.77 |
| EMBODIED_AI | 81.32% | 85.62% | +4.30 |
| OPENWORLD_QA | 75.30% | 80.42% | +5.12 |

We first ran the two complete domains with the lowest prior scores. Game
and Software rose from 360 to 409 correct judgments across 792 questions.
We then ran all four remaining domains with the same method. Every episode
is included exactly once. We copied the complete output of each job in
release order. Nothing was selected per answer. No answers from previous
versions enter this result. No reference answers were given to the reader.

## Inputs and method

The [public release](https://huggingface.co/datasets/AMA-bench/AMA-bench/resolve/a5777378066f53229a94557a7b192435cd027909/test/open_end_qa_set.jsonl)
is pinned to SHA-256
`45c36052e1520d87ad9de4114f71c9df42d4aac9cf158c0c353e800b653d65ff`.
The previous [full reader](https://github.com/Afloat16/AI-Memory-Book/tree/a23e88e77eb1ffd4708d833a16ab78f85df28320/benchmarks/ama_public_20261217)
used GPT-6.1 Terra, medium reasoning, with a fallback at 142,000 bytes.
This run uses GPT-6.2 Sol with high reasoning, 12 questions per history
and a limit of 14,500 output tokens. The quoted task and compact action
trace include links to exact repeated observations. Full history is
included where possible. For longer histories TrajectoryIndex.focus
with action completion spends the remaining space within 210,000 bytes.
Both runs use the same GPT-6.1 Terra self-judge prompt without reasoning.
The comparison mixes retrieval, prompt, context and model changes.

| Domains | Script snapshot | Workflow | Episodes | Questions |
| --- | --- | --- | ---: | ---: |
| Game and Software | [4d74a2eb](https://github.com/Afloat16/AI-Memory-Book/tree/4d74a2ebab30f1d4aca6b91850f7dd4e1ed8bfdb/benchmarks/ama_ledger) | [50208277601](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50208277601) | 66 | 792 |
| Remaining four | [2096d424](https://github.com/Afloat16/AI-Memory-Book/tree/2096d424c32abc577b66d97efa372d67384914c5/benchmarks/ama_ledger) | [50209190934](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50209190934) | 142 | 1,704 |

The two library snapshots differ only in topic_catalog.py, which is unused
by this method. The second job changed the domain filter, cardinality and
client guards to accommodate its different payloads. Both used identical
evidence generation, instructions, models, reasoning and output budgets.
All 416 calls returned usage. The charge field in
[usage.json](usage.json) is a local guard in microdollars.

## Independent replay

Place the pinned upstream submission.py next to verify17.py. With the
original generated files, use CPython 3.12 from this directory.

```sh
python combine.py open_end_qa_set.jsonl first.jsonl remaining.jsonl combined.jsonl
```

The validator also checks every ID, field, type and position, the count
of scored questions and a digest of the final candidate. See
[score.json](score.json) for the full breakdown. No public predictions,
reference answers or raw trajectories are included in this report.
