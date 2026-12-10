# Retrieval results, second round · 10 December 2026

[AMB #112](https://github.com/hindsightai/agent-memory-benchmark/pull/112) · [submitted AMB code and outputs](https://github.com/Afloat16/agent-memory-benchmark/tree/378f92ebb94d73b038541eb99321689cf5ed704d) · [MemOS #129](https://github.com/Markgatcha/memos/pull/129) · [submitted LoCoMo evidence](https://github.com/Afloat16/memos/tree/2f461a23f7c9abf92f3d7d483edf39e18700ba53/benchmarks/leaderboard/artifacts/ai-memory-book)

These are public development scores submitted for review. No official placement is assumed. These optional providers use the same CPU core at `856775d4`. The product defaults remain unchanged. No paid model, reader, judge, external embedding or private corpus was used.

| Track and primary measure | Control | Submitted | Change |
|---|---:|---:|---:|
| AMB PrecisionMemBench single-turn, strict | [59/77](precisionmembench/ai-memory-book-subject/summary.json) | [77/77](precisionmembench/ai-memory-book-identity/summary.json) | +18 cases |
| AMB LegalBench-RAG mini, neutral filenames, character recall@5 | [44.82%](legalbench-rag/ai-memory-book-routed/summary.json) | [78.42%](legalbench-rag/ai-memory-book-passage/summary.json) | +33.60 pp |
| MemOS LoCoMo Track A, Hit@10 | 66.15% | [82.49%](locomo/measurement.json) | +16.35 pp |

The [AMB base manifest](https://github.com/hindsightai/agent-memory-benchmark/blob/d0c47a0b5d84e06ffe4df0ebba1bee13d04c04b1/results-manifest.json) reports 66/77 and 87.22% for the corresponding Hindsight runs. The [MemOS table](https://github.com/Markgatcha/memos/blob/aa01c7e9efddf81a2b0ab75747315ca7431a7ebc/docs/benchmark-leaderboard.md) lists 65.0% Hit@10 and 59.8% evidence recall@10 in its single full LoCoMo run. The other stacks use different resources. These comparisons do not establish a rank or a controlled resource advantage.

## What changed

### Scoped subject lookups

[Identity](../../amb_identity_provider.py) resolves exact and restricted single-edit subject candidates inside the caller's user, scope and state constraints. It infers aliases from short identifier-first note headers and protects numbered names and compound relationships from fragment matches. It searches the native index with resolved terms and filters the ranked prefix. The internal character budget went from 2,400 to 8,192 for multi-subject searches. The original k applies before filtering. Mean returned text grew from 25.61 to 38.26 tokens. The improvement includes the budget change.

We examined public input formats and failures. The [four development iterations](identity-development/tuning-history.json) passed 62, 71, 75 and 77 questions. The selected configuration gained 18 strict passes and lost none against the earlier submission. It passed 43/43 active, 25/25 structural and 9/9 trivially empty questions. Four blanks are handled by the harness without a provider call. Precision and recall each averaged 1.0 on 43 defined values. A second run with a different Python hash seed produced the same per-question digest. [Three additional diagnostics](identity-development/identity-invariance.json) replaced document and user IDs and removed context metadata. Two shuffled ingestion. All passed 77/77. These are repetitions of a public dataset. [Tenure #22](https://github.com/tenurehq/precisionMemBench/pull/22) uses another provider contract and different fixtures. Its score is unchanged.

The [24 development cases](identity-development/identity-development.json) improved from 8 to 23 exact sets. Run `python development.py subject identity` in the development folder to compare the two retained variants. The intermediate aliases, resolved and qualified scores are selection history only. The freeze records the original experimental registry. The integrated registry adds the passage provider and drops intermediate candidates. Provider and dependency hashes remain pinned.

A [separately authored fixture](identity-transfer/README.md) recorded 41/42 exact sets, with no returned IDs belonging to other users or scopes. It measures subject lookup and includes implicit historical or unresolved notes. The [additional stress check](identity-development/identity-transfer.json) gave 24/30 versus 16/30. Both missed all six plain-prose examples. Use this adapter for identifier-first exports. Do not infer arbitrary prose or lifecycle accuracy from the public score.

### Named document passages

[Passage](../../amb_passage_provider.py) separates the source preamble and question, retaining capitalized terms. Quoted names, camel-case splitting and heading initials assist FTS5 routing. It reads a single stored session and scores overlapping search windows using local term rarity, ordered pairs, fuzzy spelling, an English domain glossary and definition syntax. It returns a whole short source or disjoint contiguous excerpts. This replaces native page ordering. No filename or external ID is a ranking feature.

| Group, 194 each | Earlier recall | New recall | Improved / tied / lower |
|---|---:|---:|---:|
| PrivacyQA | 35.58% | 87.05% | 135 / 49 / 10 |
| ContractNLI | 66.77% | 81.96% | 32 / 162 / 0 |
| MAUD | 9.25% | 60.24% | 125 / 59 / 10 |
| CUAD | 67.69% | 84.43% | 52 / 130 / 12 |

The 776 queries ran on 714 documents after a fresh ingest, after public development on the prior index. There were 344 improvements, 400 ties and 32 decreases. Some overlap was found on 649 questions, up from 378. Precision@5 rose from 2.74% to 4.08%. Mean joined text rose from 2,964 to 3,406 tokens, maximum 4,096. The auditor rebuilt routing, replayed ranking, checked scope, exact offsets, disjointness and the budget of every response, and replayed the original scorer. The scorer reports 47,124 unplaced characters, including whitespace normalization. Its original values are preserved. Poor route choices still preclude recovery. MAUD remains weakest.

### LoCoMo

[Dialogue retrieval](../../dialogue_retrieval.py) uses the MemoryBook turn-level Porter index, distance-decayed matches within a session and soft speaker features. Each utterance consumes one of ten slots. Three independent native and three candidate runs each ingested 5,882 utterances in 272 sessions across ten isolated conversations, with at least 19 sessions per conversation. The upstream scorer excluded four questions without evidence out of 1,986. Hit@10 reached 1,635/1,982 with 356 gains and 32 losses. Evidence recall rose from 60.99% to 77.20% and all-evidence recall from 56.56% to 72.60%. All three standard deviations were zero. Multi-hop all-evidence recall was only 22.70%. Two conversations were used to select among three variants. The full result includes them. On the remaining eight, Hit@10 rose from 66.07% to 82.08%. [Submission metadata](locomo/ai-memory-book-retrieval.json) · [LoCoMo attribution and license](https://github.com/Afloat16/memos/blob/2f461a23f7c9abf92f3d7d483edf39e18700ba53/benchmarks/leaderboard/artifacts/ai-memory-book/README.md#attribution).

## Reproduce

Use a checkout of this revision with Bash, Git, uv, GCC, Python 3.12, FTS5 and Node 24. Run from the repository root with new directories. The AMB script uses the pinned input hashes and the existing optional-import patch. The published AMB fork keeps its standard imports. Access to the public repositories, data archives and tokenizer vocabulary is required. No leaderboard publication occurs during replay.

```bash
bash benchmarks/replay_amb.sh selected /tmp/amb-selected
bash benchmarks/replay_memos.sh /tmp/memos-locomo
```

AMB checks 32 provider tests, reruns the two submitted configurations and compares the per-question hashes, summary metrics and synthetic checks. Use `all` to include the original five runs. LoCoMo regenerates all six runs and compares the recorded ranks and candidate evidence. These checks establish repeatability, subject to the pinned inputs. Public development and small synthetic diagnostics do not establish performance on hidden evaluations.
