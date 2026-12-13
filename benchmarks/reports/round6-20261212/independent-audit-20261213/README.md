# Independent audit of the Round 6 recovered full result

## Decision

**The archived recovery is internally consistent; the candidate fails its original first-full-run gate. Do not run the two conditional repeats and do not promote this candidate.**

This audit independently reads both original ZIPs, verifies their complete checksum lists, compares the recovery code with the original frozen scorer, reconstructs arithmetic from all per-question result IDs, and checks every retained paired win/loss. No model inference is performed. The original freeze, predictions and scoring artifacts are unchanged.

| At 10 | Frozen Round 5 reference | Round 6 fresh control | Round 6 candidate |
|---|---:|---:|---:|
| Hit | 91.7312661499% | 91.4728682171% | 91.4728682171% |
| Mean evidence recall | 90.6976744186% | 90.1808785530% | 90.4392764858% |
| All-evidence recall | 89.6640826873% | 88.8888888889% | 89.4056847545% |

All three candidate primary metrics are lower than the historical reference by 0.2583979328 percentage points. Against the same-run control, the candidate ties Hit and gains 0.2583979328 / 0.5167958656 points on mean / all-evidence recall. The original protocol requires nonregression against both controls, a strict gain against the frozen reference and exact historical prefix parity; it therefore fails regardless of the same-run partial gain.

Against the historical reference, Hit has 1 win / 2 losses / 384 ties; mean and all-evidence recall have 2 wins / 3 losses / 382 ties. Against the fresh control, Hit has 1 win / 1 loss / 385 ties; mean and all-evidence recall have 3 wins / 1 loss / 383 ties. The fresh-control loss is retained for implicit_connection_evidence_312.

## Prefix drift is more than a changed aggregate

The candidate copies all 525 fresh-control first-five prefixes exactly. Only 434 first-five prefixes equal the historical reference:

- 59 questions have a different order but the same five members.
- 32 questions change members.
- All 525 still retrieve the same relevant-ID set at five; the 32 membership changes involve irrelevant items.
- Eight questions change the positions of relevant evidence. Aggregate at-five MRR drops by 0.0023686477 and nDCG drops by 0.0018498405.

Thus the three at-five recall metrics remain identical, but the **complete at-five score object does not**. Full per-question changes are in [prefix-analysis.json](prefix-analysis.json). This distinction matters when describing cross-host reproducibility.

## Recovery and archive integrity

The original archive has 10 members including its checksum list; all 9 data-member hashes pass. The recovered archive likewise has 10 members and 9 passing member hashes. Published standalone recovery copies equal their corresponding ZIP members.

The recovery scorer differs from the frozen scorer by exactly one assertion: it requires the originally recorded, incorrect historical-summary hash and explicitly checks the actual historical-summary hash. The original freeze retains the incorrect pin as history. Predictions, the official metric, all gate expressions and denominators are unchanged.

The independent arithmetic recomputation agrees with both candidate and control at-five/at-ten fields and every category within 1e-12. All 525 question IDs, categories and gold arrays equal the historical record; the scored denominator remains 387, with all 24,696 source messages recorded. The independent script performs 16,945 data assertions, not 16,945 unit tests.

Run from any directory:

    python /absolute/path/to/independent_audit.py --out /new/path/audit.json

The output path must be new. The script is standard-library-only and never imports the model runner.

## Runtime evidence and next diagnostic

The archived Round 5 portable replay used AMD EPYC 9V74 with AVX512/VNNI flags. The Round 6 run used AMD EPYC 7763 with AVX2 and without those flags. Both declare the same numerical-package versions and pinned cross-encoder artifact, onnx/model_qint8_avx512.onnx. Python builds, SQLite versions, native binaries and installed-package fingerprints also differ.

The unchanged selector obtains the protected prefix from the lexical baseline. Baseline reranker batches are generated independently of dense extra candidates. Dense candidate drift alone therefore cannot explain the first-five changes.

One supported diagnostic hypothesis is a quantized execution-path difference: ONNX Runtime documents possible U8S8 saturation on AVX2/non-VNNI paths, and distinguishes VNNI behavior. The documentation suggests reduced-range or U8U8 comparisons when diagnosing accuracy loss. This is a mechanism to test, not a demonstrated explanation for this run. [Official ONNX Runtime quantization documentation](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html)

A new separately frozen diagnostic should preserve original candidate coordinates, lexical scores, own/context logits and dense ranks from each host. Compare the source-only features before interpreting result-score differences. Changing a model or runtime must be recorded as a new experiment; it must not silently replace the rejected experiment or modify its gate.

## Scope and retained auditor corrections

Raw source texts and the entire source-ID lookup were not reconstructed by this audit. The observed coordinate-to-ID mapping, source receipts and historical gold arrays were checked. The original scoring recovery already verifies source-input and official-scorer hashes; this audit independently verifies its archived result arithmetic and explicit source identities, rather than claiming another model run.

Round 6 did not archive its full raw feature arrays, so these artifacts cannot prove the exact numerical cause of the drift. Public historical data remains exposed regression data, not an independent holdout.

Two errors in the new independent auditor were corrected before the passing report: initially it assumed official source-ID suffixes were local turn indexes (the frozen input builder uses a global per-question message index), and it initially looked for historical aggregate fields at the wrong JSON nesting level. Both initial auditor sources and error explanations are retained. Neither correction altered scientific evidence, scoring, or decisions.
