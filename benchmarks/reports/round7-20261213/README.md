# Round 7 — numerical portability and guarded excerpt allocation

Date: 2026-12-13. This continues the existing project PR #12. It does not create a duplicate external submission or claim an official leaderboard place.

## Current decision

The ConvoMem U8U8 and FP32 export candidates both failed the frozen development promotion rule. The two first-stage LegalBench-RAG allocation candidates also failed their group non-regression rule. A subsequent, separately frozen source-occurrence guard has one eligible development candidate, `guard-frontload-150`. Its complete historical regression is the next required gate; the 267-question development gain is not a new submitted score.

The previously validated and submitted configurations remain the reference until a complete candidate passes its declared gates and an independent provider/store verification. Round 6's context-overlap candidate is also rejected; its recovered full result and independent audit are retained in [the Round 6 final report](../round6-20261212/FINAL-RESULT.md).

## ConvoMem: three exports, one paired development pass

The immutable implementation and plan were published in source commit `2a1e4716435a14b17bce87f3c7d37483e80cd46c` before new model inference. Plan SHA256 is `6ca573be12b63d3a15aad7871d7f01484151f921903667c0e6a1d01f9f54bda7`. Each of the same 105 source-hash inputs was evaluated with the original U8S8 export, U8U8 export and FP32 export of the same pretrained reranker checkpoint. Embedding model, candidate limits, context mix, budgets, protected five-item rule and official scorer were fixed.

All 105 inputs were retained: 76 scoreable, 29 empty gold, 4,822 original messages. This was one paired development pass with three model exports, not three independent trials and not a full 525-input evaluation. The completion receipt records a paired duration of 669.153099 seconds, with 674.658102 seconds for the complete development process. Sequential shared work does not establish per-export end-to-end speed.

| Export | Hit@10 | Macro evidence recall@10 | All-evidence recall@10 | Frozen decision |
|---|---:|---:|---:|---|
| Original U8S8 control | 96.05263158% | 95.39473684% | 94.73684211% | Control |
| U8U8 | 96.05263158% | 94.73684211% | 93.42105263% | Reject: primary recall regression |
| FP32 | 96.05263158% | 95.39473684% | 94.73684211% | Reject: no required strict gain |

All exports have the same aggregate three recall values at five items. That aggregate equality does not imply identical rankings. FP32 changes 56 ordered top-ten lists and 15 ordered top-five lists, all exclusively among non-gold items; gold membership and positions remain unchanged on every scoreable input. U8U8 loses the second gold item on `changing_evidence_280`, and two changes in relevant-item positions at five items cancel in the aggregate MRR/nDCG. Those individual differences remain in the complete scored outputs and audit.

The fresh control's seven saved feature fields, including own/context logits, match the 105 historical control inputs exactly. The independent audit reconstructs all 315 new rankings plus 105 historical rankings and reruns the unchanged official scoring function on saved outputs. No further model inference is used for this audit. Both candidates remain rejected; no full ConvoMem run, independent-persona evaluation or external score update was unlocked.

See [the frozen experiment](portable-model/README.md) and [the complete development audit and lossless archive](portable-model/development-validation/README.md).

### Cross-CPU numerical observation

The published synthetic probe was run on an Intel Xeon Platinum 8573C with VNNI and a GitHub-hosted AMD EPYC 7763 with AVX2 and no VNNI. It uses 12 newly authored synthetic groups, 164 passages, the same three model exports, and no benchmark questions or gold labels.

| Export | Maximum absolute logit difference | Groups with changed ranking | Groups with changed top-five membership |
|---|---:|---:|---:|
| Original U8S8 | 0.7685688734 | 5 / 12 | 1 / 12 |
| U8U8 | 0.1177225113 | 1 / 12 | 0 / 12 |
| FP32 | 0.0000051260 | 0 / 12 | 0 / 12 |

Top-one predictions match in every synthetic group for all three exports. FP32 is not bit-identical: 96 of 164 logits differ. These are observations on two environments and a small synthetic fixture, not a benchmark quality result, proof of universal determinism, or proof of a single hardware cause. OS and Python builds also differ. Better numerical agreement does not override the separate failed quality promotion gate.

