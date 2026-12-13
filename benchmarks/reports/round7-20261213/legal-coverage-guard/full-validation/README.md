# Prepared full historical regression: one source coverage guard

This document records preparation at freeze time. **No new full776 retrieval or scoring has been run.** Execution must wait for root to publish and confirm the exact frozen plan, and for root's shared CPU/disk scheduling. No original267 plan, source, results or file manifest has been changed.

## Frozen candidate and gates

The only candidate is `guard-frontload-150`, selected by the fixed267 development gate at88.07298613177945%, with6 wins,8 losses and253 ties relative to87.78526631968395% v2. Its source-only occurrence guard and original allocation parameters are unchanged. The failed sqrt guard and both prior unguarded allocations remain rejected.

1. Verify13 project source files,15 evidence artifacts,7 upstream scoring-path sources,2 exact setup-modified files,4 original benchmark JSON files and the actual runtime identity. Confirm714 original document hashes and neutral filenames.
2. Execute fresh v2 for all776 original questions,4 groups of194, and require **every complete row field** to equal the archived full v2 rows before any candidate query. A mismatch is saved and immediately blocks the candidate.
3. Run exactly one guard candidate over the same776, using original route/index/v2 scoring/density, at most5 nonoverlapping contiguous original-source excerpts and4096 joined `cl100k_base` tokens.
4. Require overall mean strictly above both fresh and historical v2; each of the4 group means must not regress against either; the509 historical non-development mean must not regress against either. Tolerance is1e-12. All six conditions must pass.
5. Require the267 subset of both fresh baseline and guard to reproduce the already frozen development rows in every field. Persist every individual loss with complete before/after row data and every adoption/fallback occurrence receipt.
6. Recheck source/data/runtime fingerprints after execution. A pass remains ineligible for promotion until a **separately frozen independent native-store/provider and official CLI validation** succeeds. Any gate failure stops this candidate; no retuning or added candidate is authorized.

Historical references are fixed before new scores:

| Reference | Mean |
|---|---:|
| Complete776 v2 |86.40706447935782%|
| Historical509 v2 |85.684117737969%|
| PrivacyQA,194 |88.887161580157%|
| ContractNLI,194 |89.175257731959%|
| MAUD,194 |81.709466858773%|
| CUAD,194 |85.856371746543%|

## Scope and exposure

The original source router retains the original query's source hint and caller scope. The allocator/guard receives only original source text/index, question text, spans and caller limits. Benchmark query/document IDs, categories, filenames, gold and expected answers do not enter the guard. They appear only in the unchanged official scoring path or after-selection receipt/partition audits.

All776 questions have been historically exposed. The guard was designed after inspecting failures on repeatedly used public267 development questions. The509 subset is an additional historical transfer/regression check, **not an independent or hidden holdout**. This phase cannot establish unseen-data generalization.

The unchanged official `LegalBenchRagDataset.score_retrieval` is invoked directly. The native backend is imported and fingerprinted, but this phase is a source-ranker replay: it does not exercise fresh persisted MemoryBook ingestion, provider/store retrieval or the full official CLI. These later checks remain mandatory before submitted-score or default-provider promotion.

## Runtime identity

`runtime-expected.json` freezes17 actual runtime files, including the MemoryBook native extension and C/header sources, tiktoken extension and Python sources, and the actual Python interpreter. SQLite is built into this interpreter, so its origin/version and interpreter binary are recorded rather than claiming an extension file exists. The100256-entry `cl100k_base` mergeable table, token pattern and special-token mapping are fingerprinted. The official scorer file and exact method source are identified too. Before/after runtime snapshots must equal the frozen metadata.

The temporary upstream `.git` database is absent. Identity uses actual frozen source and setup-patch hashes plus the historically recorded upstream revision; no live Git HEAD is claimed. All existing environment/data paths are reused, with no clone, installation, model download or data duplication.

`source-checks.json` records syntax checks and metadata-only preparation. Its disclosed pre-freeze fix handles built-in `_sqlite3` lacking a `__file__`; no corpus or scorer was invoked by that metadata attempt. The unchanged14 synthetic guard contracts are inherited from the completed development freeze.

## Commands, after root publication and confirmation only

Plan SHA256:

`6faa8b6d65bdba2013b3966d059f7e0534551e1ac213ebcff4c9f276c08dc6f5`

The full runner requires an explicit exact plan digest. This argument is an execution interlock, not proof that publication happened; root records publication separately. The output directory must not already exist.

```bash
env -u AMB_LEGALBENCH_NAMES \
  PYTHONPATH=/workspace/scratch/16a01906cc3e/r7-legal-amb/src:/workspace/scratch/16a01906cc3e/AI-Memory-Book \
  MEMORY_BOOK_TEXT_BACKEND=native \
  AMB_KNOWLEDGE_CACHE=/workspace/scratch/16a01906cc3e/r7-legal-data/cache \
  PYTHONDONTWRITEBYTECODE=1 \
  /workspace/scratch/16a01906cc3e/r7-legal-env/bin/python \
  /workspace/scratch/16a01906cc3e/AI-Memory-Book/benchmarks/reports/round7-20261213/legal-coverage-guard/full-validation/run_full.py \
  --authorized-plan-sha256 6faa8b6d65bdba2013b3966d059f7e0534551e1ac213ebcff4c9f276c08dc6f5 \
  --output /workspace/scratch/16a01906cc3e/AI-Memory-Book/benchmarks/reports/round7-20261213/legal-coverage-guard/full-validation/results
```

After the full run completes, independently aggregate the saved rows and verify recorded guard interval predicates:

```bash
/workspace/scratch/16a01906cc3e/r7-legal-env/bin/python \
  /workspace/scratch/16a01906cc3e/AI-Memory-Book/benchmarks/reports/round7-20261213/legal-coverage-guard/full-validation/audit_full.py \
  --results /workspace/scratch/16a01906cc3e/AI-Memory-Book/benchmarks/reports/round7-20261213/legal-coverage-guard/full-validation/results
```

`audit_full.py` is a **saved-row/interval audit**. It independently recomputes aggregate metrics/gates, checks adoption/fallback predicates, interval retention, loss completeness and runtime/source identities. It does not independently rebuild all source anchors from original full text or retokenize excerpts; the frozen runner performs actual token counting and source-span validation. A separate original-source/actual-token audit can complement it without rerunning retrieval or scoring.

## Resource estimate and output

The preceding267 baseline-plus-two-guard loop took28.690 seconds. Estimate **1–3 minutes** for fresh baseline776, one guard776 and saved-row audit under similar CPU conditions; contention can extend this. Expected new artifacts are a few MB. No database/store or model duplication is planned. Root must coordinate this short compute phase with other work because disk is constrained.

Results will live in the fresh `results/` directory with complete baseline/candidate scored rows, all776 guard receipts, exact baseline comparison, runtime-before/after, all776/development267/historical509 summaries, every individual loss and final gate decision. No result currently exists. `publication-manifest.json` lists all preparation files and SHA256 values, excluding itself.
