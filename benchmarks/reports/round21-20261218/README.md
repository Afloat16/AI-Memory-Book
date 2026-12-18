# Round 21 · Public experiments and release verification, 18 December 2026

[PR 23](https://github.com/Afloat16/AI-Memory-Book/pull/23) builds on
[PR 22](https://github.com/Afloat16/AI-Memory-Book/pull/22). These results
use a fresh checkout of f610357cdb85e23dd1f33c30ddc582932ab03f58 and source
tree 79be686f1f5c85d1c50137792017e8ee2f06a45b. No organizer placement is
claimed. The [submission audit](screen.md) distinguishes controls, pending
entries and completed tests.

## Public test comparisons

| Measure | Developer measurement | Public reference | Scope |
| --- | ---: | ---: | --- |
| [AMA-Bench](ama/) | 71.36% | starhop 68.09% | 2,496 questions, different reader model, awaiting an eligible update window |
| [AMB LegalBench-RAG mini](../round20-20261218/legalbench/) | 88.51% | Hindsight 87.22% | Neutral filenames, [updated PR 112](https://github.com/hindsightai/agent-memory-benchmark/pull/112) |
| [MemoryStackBench](../round20-20261218/memorystackbench/) auditability | 18/18 | AtMem 16/18 | Safety 33/33 ties, auditability is a separate output |
| [ADEBench public2](../round20-20261218/ade/) | 55/55 | gbrain 43.1/55 | Secondary set, quick Core tied Dakera at 51.9/55 |
| [PrecisionMemBench](../round20-20261218/precision/PIN.md) | 1.0000 | Tenure 1.0000 | Tied at the ceiling |

The [offline regression checks](verification/) compare the newest source
with the submitted builds. Default retrieval paths are unchanged. The
event index is opt-in. Its 56.62% reduction in history bytes is separate
from the observed accuracy change. We changed reader instructions as well.

## ATM-Bench

[Retrieval experiments](atm/) cover the full public corpus. Current
Recall@10 results appear below. Both splits informed development and
parameter selection. The Hard set has only 31 questions. We do not have
a complete QA score or an official rank for this entry.

| Split | Prior public run | Round 20 | Round 21 | Best listed |
| --- | ---: | ---: | ---: | ---: |
| Main | 82.84% | 83.26% | 83.36% | RE-call 94.05% |
| Hard | 50.01% | 63.80% | 77.27% | duorou-memory 80.76% |

Main Recall@1 and the Main list-answer subset fell. Results for 151
list questions cannot stand in for the full question set. See
[ATM 18](https://github.com/ATMbench/atmbench.github.io/issues/18)
for the retrieval-only entry. We keep the rankings and personal-history
inputs out of Git.
