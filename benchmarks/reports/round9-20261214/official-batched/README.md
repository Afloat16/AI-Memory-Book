# Round9 batched official LegalBench-RAG preparation

**Reviewed activation prepared.** The original `plan.draft.json` and
`execution-freeze.template.json` remain unauthorized historical preparation.
Root reviewed the complete passing hosted artifact and preserved all 58 file
hashes. The separate executable `plan.json` and `execution-freeze.json` now
permit one official run after publication as a single child of passing source
`3662e8d0f599228cc84806d5a91ad2dd4dcfa5f4` (hosted run `49301470784`).
See `root-preactivation-review.json` for the metadata-only review. At this
activation checkpoint the new official CLI had not executed. The independently
activated [run 49304640228](https://github.com/Afloat16/AI-Memory-Book/actions/runs/49304640228)
has since passed on source `945a7163d7584654447f8ca8ada486b2775cda2c`:
65 native contracts, actual fresh714 ingestion, full776 official retrieval,
complete response parity and the actual read-only SQLite content audit.
The unmodified artifact is retained in `hosted-artifact/`; see
`hosted-artifact-receipt.json` and `official-analysis.md` for subsequent reviews.
The workflow watches only the activation file; later report-only changes cannot
trigger a second run. The executable plan and activation are not changed.

## What one later activation permits

The candidate is `ai-memory-book-sections-batched`, adapter
`session-sections-guarded-shared-batched-v1`, implementation
`shared-ranking-batched-anchors-v1`. One fresh official CLI run loads all **714
original documents**, writes the actual native store and directory, and retrieves
all **776 queries** using the original LegalBench-RAG loader and scorer. The
protocol is `mini`, neutral filenames, `k=5`, and at most 4,096 tokens in joined
original excerpts. Official rendered context tokens are reported separately.

There is no answer model, judge, embedding service, paid API, category selection,
query/document limit, oracle flag, cached result, skipped ingestion, resume, or
best-of selection. The original query order is preserved. Scientific references
are read by the host/auditors; the separate nine-line CLI wrapper only registers
the provider and invokes the unchanged AMB CLI. Provider source never receives
gold spans, IDs, answers, or frozen expected windows as routing inputs.

This is separate from the Round9 1,440-call synthetic timing experiment and the
776-query source-layer replay. The official mean retrieval latency is a single
observation on the actual host, including provider receipt overhead. It is not a
controlled speedup comparison to an old official run. Old guarded output remains
unchanged; no organizer acceptance or rank is asserted by a passing local audit.

## Independent portable runtime

Use a fresh Git checkout of `Afloat16/agent-memory-benchmark` at
`595afd0c78c6721339880a2145b8087db6081310`, with its complete `src` and `tests`
trees. Apply only the existing, pinned optional-import patch for unused providers.
Add exactly these three byte-identical files:

| Current project source | Portable upstream destination |
|---|---|
| `benchmarks/amb_sections_optimized_core.py` | `src/memory_bench/memory/ai_memory_book_sections_optimized_core.py` |
| `benchmarks/amb_sections_batched_core.py` | `src/memory_bench/memory/ai_memory_book_sections_batched_core.py` |
| `benchmarks/amb_sections_batched_provider.py` | `src/memory_bench/memory/ai_memory_book_sections_batched.py` |

The upstream initializer is unchanged. `run_official.py` adds one registry key in
its own process, then calls the original CLI. The original guarded provider and
all original results keep their names. This runtime is independent of both the
current-contract runtime and the frozen source-layer replay runtime.

The current project is installed editable with a mandatory GCC native build.
The loaded `memory_book` package and native extension must resolve inside this
checkout's `src/memory_book`; source hashes, actual extension bytes, loader,
SQLite, interpreter, installed dependencies, tokenizer encoding, and compiler
are recorded before and after. Every upstream source and test/fixture file is
pinned, and no additional source/test injection is allowed.

## Gates and bounded resources

Activation requires the preceding published commit's **72 zero-skip native
contracts**, **1,440 complete synthetic calls with exact receipts**, and **776
complete source-replay queries with exact scores/spans/guards**. Pinned summaries
are checked against the prior artifact manifest and workflow/source receipt.
Both prior frozen plans must be unchanged from that exact passing source commit.
The candidate and native core pins must match the official plan.

Before official ingestion, the independent runtime runs exactly **52 frozen
upstream tests plus 13 current batched tests**, with import failures, zero tests,
incomplete collection, any skip, expected failure, or failure rejected. The
registry check verifies the real portable provider class. These are authored
provider contracts and tiny real native stores, not benchmark scores.
`test_batched_portable.py` retains all 13 existing candidate tests, adapting only
two import paths to load the actual `memory_bench.memory` copies. The source gate
checks that no other test bytes changed.

The unchanged auditor's 16 small adversarial controls and the new host's 12
small negative controls are separately recorded. They check audit/host gates;
they are not native full-corpus evaluations.

Execution requires Python **3.12.16**, the existing pinned dependency requirement
and constraint files, setuptools **82.0.1**, tiktoken **0.12.0**, and the exact
`cl100k_base` encoding. The public corpus archive is **90,591,976 bytes**, with
SHA256 `27431be37db9b1db23f8ab790a42d076adb1f72d7f9e7562e36a10573405f88d`.
Its 725 ZIP entries expand to 90,400,636 bytes; unsafe, duplicate, or symlink
paths are rejected. The original 714 full-content receipts, all query/gold/order
identity, and the four benchmark JSON hashes are verified.

The hosted job has a **45-minute limit**, requires **8 GiB free disk** before
preparation/ingestion, and uses a fresh runner. Downloads are size/hash bounded,
have a 60-second socket timeout and a 600-second elapsed-time bound, and are not
retried. Subprocess timeouts are fixed in the plan: installation 600 seconds per
command, small audit/host controls 60 seconds each, provider contracts 600 seconds,
official CLI 900 seconds, response audit 600 seconds, store audit 180 seconds.
Only one official CLI invocation is permitted. Every phase is serial and has a
single-use checkpoint. A failed phase prevents subsequent evaluation.

## Unchanged complete audits

`audit_official.py`, `audit_store.py`, and `test_audit_contracts.py` are copied
byte-for-byte from the frozen Round7 official-validation directory. Their exact
digests are in `PORT.json` and the plan. Only the new `audit_common.py` supplies
the new provider identity, upstream revision, source closure, and resource gates.
The old Round7 files are not edited.

The response audit checks every actual returned character against its original
source slice; source IDs, caller scopes, no overlaps, routing, returned windows,
token budget, original official scores/correctness/reasons, and all 776 complete
guard receipts/anchor decisions must match the frozen historical references.
It preserves the full loss inventory and recomputes current-run cost aggregates.
The store audit independently reads all 714 actual native `raw_json` bodies and
directory full-text rows through read-only SQLite connections, checks source
mapping and scope, and requires complete original-content receipt parity.

The post-run response audit makes its own 776 scorer calls and deterministic
window checks. Those checks are separate from the single official CLI execution;
they do not replace or alter the official result.

## Root review and later activation

1. Review all preparation files and finish the first hosted source-validation
   run. Save its contracts summary, synthetic result, replay summary,
   authorization receipt, and final artifact manifest as committed evidence.
   Preserve the original failed attempts separately if any.
2. Refresh all plan source hashes after any review edit. Copy `plan.draft.json`
   to `plan.json`; set only the reviewed executable plan to `draft: false` and
   `execution_authorized: true`. Preserve the original preparation record.
3. Copy `execution-freeze.template.json` to `execution-freeze.json`. Fill the
   successful hosted run's source commit as both `authorized_parent_commit` and
   `source_validation.source_commit`; fill its workflow run ID, the plan digest,
   and exact repository paths/SHA256 values for the seven prior evidence/plan
   entries. Set `execution_authorized: true` only after these gates pass.
4. Publish a separate activation commit whose only parent is that passing source
   commit, on `optimization/leaderboard-round9-20261214`. The actual GitHub push
   `before`, checkout parent, source commit, branch, and run attempt must agree.
   A new-branch all-zero `before`, manual rerun, or workflow dispatch is rejected.

The required prior evidence entries are:

| Activation key | Evidence |
|---|---|
| `contracts` | Prior hosted `contracts/summary.json`, 72 passing tests |
| `synthetic` | Prior hosted `synthetic/results.json`, 1,440 calls |
| `replay` | Prior hosted `full776-replay/summary.json`, 776 queries |
| `authorization` | Prior hosted `authorization-verification.json` |
| `artifact_manifest` | Prior hosted `artifact-manifest.json` |
| `replay_plan` | Frozen `batched-guard/replay-plan.json` at the passing commit |
| `synthetic_plan` | Frozen `batched-guard/synthetic-plan.json` at the passing commit |

The workflow executes these phases in order, with the pinned Python environment:

```sh
python -B submission/benchmarks/reports/round9-20261214/official-batched/host.py verify
python -B submission/benchmarks/reports/round9-20261214/official-batched/host.py install
python -B submission/benchmarks/reports/round9-20261214/official-batched/host.py prepare
python -B submission/benchmarks/reports/round9-20261214/official-batched/host.py run
```

Within `run`, from the independent upstream checkout, the single official call
is exactly:

```sh
python -B "$SUBMISSION/benchmarks/reports/round9-20261214/official-batched/run_official.py" run \
  --dataset legalbench-rag --split mini \
  --memory ai-memory-book-sections-batched --name ai-memory-book-sections-batched
```

## Failure evidence and later PR112 update

The workflow's final archive and upload steps always run. A bootstrap record is
saved before checkout. Install/process logs, every checkpoint, partial failures,
source/runtime receipts, exact result/retrieval/mapping bytes, complete store
content receipts, SQLite file hashes, loss inventory, and a final file inventory
are uploaded with seven-day retention. Gzip is lossless and deterministic;
actual costs and response contents are never rewritten. Large native SQLite
files are audited in place and represented by hashes plus all original-content
receipts, not bundled as if they had been independently re-created elsewhere.

No publishing action is part of this workflow. After a complete pass and root
review, an additive update to existing PR112 can add the three portable sources,
one normal registry import/key, one catalog variant, candidate contract tests,
and the newly observed official result. Keep all prior manifest rows and output
blob identities unchanged. Do not regenerate an incomplete sparse-checkout
manifest over old results. Do not overwrite the old guarded score or timing.
