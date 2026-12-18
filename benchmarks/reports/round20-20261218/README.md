# Round 20 · Public experiments, 18 December 2026

These are developer results. None establishes an organizer-confirmed rank.
[Main](https://github.com/Afloat16/AI-Memory-Book/commit/a275275eb38183df564e374331cfa3e9ee33a326)
includes PR 21. [Candidate 22](https://github.com/Afloat16/AI-Memory-Book/pull/22)
adds a faster named-recall path and opt-in compact citations. We pinned
[aeb81a1e](https://github.com/Afloat16/AI-Memory-Book/tree/aeb81a1e6021219d57b400f06710dee8f674cbd5)
for the four local adapters. AMA uses the previous reader with a new
index for the full interaction domain. The judge was fixed at GPT-5.4.
**[AMA self-assessment](ama/) reached 71.36% against a published 68.09%.**
The reader backbone differs and this result has not been submitted.

| Public metric | Local result | Published comparison | Interpretation |
| --- | ---: | ---: | --- |
| [ADEBench](ade/) quick Core | 51.9/55 | Dakera 51.9 | Tie on the ranking column |
| ADEBench public2 Core | 55/55 | gbrain 43.1 | Higher on a secondary set |
| [MemoryStackBench](memorystackbench/) safety | 33/33 | 13 rows at 33 | Tie at the ceiling |
| MemoryStackBench auditability | 18/18 | AtMem 16 | Higher on a separate matrix |
| [PrecisionMemBench](precision/PIN.md) mean precision | 1.0000 | Tenure 1.0000 | Tie at the ceiling |
| [ATM-Bench](atm/) Main Recall@10 | 83.26% | RE-call 94.05% | Up 0.42 points, below the leader |
| ATM-Bench Hard Recall@10 | 63.80% | duorou-memory 80.76% | Up 13.79 points, below the leader |

Both public ATM splits informed parameter selection. Main Recall@1 and
Recall@5 regressed. Hard has only 31 questions. The supplemental list
evaluation is not a full QA score. [AMA](ama/) records the controlled
change of judge, its sensitivity and the private submission boundary.

## Scope and entry status

For the broader [previous screen](../round19-20261218/screen.md) we require
more than five distinct measured projects, an open entry route and a public
ranking. Merge configurations from one system and remove pure controls and
unscored placeholders. A measured organizer system counts once. ADEBench quick
lists 18 rows and 16 projects, or 15 projects with complete Core denominators.
Public2 covers seven projects, six with full Core denominators. MemoryStackBench
has 21 rows across 18 systems. PrecisionMemBench has 13 scored rows and 11
systems after two reference rows are removed. AMA has 18 verified rows and
16 projects after the embedding and long-context controls are excluded.
ATM has 16 numeric Memory rows from 11 projects on Main and 13 from nine
on Hard, excluding RAG and harness controls. S1 on TeamMemBench v2 Hard has
nine projects after removing Oracle, Shared Artifacts and two Markdown
baselines from 13 rows. Empty S2 slots do not count. See the
[earlier screen](../round18-20261217/) for grouping details.

- We updated the same [ADEBench 9](https://github.com/adecubed/adebench/pull/9),
  [PrecisionMemBench 22](https://github.com/tenurehq/precisionMemBench/pull/22)
  and [MemoryStackBench 2](https://github.com/aetna000/MemoryStackBench/pull/2).
  The [ADEBench archive](https://github.com/Afloat16/adebench/tree/e05e909efc2ce75b985e183d73e2895ff14b0ce3/examples/ai_memory_book_report)
  contains twelve independent builds, including the separate file-search variant.
- [ATM 18](https://github.com/ATMbench/atmbench.github.io/issues/18) concerns
  retrieval only. [TeamMemBench 2](https://github.com/Vibernt/TeamMemBench/pull/2)
  is an adapter. Its revision check correctly rejected a mismatched installation.
  We updated both pins. [The sandbox and v2 suite](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50215993942/job/154871731237)
  passed on Ubuntu 22.04. No comparative score is claimed.
- [RonsenbergVI](ronsenberg/) reports distinct axes. Its retrieval-only scores
  were withdrawn. ColdStack's preview includes two systems and two controls.
  No new submissions for those boards are represented here.

## Additional result and product integration

[LegalBench-RAG mini](legalbench/) reached **88.50723%** marked-character
recall@5 with neutral filenames versus Hindsight's **87.22407%** under that
condition. Both fresh runs matched. We appended the complete second run to
[AMB 112](https://github.com/hindsightai/agent-memory-benchmark/pull/112).
The direct neutral reference represents one project. Eight imported entries
come from one comparison and include embedding baselines. This specific
task does not count as a separate six-project memory competition. Across
the portal we counted at least 22 distinct systems including imports.
The 94.96615% reference with descriptive filenames is a different condition.

[Product PR 23](https://github.com/Afloat16/AI-Memory-Book/pull/23) builds
on PR 22. It packages the optional interaction ledger and bounds restoration.
The [product implementation](https://github.com/Afloat16/AI-Memory-Book/blob/f610357cdb85e23dd1f33c30ddc582932ab03f58/src/memory_book/event_ledger.py)
rendered byte-identical inputs for every interaction episode. The product
change does not affect the other adapter paths. All 78 focused tests passed
on both the Python and native text backends.
