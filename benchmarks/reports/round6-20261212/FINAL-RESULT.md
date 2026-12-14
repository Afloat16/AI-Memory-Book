# Round 6 full result: rejected after the first frozen full gate

The score-only recovery completed in [run 49051053215](https://github.com/Afloat16/AI-Memory-Book/actions/runs/49051053215). Its exact evidence was archived at `5db3cde538c1502ef8ed966885c0c3a438651174`. Recovery corrected only an explicitly documented one-character historical-summary checksum assertion; the original failed attempt, freeze, predictions, official scorer and promotion rules remain unchanged.

| Primary metric | Round 5 historical best | Fresh Round 6 control | Round 6 candidate |
| --- | ---: | ---: | ---: |
| Hit@10 | 91.7312661499% | 91.4728682171% | 91.4728682171% |
| Macro evidence recall@10 | 90.6976744186% | 90.1808785530% | 90.4392764858% |
| All-evidence recall@10 | 89.6640826873% | 88.8888888889% | 89.4056847545% |

Each candidate primary metric is 0.2583979328 percentage points below the historical best. Historical paired hit is 1 win / 2 losses; macro and all-evidence each have 2 wins / 3 losses. Against the fresh paired control, hit ties in aggregate and macro/all improve, but that does not satisfy the frozen historical gate.

**Decision: STOP_AFTER_FIRST_FULL_GATE_FAILURE.** The conditional second and third trials are not run. No independent-validation or leaderboard-promotion claim is made, and no external score manifest is changed. The development-only gain is not a validated full-set improvement.

The source population remains all 525 inputs, 387 scoreable, 138 empty-gold and 24,696 original messages, using the unchanged cap and official metric. One complete inference ran in 1,042.4066262 seconds; recovery and the independent audit used zero additional model inference. The recorded feature/index/selector times are not a controlled end-to-end latency comparison.

## Prefix drift and the next testable hypothesis

The candidate exactly preserves its fresh control's first five on all 525 inputs. Only 434/525 match the historical ordered first five. Of the 91 differences, 59 change order only and 32 also change membership; all 525 still retrieve the same relevant evidence set in the first five. The three primary at-five recalls therefore match the historical aggregate, but the complete score object does not: eight inputs change the rank of relevant evidence, reducing average MRR by 0.0023686477 and nDCG by 0.0018498405.

The historical portable run used AMD EPYC 9V74 with VNNI; this run used AMD EPYC 7763 without VNNI. Both load the identical pinned U8S8 cross-encoder export. Numerical package versions match, while actual installed files, Python builds, SQLite and native binaries differ. The baseline's first forty reranking batches are separate from the extra dense candidates, so dense-candidate drift alone does not explain the protected-prefix differences.

[ONNX Runtime documentation](https://onnxruntime.ai/docs/performance/quantization.html) identifies possible U8S8 saturation on AVX2/non-VNNI paths and describes U8U8 as an alternative. This supports a separately frozen portability experiment; it does not prove the observed drift's cause. The old run did not preserve full feature logits, and its failed gate will not be relaxed.

## Independent verification

[Independent audit](independent-audit-20261213/README.md) recomputes every official aggregate, category and per-question result, paired changes, archive identity and the assertion-only recovery. It passes 16,945 data assertions; these are not unit tests. Both raw and recovery archives retain every attempt. See [recovered summary](full-recovery-20261213/summary.json), [correction](full-recovery-20261213/correction.json), and [unchanged original freeze](full-freeze.json).
