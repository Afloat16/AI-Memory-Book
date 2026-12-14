# Independent audit of two synthetic cross-host observations

**The complete evidence validates. On these 12 synthetic probes, the FP32 export keeps all ordered rankings across the two observed hosts; its logits are not bit-identical. U8U8 reduces the observed numerical differences relative to the U8S8 control, but still changes one probe's order.**

This is a numerical portability observation, not a benchmark score, a quality improvement, or a proof that CPU instruction sets alone caused the differences.

## Observed comparison

Each host executes all three fixed model exports on exactly the same 12 synthetic probe groups. Each export produces 164 logits. There are 36 predict calls and 48 underlying batches per host, using batch size at most 16. Both observations use the same fixed checkpoint, tokenizer bytes, script bytes, input bytes, numerical-package versions and actual ONNX Runtime session settings.

| Export | Maximum absolute logit difference | Mean absolute logit difference | Float32 bit-identical pairs | Changed complete rankings | Changed top-five members |
|---|---:|---:|---:|---:|---:|
| U8S8 control | 0.7685688734054565 | 0.2820432550932576 | 0 / 164 | 5 / 12 | 1 / 12 |
| U8U8 | 0.1177225112915039 | 0.0035682400552237907 | 113 / 164 | 1 / 12 | 0 / 12 |
| FP32 | 0.000005125999450683594 | 0.0000006310732626333469 | 68 / 164 | 0 / 12 | 0 / 12 |

Top-one results are unchanged for all 12 probes for all three exports. Complete rankings change for the control on negation, numeric-reference, temporal-change, multi-item and long-negated-record. U8U8 changes only long-negated-record.

All differences are calculated from the archived numerical outputs. The audit also records exact rational representations of maximum and mean absolute differences, signed means, all per-probe absolute differences and both ranked index arrays. Float32 equality compares the four stored value bytes; hexadecimal Python float encodings independently agree with those equality counts. All archived values are exactly representable as float32.

The smaller FP32 equality count than U8U8 does not imply a larger numerical discrepancy: equality is an exact binary test, while the observed FP32 differences are much smaller.

### Ties

Ranks use descending logit and original passage index as the deterministic tie-break. An exact tie means numerical equality; the audit does not introduce an epsilon or round the logits.

Across the 1,136 within-probe passage pairs for each export, both hosts have the same 56 exact tied pairs. No pair changes between tied and strictly ordered. The control has 23 strict pair-order reversals, U8U8 has one, and FP32 has zero. Consequently, the changed rankings are not artifacts of an arbitrary change in tie-breaking.

## Source and runtime identity

The published source is commit [2a1e4716435a14b17bce87f3c7d37483e80cd46c](https://github.com/Afloat16/AI-Memory-Book/commit/2a1e4716435a14b17bce87f3c7d37483e80cd46c).

- GitHub run [49070360210](https://github.com/Afloat16/AI-Memory-Book/actions/runs/49070360210) completes successfully on an AMD EPYC 7763 host. Its observed CPU flags include AVX2 and exclude VNNI.
- The separate local run reports an Intel Xeon Platinum 8573C host with AVX512/VNNI.
- Both report NumPy 2.4.3, ONNX Runtime 1.24.3 and Tokenizers 0.22.2, the same declared ORT build revision, CPUExecutionProvider, sequential execution, graph optimization enabled, and 2 / 1 intra/inter-operation threads.
- Both actual session descriptions declare int64 token inputs and float32 logits.
- Python compiler builds, operating systems, available CPUs and other runtime artifacts differ. The two observations do not isolate CPU hardware as the sole cause.

Both starts and completions bind the same model catalog, synthetic input, probe script and runner hashes. The auditor independently compares five source files with their Git objects at the immutable source commit, including the published development-plan context hash:

    6ca573be12b63d3a15aad7871d7f01484151f921903667c0e6a1d01f9f54bda7

The probe explicitly executes its synthetic fixture and model catalog. Recording the adjacent development-plan identity does not imply execution of that plan's benchmark-quality evaluation.

## Archived evidence and independent checks

- [github-49070360210.zip](github-49070360210.zip) is the exact downloaded GitHub archive: 39,611 bytes, SHA-256 2f7a0f0a284a1011bccaade999341d2df416e44f467e7a3ae1bfce8dabefff1c. All 10 members covered by its SHA256SUMS pass; the checksum file is the eleventh member.
- [local-observation.zip](local-observation.zip) preserves all five local observation files byte-for-byte and preserves their permission modes: 35,521 bytes, SHA-256 a82b947a5d63f0d9a4b2d265a8d53b6461c1edb2846745486da42e6308763715. ZIP timestamps are normalized; ownership is not represented.
- [archive-manifest.json](archive-manifest.json) identifies the archives, every local original and the fixed Git source objects.
- [audit.json](audit.json) contains the completed independent audit, with 735 data assertions and an independent rehash of all nine actual local model/config/tokenizer files. These are data assertions, not 735 unit tests.
- [audit.py](audit.py) uses only Python's standard library. It does not import model code or execute model inference.

Reproduce the archived-data audit in a checkout containing the fixed source commit:

    python /absolute/path/to/probe-validation/audit.py --out /new/path/audit.json

Optionally add --model-root /path/to/pinned/models to independently rehash the nine actual cross-encoder files as in the recorded audit. The audit requires a new output path. The exact immutable source commit must be available to git show.

## Interpretation limits

Only one execution per host and 12 predeclared synthetic probes per export are observed. There is no benchmark gold, semantic quality scoring, independent-persona evaluation or leaderboard result in this experiment. Stable rankings on these probes do not establish universal ranking stability. No export is bit-identical on every observed logit. The observed durations are not a controlled speed comparison.

The earlier Round 6 candidate remains rejected under its unchanged gate. Any decision about a new export still requires its separate, predeclared development and complete-evaluation gates.
