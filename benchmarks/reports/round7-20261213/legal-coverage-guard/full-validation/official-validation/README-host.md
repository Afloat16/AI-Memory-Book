# Official CLI, response and persisted-store verification

## Preparation status and execution boundary

This directory contains a new verification harness for the single fixed guarded provider that passed the separately frozen full776 source-ranker replay. Preparing the harness does not constitute a new official result. No benchmark retrieval, full CLI execution, real714-document ingestion, or model inference was performed while preparing these audit/host files.

The existing full replay and all previous rejected experiments remain immutable. The new stage must reproduce every one of the selected full776 rows, including the15 individual losses. The267 development and509 non-development questions are all exposed historical data. Successful provider transfer is not a hidden holdout, proof of generalization, accepted external submission or organizer-confirmed rank.

Root owns the final plan.json and execution-freeze.json. plan-template.json is explicitly marked draft and execution_authorized=false. Its hashes are preparation snapshots and must be regenerated after the complete source set is final. The final activation binds the final plan SHA256 and authorizes exactly one run.

## Hosted execution

The workflow is .github/workflows/leaderboard-round7-legal-official.yml. It uses only contents:read, exact github.sha checkout and persist-credentials:false. It only runs in Afloat16/AI-Memory-Book on validation/leaderboard-round6-20261212. Push paths are restricted to this directory's execution-freeze.json and the workflow file. Publishing result reports or README edits does not start another full run. The harness rejects a GitHub run attempt greater than1; a failed official stage is preserved rather than automatically rerun or tuned.

The published activation is checked before package installation. Python is fixed to3.12.16. The original retrieval-requirements.txt and upstream-constraints.txt install the lightweight retrieval environment. Native extension construction is mandatory:

    CC=gcc
    LDSHARED="gcc -shared"
    MEMORY_BOOK_BUILD_NATIVE=1
    MEMORY_BOOK_TEXT_BACKEND=native

The actual loaded native backend, native binary and core C/header/Python hashes, Python binary, SQLite identity, tiktoken extension, cl100k table/pattern/special tokens, compiler version, installation log and pip freeze are recorded. Runtime snapshots must match before and after the new execution. Hosted binary hashes are observed and bound within this execution; they are not assumed identical to a local compiled binary.

The fixed AMB checkout is100c6c0725645b2a3199bf972fb0ad42ded1d0bd. The already disclosed optional-import patch is applied unchanged. Three canonical project files are copied byte-for-byte into the actual AMB package:

| Canonical source | Actual AMB destination |
|---|---|
| benchmarks/amb_sections_v2_provider.py | src/memory_bench/memory/ai_memory_book_sections_v2.py |
| benchmarks/amb_sections_guarded_core.py | src/memory_bench/memory/ai_memory_book_sections_guard_core.py |
| benchmarks/amb_sections_guarded_provider.py | src/memory_bench/memory/ai_memory_book_sections_guarded.py |

The guard provider and core use package imports and do not dynamically load reports. PORT.json and the provider contracts separately document adapting the prior frozen report code into the portable canonical core. Canonical-to-installed copies must be byte-identical. Existing upstream code and the official CLI/scorer remain unchanged apart from the previously disclosed optional-provider import patch.

## Real original-source ingestion and full official call

The original90,591,976-byte LegalBench-RAG archive is downloaded from the exact official public URL already verified in the LegalBench-RAG README and frozen AMB loader. Its SHA256 must be27431be37db9b1db23f8ab790a42d076adb1f72d7f9e7562e36a10573405f88d. This is a public dataset download, not a private Dropbox account or source.

All four benchmark files, all714 complete original document contents, neutral filenames, original776 questions, source scopes and original gold identities are checked before the official run. The fresh cache and fresh result/store directory must not already exist. Original document text is not rewritten or summarized. The pinned ZIP's single known empty "/" directory marker is skipped and recorded; all content members pass path validation before extraction. The original ZIP bytes are retained unchanged in the hosted cache.

The original CLI invocation is:

    python -B run_official.py run \
      --dataset legalbench-rag --split mini \
      --memory ai-memory-book-sections-guarded \
      --name ai-memory-book-sections-guarded