[Probe audit and exact archives](portable-model/probe-validation/README.md) preserve both environments and the exact GitHub artifact. The hosted probe [run 49070360210](https://github.com/Afloat16/AI-Memory-Book/actions/runs/49070360210) completed successfully. Source commit `2a1e4716` passed all 11 jobs in [CI run 49070363982](https://github.com/Afloat16/AI-Memory-Book/actions/runs/49070363982).

### Context truncation diagnosis

A separate source-only check reconstructed all 4,089 candidate contexts from the fixed 105 development inputs. None was truncated under the original 384-token limit. The longest complete query/context pair was 263 tokens, and no target turn or target body lost tokens. This does not support a truncation fix for this cohort. No new context candidate was constructed and no reranker or embedding inference was performed. [Complete diagnosis](context-source-diagnosis/README.md).

## LegalBench-RAG: allocation and source-occurrence protection

The first experiment froze two allocation policies before scoring. Both raised the 267-question overall mean but lowered MAUD, so both failed. Their plans, original source and losses are unchanged in [the first experiment](legal/README.md).

| Development policy | Overall mean | Delta vs v2 | Decision |
|---|---:|---:|---|
| Original v2 | 87.78526632% | — | Control |
| Unguarded frontload-150 | 89.2953158% | +1.5100494 pp | Reject: MAUD regression |
| Unguarded sqrt-relevance | 89.5741177% | +1.7888514 pp | Reject: MAUD regression |
| Guarded frontload-150 | 88.07298613% | +0.28771981 pp | Pass development only |
| Guarded sqrt-relevance | 88.12357466% | +0.33830835 pp | Reject: MAUD regression |

After inspecting the failed allocations, a new experiment froze an occurrence-preservation guard. It finds whole query-term and literal-number matches in the complete original source, then protects the specific occurrence intervals already covered by v2. It uses the unchanged adaptive allocation only if at least one baseline anchor exists and all baseline anchors remain fully covered. Otherwise it returns the exact original v2 span list. It receives no query IDs, categories, filenames, gold spans or answers.

Guarded frontload preserves all 14,359 protected query-term occurrences in this development cohort, adopts adaptive allocation on 161 questions and falls back on 106. It actually changes 86 span lists. It has 6 per-question wins, 8 losses and 253 ties. There are no protected numeric anchors in these 267 inputs; numeric behavior is supported by synthetic contracts only. All four group means are nondecreasing. The higher-mean guarded sqrt policy still fails its MAUD gate and cannot be selected.

This is post-diagnostic development on repeatedly used public questions, not independent validation. The complete 776 and remaining 509 questions are also exposed historical regression. The separate full phase must require exact fresh v2 parity, a strict full-mean gain, no regression in any of the four full groups, and no mean regression on the historical 509. A passing replay would still require a fresh native-store/official-provider verification before promotion. [Guard experiment and complete decisions](legal-coverage-guard/README.md).

## Best validated results and official submission state

| Benchmark/profile | Previously validated result | Current submission |
|---|---|---|
| ConvoMem, complete 525 / 387 scoreable, k10 | Hit 91.73126615%; macro 90.69767442%; all 89.66408269%; three original full runs | [MemOS PR #129](https://github.com/Markgatcha/memos/pull/129) |
| LoCoMo, complete 1986 / 1982 scoreable, k10 | Hit 88.73192062%; macro 83.33610926%; all 78.32156071%; three full runs | Same existing MemOS PR |
| LongMemEval-S, native, original 500, k20 | Hit 99.8%; macro 97.97%; all 95.6%; three full runs | Same existing MemOS PR |
| LegalBench-RAG mini, neutral filenames, 776 | Mean 86.40706448%; official CLI and store audit | [AMB PR #112](https://github.com/hindsightai/agent-memory-benchmark/pull/112) |
| PrecisionMemBench | Adapter submission; no native organizer result confirmed | [PR #22](https://github.com/tenurehq/precisionMemBench/pull/22) |

The current three external PRs are open and unmerged in this session's check. The official repository sources inspected do not list an accepted AI-Memory-Book result or confirm first place. An open PR or a score above an old public reference is not an organizer-confirmed rank. The AMB Vercel checks request host-team deployment authorization; this is not a retrieval-test failure. MemOS's Devin review passed at the existing head, and CodeRabbit's file-count skip remains disclosed. See [the exact official checkpoint](official-results-checkpoint.json).

A limited review of MemoryAgentBench, THUIR MemoryBench and MemoryArena did not establish an additional immediately usable route with both a clear official outside-score intake and a complete verified free CPU protocol. This is not a claim that their organizers reject contributions. Full generation/judging protocols cannot be replaced by existing retrieval recall. [Entry review and pinned primary sources](leaderboard-entry-review.json).

Only free computation is used. No paid service, duplicate external PR, automatic merge, maintainer ping or change to failed gates is part of this round. Future work must start from the actual latest branch and results, preserve all failures, and use new evidence before another frozen experiment.
