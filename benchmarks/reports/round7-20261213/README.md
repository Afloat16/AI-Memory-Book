# Round 7 — numerical portability and guarded excerpt allocation

Date: 2026-12-13. This continues the existing project PR #12. It does not create a duplicate external submission or claim an official leaderboard place.

## Current decision

The ConvoMem U8U8 and FP32 export candidates both failed the frozen development promotion rule. The two first-stage LegalBench-RAG allocation candidates also failed their group non-regression rule. A subsequent, separately frozen source-occurrence guard selected `guard-frontload-150`, which has now passed all six complete historical-regression gates: the full 776-question mean improves from 86.40706448% to 86.72520423%. Independent original-source and token audits passed. A fresh persisted-provider/store and official-CLI run is still required before this becomes a new submitted result.

The previously validated and submitted configurations remain the reference until a complete candidate passes its declared gates and an independent provider/store verification. Round 6's context-overlap candidate is also rejected; its recovered full result and independent audit are retained in [the Round 6 final report](../round6-20261212/FINAL-RESULT.md).

## ConvoMem: three exports, one paired development pass

The immutable implementation and plan were published in source commit `2a1e4716435a14b17bce87f3c7d37483e80cd46c` before new model inference. Plan SHA256 is `6ca573be12b63d3a15aad7871d7f01484151f921903667c0e6a1d01f9f54bda7`. Each of the same 105 source-hash inputs was evaluated with the original U8S8 export, U8U8 export and FP32 export of the same pretrained reranker checkpoint. Embedding model, candidate limits, context mix, budgets, protected five-item rule and official scorer were fixed.

All 105 inputs were retained: 76 scoreable, 29 empty gold, 4,822 original messages. These are repeatedly exposed historical development inputs. This was one paired development pass with three model exports, not three independent trials and not a full 525-input evaluation. The completion receipt records a paired duration of 669.153099 seconds, with 674.658102 seconds for the complete development process. Sequential shared work does not establish per-export end-to-end speed.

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

### Completed full historical regression

The unique selected candidate and full plan were published in commit `4b7108b0dbcbe7a7f51d8e10c3f9cd24590a580e` before execution. Full plan SHA256 is `6faa8b6d65bdba2013b3966d059f7e0534551e1ac213ebcff4c9f276c08dc6f5`. All 776 fresh v2 rows reproduced the historical reference in every field before the candidate was unlocked. Both development subsets also reproduced all previously frozen rows exactly. Source, data and actual runtime identities matched before and after execution.

| Population | Original v2 | Guarded frontload | Change | Wins / losses / ties |
|---|---:|---:|---:|---:|
| Complete 776 | 86.40706448% | 86.72520423% | +0.31813975 pp | 17 / 15 / 744 |
| Development 267 | 87.78526632% | 88.07298613% | +0.28771981 pp | 6 / 8 / 253 |
| Historical other 509 | 85.68411774% | 86.01821451% | +0.33409677 pp | 11 / 7 / 491 |

| Complete group, 194 questions each | Original v2 | Guarded frontload | Change |
|---|---:|---:|---:|
| PrivacyQA | 88.88716158% | 88.92952545% | +0.04236387 pp |
| ContractNLI | 89.17525773% | 89.17525773% | 0 |
| MAUD | 81.70946686% | 81.94730145% | +0.23783459 pp |
| CUAD | 85.85637175% | 86.84873228% | +0.99236053 pp |

All six predefined comparisons pass. Complete evidence coverage increases from 534 to 538 questions; positive-overlap flags remain 703. The headline is mean marked-character recall, not the fraction of positive-overlap flags. The measured scoring loop was 207.126233 seconds for both complete policy passes, not an isolated candidate latency measurement.

The independent original-source audit reconstructs all 36,616 protected occurrence records across 776 queries, verifies all original source bytes, and independently tokenizes baseline, proposed and final excerpts. Each stays within five nonoverlapping original slices and 4,096 joined tokens. There are 512 adoptions, 264 fallbacks and 238 changed span lists; no protected occurrence is omitted by the final output. There are no numeric anchors in the complete cohort, so numeric protection still has synthetic evidence only.

Material losses remain: 15 questions regress, including a 47.95221843 percentage-point drop on one MAUD question. Within the historical 509, PrivacyQA decreases by 0.06900650 points. The frozen rule requires each complete 194-question group and the overall historical 509 mean to be nondecreasing; it does not impose a separate 509 subgroup gate. That rule was not changed after seeing results. Keeping query-term occurrences does not ensure every relevant character or every question's score is preserved.

[Complete full results](legal-coverage-guard/full-validation/RESULTS.md) and [independent original-source audit](legal-coverage-guard/full-validation/independent-source-audit/README.md) preserve all rows and losses. This is a passed historical replay, with `promotion_authorized: false` until a separately frozen actual-provider/store and official-CLI verification succeeds. The same source commit passed all 11 jobs in [CI run 49073011233](https://github.com/Afloat16/AI-Memory-Book/actions/runs/49073011233).

## Best validated results and official submission state

| Benchmark/profile | Previously validated result | Current submission |
|---|---|---|
| ConvoMem, complete 525 / 387 scoreable, k10 | Hit 91.73126615%; macro 90.69767442%; all 89.66408269%; three original full runs | [MemOS PR #129](https://github.com/Markgatcha/memos/pull/129) |
| LoCoMo, complete 1986 / 1982 scoreable, k10 | Hit 88.73192062%; macro 83.33610926%; all 78.32156071%; three full runs | Same existing MemOS PR |
| LongMemEval-S, native, original 500, k20 | Hit 99.8%; macro 97.97%; all 95.6%; three full runs | Same existing MemOS PR |
| LegalBench-RAG mini, neutral filenames, 776 | Mean 86.40706448%; official CLI and store audit | [AMB PR #112](https://github.com/hindsightai/agent-memory-benchmark/pull/112) |
| PrecisionMemBench | Adapter submission; no native organizer result confirmed | [PR #22](https://github.com/tenurehq/precisionMemBench/pull/22) |

The current three external PRs are open and unmerged in this session's check. The official repository sources inspected do not list an accepted AI-Memory-Book result or confirm first place. An open PR or a score above an old public reference is not an organizer-confirmed rank. The AMB Vercel checks request host-team deployment authorization; this is not a retrieval-test failure. MemOS's Devin review passed at the existing head, and CodeRabbit's file-count skip remains disclosed. See [the initial official checkpoint](official-results-checkpoint.json) and [the follow-up PR, official-main and check-status readback](official-results-followup.json).

A limited review of MemoryAgentBench, THUIR MemoryBench and MemoryArena did not establish an additional immediately usable route with both a clear official outside-score intake and a complete verified free CPU protocol. This is not a claim that their organizers reject contributions. Full generation/judging protocols cannot be replaced by existing retrieval recall. [Entry review and pinned primary sources](leaderboard-entry-review.json).

Only free computation is used. No paid service, duplicate external PR, automatic merge, maintainer ping or change to failed gates is part of this round. Future work must start from the actual latest branch and results, preserve all failures, and use new evidence before another frozen experiment.
