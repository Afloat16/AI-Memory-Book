# Round 7: fixed portable cross-encoder export experiment

The Round6 context-overlap candidate failed its original full gate and remains rejected. This separate experiment holds the source inputs, candidate geometry, embedding, tokenizer, selection and output cap fixed while testing two existing exports of the identical pinned cross-encoder checkpoint: U8U8 and FP32, against the legacy U8S8 control.

[plan.json](plan.json) declares the complete development gates, model hashes, actual native/runtime/CPU fingerprints and continuation rules before inference. The source-only runner is independent of the pinned official scorer. All three exports receive each exact predict input in a shared within-query feature pass; per-model observations are not an end-to-end speed comparison. FP32 contains 91,011,230 model bytes versus 23,200,716 for each quantized export.

The pre-existing 105-input partition is exposed development data, not a hidden holdout. No production change, score submission, generalization or quality gain is asserted by this plan. Any selected candidate must pass a separate frozen full evaluation, predeclared repeats and an independently pinned unused persona before promotion. Both failed and successful candidates will be retained.

## Reproduction

Acquire only the revision-pinned model bytes with `acquire_models.py --catalog models.json --output MODEL_ROOT`. The unchanged Round4 input preparer reconstructs the pinned source-only and evaluation-only files. Install the frozen package versions and rebuild the unchanged v0.13 core with a real C compiler. Run `runner.py --source-input CACHE/source-only.json --plan plan.json --model-root MODEL_ROOT --output NEW_RUN`, then `node score.mjs CACHE plan.json NEW_RUN/rankings.json CACHE/official/scripts/lib/bench-metrics.ts NEW_SCORE`.

The development plan intentionally binds the actual local build, CPU and installed numerical files; a different host requires a separately recorded runtime observation, never an unreported relaxation of this freeze. Raw benchmark text and model weights stay outside Git. The fixed synthetic CPU probe is a separate numerical observation without benchmark gold or semantic quality labels.

## Setup observations

The original Python build names clang, which is absent here. An optional build initially produced no native extension; the required-native preflight rejected it before any inference. Rebuilding with the available Debian C compiler succeeded. The exact compiler and resulting native binary are recorded. Transient disk pressure during duplicate checkout/download preparation was resolved by sparse checkouts and sequential acquisition; no scientific run was partially executed.
