# Round 25 · BEAM 100K and HaluMem-Medium

Afloat16 · December 23, 2026 · [Retrieval](../../round25/retrieval.py) · [Preparation](../../round25/prepare.py) · [Audit](../../round25/audit.py) · [Reproduction](METHODS.md)

**No new QA scores.** We rebuilt all 3,867 reader inputs from the last
complete evaluations and matched every public prompt hash. Recomputing
their archived verdicts gave 75.9016 on BEAM 100K and 2,904/3,467
(83.7612%) on HaluMem. A separate BEAM checkpoint still lacks 71 judgments
on 26 questions and has no final score. The [published table](https://github.com/MemTensor/OmniMemEval/blob/f3d8d35cfce8aead40e028eaea243f0fc25a162a/docs/user_memory/results.md#result-summary)
shows 76.38 and 88.66 as the highest cells. No new ranking follows from
a retrieval diagnostic.

For a future evaluation we prepared all new reader messages, references
and original judge templates. We rendered 878 BEAM and 3,467 HaluMem
judge messages with a placeholder to check their shape. There were zero
model requests. No placeholder was scored. The released library and
default search behavior are unchanged.

## BEAM 100K

[Counts and paired changes](beam.json) · [Breakdown by earlier verdict](beam-prior-errors.json) · [Token estimate](beam-tokens.json)

| Evidence measure | Archive | Same cap | Expanded |
| --- | ---: | ---: | ---: |
| Questions with every annotated source, of 355 | 292 | 294 | **307** |
| Questions with at least one source, of 355 | 345 | 345 | 352 |
| Complete source messages, of 1,094 | 863 | 887 | **963** |
| Complete user messages, of 841 | 821 | 822 | 833 |
| Complete assistant messages, of 253 | 42 | 65 | 130 |
| Total history bytes, 400 questions | 27,869,383 | 27,860,975 | 43,220,917 |

The [Round 23 archive](https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round23-20261218/beam100k)
supplies the retrieval control. The complete 75.9016 score comes from
[Round 22](https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round22-20261218/beam100k).
The 45 questions with missing source annotations are still in the queue.

The fixed cap is 70,000 UTF-8 bytes. The expanded policy allows 96,000
bytes, rising to 164,000 for overview or advice questions identified by
wording. It retains every complete control turn. The ranker scores both
sides of an exchange and related nearby turns. A complete reply always
travels with its preceding user turn. Replacing short excerpts with whole
replies can lose a useful fragment. The coverage diagnostic credits
only complete messages. It cannot measure that cost.

In the expanded profile, 49 questions gain annotated messages and none
lose complete ones. Fifteen gain full coverage. For summarization the
number with full coverage rises from 3 to 7 of 36. Of the 208 questions
that previously earned less than full QA credit, 183 have annotations
and 145 now have all sources visible. A better answer still depends on
the reader's ability to synthesize those sources.

## HaluMem-Medium

[Counts and paired changes](halu.json) · [Breakdown by earlier verdict](halu-prior-errors.json) · [Token estimate](halu-tokens.json)

| Evidence measure | Round 24 | Same cap | Expanded |
| --- | ---: | ---: | ---: |
| At least one user turn in every mapped session, of 2,596 | 2,588 | 2,588 | 2,590 |
| Every user turn in every mapped session, of 2,596 | 22 | 1,748 | **1,899** |
| All diagnostic terms visible, of 2,391 questions | 1,364 | 1,885 | **2,054** |
| Individual diagnostic terms, of 11,425 | 8,886 | 9,952 | 10,554 |
| All diagnostic terms for dynamic updates, of 140 | 78 | 72 | **96** |
| Total history bytes, 3,467 questions | 85,209,727 | 85,228,306 | 127,870,782 |

The retrieval control is [Round 24](../round24-20261223/retrieval.md).
The complete QA score comes from [Round 23](https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round23-20261218/halumem).
The fixed policy retains a strong earlier hit per date, then groups
nearby turns and completes high-scoring sessions. At 24,600 bytes
600 questions gain all diagnostic terms and 79 lose that property.
Dynamic updates regress on this measure. The expanded policy at 36,900
bytes retains all prior turns, adds corrections and fills linked sessions.
It gains full term coverage on 690 questions and loses none.

**Definition and limitations.** We first locate unique source sessions
using annotated memory type and content after search. There are 871
questions with absent or unusable mappings. For each mapped memory, take
normalized words in its description that appear in user messages in the
mapped session, are absent from the query and occur in at most a fifth of
the user's sessions. Count distinct (session, word) pairs per question.
A hit requires a selected user turn in that session with that word.
A further 205 questions have no such term. All 3,467 remain in the queue.
A word match can miss paraphrases and cannot establish truth, negation,
time, speaker intent or correctness. The metric is local to this report.

Of 563 prior QA errors, 514 have mapped evidence and 510 of those now
have a user hit in every source session. For 306 of the 422 prior errors
with diagnostic terms, all these terms are visible. A reader evaluation
is needed to measure whether extra context helps or introduces confusion.

## Trade-offs and integrity

Development used these public splits. A first BEAM prototype kept more
replies but fell to 282/355 at the fixed cap. Requiring full control
turns recovered that loss. An earlier expanded HaluMem variant reached
2,094/2,391 on term coverage but retained fewer previous mentions for
dynamic updates. We selected preservation of the earlier turns.
The two expanded queues use about 10.27M and 28.75M input tokens with
the extra reader instructions. Larger contexts can increase cost and
latency. Public results include aggregates, checksums and source code.
Conversations, prompts, answer keys and reference rubrics stay local.
