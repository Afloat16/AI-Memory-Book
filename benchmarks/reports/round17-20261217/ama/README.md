# Reusable trajectory index, public development comparison

## Decision

Retain the existing full-history QA submission. Keep TrajectoryIndex opt-in.
A higher rate of complete step evidence did not translate into a higher
combined pass count for the two areas examined here.

| Domain | Questions | Previous passes | Candidate passes | Gained | Lost |
| --- | ---: | ---: | ---: | ---: | ---: |
| Game | 360 | 194 | 196 | 28 | 26 |
| Software | 432 | 166 | 150 | 19 | 35 |
| Combined | 792 | 360 | 346 | 47 | 61 |

These are separate calls to the same model for generation and self-judgment
on the public AMA-Bench release. No organizer grading is represented here.
All 66 episodes from the two domains are included. Other domains were not
rerun. No predictions from the two runs were combined. This comparison is
exploratory because the domains were chosen based on earlier performance.

- [Previous reader](https://github.com/Afloat16/AI-Memory-Book/tree/a23e88e77eb1ffd4708d833a16ab78f85df28320/benchmarks/ama_public_20261217)
  used 12 questions at once, complete history or a 142,000-byte fallback.
- [Candidate](https://github.com/Afloat16/AI-Memory-Book/tree/278d56a07ba4ca4f9d5baa5025385e149af73a32/benchmarks/ama_public_20261217)
  used two batches of six per episode, 32,000 bytes per batch. Its package
  source tree matches [PR 20](https://github.com/Afloat16/AI-Memory-Book/pull/20).
  Batching, output limits and context limits changed in addition to retrieval.
  These results cannot establish which change caused the regression.
- [Run](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50000928101)
  recorded 198 responses in 198 attempts. usage.json records token counts
  and a conservative client-side bound in microdollars. The billed amount
  may differ. Prediction files remain outside this public report.

For an offline audit with the original private predictions run
`python paired.py open_end_qa_set.jsonl previous.jsonl candidate.jsonl`.
The domain means in paired.json average the four rounded capability scores.
The table instead counts individual questions.

## Evidence availability

coverage.json is an independent, equal-budget retrieval check across all
208 public histories, including the four domains omitted from the new QA
run. See [the protocol](../../../../docs/trajectory.md) and compare_index.py.
The single-call and reusable variants preserved both action and observation
for 1,788 and 2,134 explicit mentions out of 2,502 respectively. The original
variant preserved two more actions in isolation. Timings are one local sample
and include index creation. Each candidate uses the same 32,000-byte maximum
but the actual amount of text differs.