The working directory is the fixed AMB checkout. Its standard result path is outputs/legalbench-rag/ai-memory-book-sections-guarded/retrieval/mini.json, and the actual store is the corresponding _store/mini/all directory. No query/category/document limit, skip-ingestion, skip-retrieval, cached answer, oracle flag, paid answer model or judge is used.

The host requires at least8GiB free space before download and again immediately before real ingestion. This reserves room for the native database, temporary native write/transaction overhead, corpus/cache, directory, dependencies, logs and audit outputs. The previous large native store is not copied. Store verification reads actual SQLite files in place and does not create another full shadow store. The45-minute workflow limit is a ceiling, not a latency claim.

## Actual response and scorer audit

audit_official.py re-creates source routing from the complete original source corpus in an in-memory FTS directory. It independently runs the fixed deterministic source-only window function and compares each result with the frozen full replay and the actual provider receipt. Every one of776 actual responses must satisfy:

- Exact query, caller scope, k=5, max_tokens=4096 and provider/adapter identity.
- Exact route, source project/session, source IDs, nonoverlapping integer character spans and original source substring.
- Exact frozen score, correctness, official reason, route, spans and joined-excerpt token count.
- Exact source-occurrence guard receipt against the selected full776 reference.
- Exact official rendered response, answer string, context token count and query metadata.

The unchanged official LegalBenchRagDataset.score_retrieval is applied to the actual returned documents. Question/group totals and all776, development267 and historical509 aggregates are recalculated. All15 losses remain in individual-losses.json. Group deltas are retained, including the historical509 PrivacyQA decrease, which is disclosed without adding a new post-result gate.

The4096 token limit applies to the joined original excerpts. Official rendered context adds headings and identifiers and may exceed4096 tokens; it is independently counted and reported. Current-run ingestion_time_ms, avg_retrieve_time_ms and avg_context_tokens are taken only from this new official run. The original runner's one-decimal mean rounding is preserved. No prior v2 time or token count is substituted, and the provider's receipt-writing overhead remains included in its measured retrieval time.

## Actual persisted-store audit

audit_store.py does not accept ingested_docs metadata as proof. It opens the actual native SQLite database and actual source-directory database read-only and checks every original document:

- All714 source-map entries and exact native session identities.
- Exactly714 actual native sessions, one original user message each, whose complete text equals the original corpus.
- Every actual directory row, full original body, original heading prefix and caller scope.
- Actual native page/turn counts, actual database sizes and hashes, sidecar metadata when present.
- Byte-for-byte agreement of all714 content receipts with the independently frozen original receipts.

Hashes before and after the read-only full scan must agree. These are actual data reads, not a claim based on loading a native library or inspecting JSON metadata. The large SQLite files are audited in place; their hashes and complete content receipts are retained in the published artifact, rather than uploading another multi-gigabyte database copy.

## Evidence retained after success or failure

host.py records stage commands, start/end boundaries, exit codes, runtime snapshots, source checks and failures. The workflow's always-run preservation step saves available original CLI results, complete provider retrieval receipts and source mappings with lossless deterministic gzip. Decompressed hashes are checked against the original bytes. Every returned source slice and every current-run cost field remains available.

The artifact also includes all actual-store and response audits, verified776 rows, all losses, full-source content receipts, contracts, public-download receipt, package/installation metadata, final plan/activation, artifact-inventory.json and SHA256SUMS. A failure does not silently discard available observations. Only a complete host PASS with both actual-store and response audits can establish successful provider transfer.

## Preparation checks and corrections

Sixteen tiny synthetic audit contracts pass in normal Python and under Python optimization. They cover complete source reads, altered or missing stored text, an extra session, wrong directory scope, invalid source mapping, forged returned text, boolean/overlapping coordinates, missing responses, the known empty ZIP root marker and rejection of path escapes. They use two-document synthetic SQLite fixtures and no benchmark data or model.

The provider's separate nine native contracts and CLI help/import check are preserved by the provider implementation agent. Python compilation, workflow YAML parsing, every embedded shell script's syntax, exact checkout restrictions and complete nested official-validation path spelling were checked without starting a workflow.

Two pre-freeze compatibility findings were corrected and recorded in preparation-findings.json: a stale non-nested path in the authorization step, and the pinned ZIP's empty root-directory marker. Neither involved modifying a frozen dataset, algorithm, scorer, prior result or completed scientific execution.
