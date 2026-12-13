# Legal retrieval: variable-width allocation screened and rejected

**No candidate is promoted.** Both preregistered allocation policies improve
the overall 267-question development mean, but both reduce the MAUD group
mean and therefore fail the unchanged all-group non-regression gate. The
selected complete-suite result remains sections-v2 at **86.4070644794%**.
No new candidate was run on the full 776 inputs or the 509 historical-check
inputs, and no external score manifest was changed.

## Frozen experiment

The plan was written at **2026-12-13 04:55:32.986255 UTC**, before candidate
scoring, with SHA-256
`827c7794a1eae84713645d395756407a7cff5b60ae7b2ad12c114f84698b06a6`.
The exact selector, runner, contracts, two prior provider sources and
optional-import patch are pinned; seven actual upstream source files are
also verified before execution. No candidate/configuration was added or
changed after development results.

The previous packer divides the available token budget approximately equally
among five excerpts. This experiment reallocates width while retaining the
source router, v2 lexical/section scoring, density adjustment, original text,
at most five disjoint source slices and a joined limit of **4,096
`cl100k_base` tokens**:

- **frontload-150:** the first slot has weight 1.5 against weight 1 for each
  later slot; the remainder uses the original equal allocation.
- **sqrt-relevance:** estimate source regions at least one nominal width
  apart from the unchanged relevance ordering. Allocate the current slot
  using the square-root relevance ratio, capped at 1.5 times nominal width,
  then recalculate on the remaining original-source gaps.

These change budget allocation, not the previously rejected global
passage-count reduction, source-distance penalty or boundary-alignment
policies. IDs, filenames, dataset labels, gold spans and expected answers do
not enter the allocation API. Group labels are used only after retrieval
for the unchanged selection gate and reporting.

## Complete development results

All figures are question-level marked-character recall from the unchanged
AMB official scorer. All 267 development rows are retained for every policy.

| Policy | Development recall | Change from v2 | Wins / losses / ties | Gate |
|---|---:|---:|---:|---|
| Frozen v2 baseline | 87.785266% | — | 0 / 0 / 267 | Exact parity |
| frontload-150 | 89.295316% | +1.510049 pp | 26 / 21 / 220 | Reject: MAUD regression |
| sqrt-relevance | 89.574118% | +1.788851 pp | 27 / 21 / 219 | Reject: MAUD regression |

| Development group | Questions | v2 | frontload-150 | sqrt-relevance |
|---|---:|---:|---:|---:|
| PrivacyQA | 72 | 80.635438% | 84.602772% | 86.311464% |
| ContractNLI | 68 | 100.000000% | 100.000000% | 100.000000% |
| MAUD | 57 | 83.287895% | 82.862538% | 82.715118% |
| CUAD | 70 | 86.935779% | 88.961215% | 88.387176% |

The largest overall development gain is not enough to pass the frozen rule.
The two MAUD decreases are respectively **0.425356** and **0.572777
percentage points**. There is no group-specific routing or post-result
exception. Every loss row remains in the compressed receipts and the
independent aggregation audit.

## Execution and evidence

The official authors publish the dataset download in their
[LegalBench-RAG README](https://github.com/zeroentropy-ai/legalbenchrag).
The downloaded original archive is **90,591,976 bytes**, SHA-256
`27431be37db9b1db23f8ab790a42d076adb1f72d7f9e7562e36a10573405f88d`,
identical to the prior frozen archive. All **714 original document content
hashes** match the previous official stored-source receipts; every loaded
filename is neutral (`document.id + ".txt"`). The raw corpus is not
republished in this report.

The environment uses Python 3.12.16, tiktoken 0.12.0, the native MemoryBook
text backend, and AMB source `100c6c0725645b2a3199bf972fb0ad42ded1d0bd`
with the already archived optional-import-only patch. The original official
scorer, dataset loader and retrieval source modules are unchanged.

**Before evaluating either candidate**, a fresh v2 replay matched every
field of all 267 archived development rows: question/group identity, score,
correctness, source route, exact spans, token count and official reason.
The 13 synthetic source/budget/limit/history contracts passed. The complete
three-policy replay exited successfully in **18.5673 seconds** after the
recorded setup boundary; this is not a comparative speed claim. There were
**zero model inference or paid API calls**, and this is a source-ranker
replay rather than a new persisted-store ingestion.

`audit_decision.py` independently reconstructs every policy mean, group
mean, paired win/loss/tie count and final eligibility decision from the
complete saved rows. It confirms null selection and retains all losses in
`independent-decision-audit.json`. It is an independent aggregation check,
not another retrieval run or a second official-provider execution.

## Exact upstream setup patch

The temporary AMB checkout has two modified tracked files:
`src/memory_bench/memory/hybrid_search.py` and
`src/memory_bench/memory/mem0.py`. The exact 3,915-byte Git diff is preserved
in [upstream-optional-imports.diff](upstream-optional-imports.diff), SHA-256
`7b2aad690e11da07f0a13922a9f42f2b48c096b2f30392bbc1f984032b611185`.
It is byte-for-byte identical to the existing
`benchmarks/reports/amb-20261210/optional-imports.patch`, whose SHA-256 was
already pinned in this experiment's plan before scoring.

The patch postpones the optional Qdrant, SentenceTransformer and mem0 imports
until methods of those separate providers are used, and postpones annotation
evaluation. The original AMB registry imports these modules when importing
its provider package. Their classes are registered, but this experiment's
frozen runner does not instantiate or call either provider. It invokes the
v2 source-routing/index/window functions and the unchanged official
`LegalBenchRagDataset.score_retrieval` method. The patch changes neither
those rankers nor the dataset/scorer/denominator. This scope follows from
the recorded source; no new execution or tracing was performed for this
additional explanation.

The plan and this report already disclosed the optional-import patch.
The original `runtime.json` records backend and package identities but did
not separately enumerate the two modified files; it remains unchanged.
[upstream-setup-source-changes.json](upstream-setup-source-changes.json)
now records both files' original and modified sizes/SHA-256 values, the
fixed upstream commit, exact working-tree status, patch identity and scope.
The modified source files remain in the temporary checkout; none was reset
or deleted. This additional provenance capture ran no tests, retrieval,
model inference or package installation.

## Limits and next gate

All public benchmark inputs have previously been exposed. These 267 inputs
are development data; the remaining 509 and full 776 would be historical
regression checks, not a hidden holdout. Neither full check was executed for
these rejected candidates. A future candidate must have a separately
frozen experiment and pass its development gate; a real submission also
requires a complete frozen check and fresh native official-provider/store
verification. This report authorizes no score promotion.

## Reproduce this exact screen

Use the pinned AMB source and optional-import patch, a native MemoryBook
installation, pinned retrieval dependency requirements, and the verified
public corpus in the standard `AMB_KNOWLEDGE_CACHE` layout. Set `PYTHONPATH`
to the AMB `src` directory and the AI-Memory-Book repository. Then run:

```bash
python benchmarks/reports/round7-20261213/legal/test_allocation_contracts.py
python benchmarks/reports/round7-20261213/legal/run_development.py --output /path/to/new-development-output
```

The runner refuses a reused output directory and checks all source and
corpus pins before scoring. The saved original rows remain immutable.
