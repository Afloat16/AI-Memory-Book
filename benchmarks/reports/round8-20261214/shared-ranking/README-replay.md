# Frozen shared-ranking source replay — preparation

This stage verifies the optional shared-ranking implementation against the complete historical LegalBench-RAG mini reference. It uses the original official dataset loader and scorer, original full source text, neutral filenames, all 714 documents and all 776 questions. All questions were exposed in earlier work. This is a semantic-equivalence replay, not a new quality gain, hidden holdout, official CLI invocation, persisted-store validation or leaderboard acceptance.

The preparation files do not authorize execution. Root must review the final runner, resolve every runtime pin, refresh source hashes, publish a completed `plan.json` and its source closure, then authorize one execution. The script rejects `plan-template.json` because it is draft/unapproved and contains unresolved SHA256 values.

## Files and input identity

Runner: `benchmarks/amb_sections_optimized_replay.py`.

The four reference files are taken from the committed Round 8 official recovery package. Their contents are unchanged from project source `fee80a8d0cc390a18d81fb9b25e6bb345bb0da32`:

- All776 scored guarded rows.
- All776 complete occurrence-guard receipts.
- All714 original full-document content receipts.
- The historical267 development split, used only for reporting.

Before either ranker runs, the runner verifies every project/evidence/runtime source pin, all four original benchmark JSON digests, the complete ordered714 original-content digest, and the original776 query/gold/order digest. It verifies all neutral document filenames, scopes and the exact four194-question group populations. The official scorer receives a copy of each query because it adds metrics to `query.meta`; this keeps original query identities intact for the post-run check.

The existing original corpus must already be prepared. The runner requires `<cache>/legalbench_rag/.complete` before the official loader is imported/called so the loader cannot silently rebuild or redownload an incomplete cache. It rejects filename overrides and alternate core/cache overrides.

## Exact per-query gate

For each original question, the runner:

1. Calls the original `_parts` and scope-aware `_route` on an FTS directory built only from the714 original documents.
2. Gives the original source text, parsed question, original index and fixed `k=5 / joined tokens=4096` to the frozen guarded ranker. Its complete spans and guard receipt must reproduce history **before the optimized arm is allowed for that question**.
3. Calls the fixed optimized ranker with the same source-only inputs. Its complete span sequence and every guard field must exactly equal the frozen arm and the historical receipt.
4. Builds documents from exact original character slices. Integer coordinates, source scope, nonoverlap, all protected occurrence intervals, at most five results and both independent joined-token counting interfaces are checked.
5. Calls the unchanged original `LegalBenchRagDataset.score_retrieval` on those identical returned slices. Score, correctness, reason, route, spans, tokens, group and ID must equal the complete frozen row.
6. Appends the verified row and complete guard receipt to flushed gzip journals.

Neither ranker receives IDs, categories, gold spans, answers or historical scores. Those fields are used only outside ranking for verification and reports.

The rankers share one prepared source index. The index cache retains one source, matching the actual provider, and there is no question/answer cache. This bounds memory without changing candidate policy. No per-arm timing is collected in this replay.

## Runtime and publication checks

The runner requires the exact active `plan.json` and all project source pins to be committed at `HEAD`. Every canonical provider copy is checked byte-for-byte against its actual independently prepared AMB runtime destination. Source/module-origin snapshots include the source ranking chain, original dataset/model/utility files, explicitly declared initializer setup files and installed MemoryBook core sources.

The existing frozen `runtime_identity.snapshot` implementation is reused unchanged to record actual interpreter, native binary and C/header inputs, SQLite identity, tokenizer code and exact encoding, and official scorer source/method hashes. Native backend identity and the original tokenizer encoding are required. Sources, runtime and all original inputs are captured and checked again after replay.

Original dataset/scorer files are not patched. Minimal package-initializer adaptation, if needed for the independent runtime, must be disclosed and pinned separately under `upstream_setup_hashes`.

## Root freeze steps

1. Review the script and finish runtime preparation under `round8-runtime/amb`.
2. Fill every unresolved runtime SHA256 in the template, including the actual three package initializers and `memory/base.py`. Refresh any source hash changed during preparation.
3. Verify `provider_copies` matches the actual distribution and the original loader/scorer pins remain unchanged.
4. Copy the template to `plan.json`, mark `draft=false`, `execution_authorized=true`, remove the preparation-only marker, and commit that exact plan with the source files.
5. Run once with a new output directory. Do not automatically retry a mismatch or alter the fixed candidate after results.

Example using the prepared interpreter/environment:

```sh
MEMORY_BOOK_TEXT_BACKEND=native python -B benchmarks/amb_sections_optimized_replay.py \
  --upstream /workspace/scratch/bf9f4c61f911/round8-runtime/amb \
  --cache /workspace/scratch/bf9f4c61f911/round8-data/knowledge \
  --output benchmarks/reports/round8-20261214/shared-ranking/full-replay \
  --plan benchmarks/reports/round8-20261214/shared-ranking/plan.json
```

`--upstream` is the directory containing `src/memory_bench`; `--cache` is the directory containing `legalbench_rag`.

## Outputs and failure preservation

Success writes `PASS_ALL776_EXACT_SOURCE_REPLAY`, exact compressed query/guard journals, before/after source/runtime/input identities and all776/development267/historical509 summaries. Only total process/replay-loop wall times are recorded; they are not a speed comparison. The benchmark's existing score remains the reference.

Any discrepancy stops execution immediately. Completed gzip journals are closed into valid partial files, the failing query's observed/reference values are retained, and `failure.json` records the stage and error. Source/runtime post-failure snapshots are attempted without hiding the original failure. Existing output directories are refused. The original frozen evidence is never rewritten.

The fixed execution limits are zero model inference, zero paid calls, zero official CLI invocations and zero native-store ingestions. One source-layer replay is permitted by the completed plan.

## Preparation validation

The runner's syntax was checked with `py_compile`; `--help` exposes only the four requested path arguments. A tiny standalone SQLite test verified the corrected `ExitStack` lifecycle with same-connection insert/read and final close. No benchmark input, ranker or scorer was executed during these checks.

Before freeze, review identified an incorrect ordering of a SQLite transaction context and close callback. The final runner uses `contextlib.closing` for its private in-memory connection, avoiding a commit after close. The exact plan copy, pristine query handling and failure receipts were also checked during preparation.
