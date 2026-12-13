# Read-only preparation for an eventual update to AMB PR112

No remote write, PR creation, comment, score/manifest change or new benchmark execution was performed. This records the existing submission layout and a minimal **conditional** update path. A new result can only be prepared after the separately frozen fresh provider/native-store/official-CLI validation and required audits pass.

## Existing submission

The live [PR112 metadata](https://github.com/hindsightai/agent-memory-benchmark/pull/112) still identifies:

| Item | Observed value |
| --- | --- |
| Head fork | `Afloat16/agent-memory-benchmark` |
| Head branch | `submission/ai-memory-book-20261210` |
| Head commit | `da6766dbbc19e1771b7a5bf74b9f99887e8c28a9` |
| Base | `hindsightai/agent-memory-benchmark:main` at `d0c47a0b5d84e06ffe4df0ebba1bee13d04c04b1` |
| State | Open, unmerged, mergeable; 4 commits and 25 changed files |
| Last PR update | `2026-12-11T04:22:04Z` |

The fork has **95 result-manifest rows and 95 compressed result files**. The following three AI-Memory-Book artifacts and their existing rows must remain unchanged:

| Artifact | Git blob SHA | Bytes |
| --- | --- | ---: |
| `outputs/legalbench-rag/ai-memory-book-sections/retrieval/mini.json.gz` | `31a0581474ede7ae0aae02378e5a07744557d29b` | 1,893,198 |
| `outputs/legalbench-rag/ai-memory-book-sections-v2/retrieval/mini.json.gz` | `9dab918da1866da671ccd50b1bef8504fea1a949` | 1,888,182 |
| `outputs/precisionmembench/ai-memory-book-identity/retrieval/single-turn.json.gz` | `e243fd15746b02bb19edfaafd727fd7a1917c168` | 11,648 |

The existing [manifest](https://github.com/Afloat16/agent-memory-benchmark/blob/da6766dbbc19e1771b7a5bf74b9f99887e8c28a9/results-manifest.json) has Git blob SHA `cf9c600396a3a2a891cbddb1da9ce348c3bed2fa`. Preserving the three AI artifacts alone is insufficient: all other 92 entries/files also remain part of the publication baseline.

## Portable provider and registration

The existing package already contains [ai_memory_book_sections_v2.py](https://github.com/Afloat16/agent-memory-benchmark/blob/da6766dbbc19e1771b7a5bf74b9f99887e8c28a9/src/memory_bench/memory/ai_memory_book_sections_v2.py), whose SHA256 is `8773283ef97feee25842b5ea3b7897a2ea866ebb1cfbdd717d728300d4092efb`. It resolves baseline helpers through absolute `memory_bench` imports. The AMB wheel contains `src/memory_bench`; local project report directories are outside that package boundary. See [pyproject.toml](https://github.com/hindsightai/agent-memory-benchmark/blob/d0c47a0b5d84e06ffe4df0ebba1bee13d04c04b1/pyproject.toml).

The provider author has confirmed the intended portable mapping:

| New canonical source | Future AMB destination |
| --- | --- |
| `benchmarks/amb_sections_guarded_core.py` | `src/memory_bench/memory/ai_memory_book_sections_guard_core.py` |
| `benchmarks/amb_sections_guarded_provider.py` | `src/memory_bench/memory/ai_memory_book_sections_guarded.py` |

The provider imports `memory_bench.memory.ai_memory_book_sections_v2` and `memory_bench.memory.ai_memory_book_sections_guard_core`. It must not require a `benchmarks/reports` checkout, path manipulation or dynamic report-module loading. Its new name is `ai-memory-book-sections-guarded`, its family is `ai-memory-book`, and its variant is `sections-guarded`.

Only one new import and one new key are needed in [memory/__init__.py](https://github.com/Afloat16/agent-memory-benchmark/blob/da6766dbbc19e1771b7a5bf74b9f99887e8c28a9/src/memory_bench/memory/__init__.py). Existing provider registrations and old source files remain unchanged. Add focused contracts under `tests/test_ai_memory_book_sections_guarded.py`, then verify the complete actual package suite; the previously reported 43 passing contracts are historical evidence, not a result for these new files.

Two identity claims must be kept separate. Moving the old report-based allocator/guard into a new standalone core is an explicit port, requiring source mapping and semantic/output parity evidence. Once those new canonical files are frozen, copying them unchanged into AMB can be recorded as byte-identical. [AI_MEMORY_BOOK_V2_PORT.json](https://github.com/Afloat16/agent-memory-benchmark/blob/da6766dbbc19e1771b7a5bf74b9f99887e8c28a9/AI_MEMORY_BOOK_V2_PORT.json) is a useful format precedent; retain it and create a new `AI_MEMORY_BOOK_GUARDED_PORT.json`.

## Static catalog

The current [catalog](https://github.com/Afloat16/agent-memory-benchmark/blob/da6766dbbc19e1771b7a5bf74b9f99887e8c28a9/catalog.json) contains the AI family variants `native`, `tagged`, `subject`, `knowledge`, `routed`, `passage` and `identity`; it does not currently contain `sections` or `sections-v2`. The [server](https://github.com/Afloat16/agent-memory-benchmark/blob/da6766dbbc19e1771b7a5bf74b9f99887e8c28a9/src/memory_bench/server.py) returns the static catalog when present, so registry changes alone do not update this metadata.

For the new provider, add `providers["ai-memory-book"]["variants"]["sections-guarded"]` with its exact key, accurate final description and `kind: "local"`, preserving all existing catalog entries. The existing omissions are recorded here; no speculative catalog repair was performed.

## Result layout, measured costs and publication hazards

The future raw official CLI output is `outputs/legalbench-rag/ai-memory-book-sections-guarded/retrieval/mini.json`. Its publication artifact is the same path ending in `.json.gz`; the manifest's `path` field keeps the `.json` suffix because the server serves compressed artifacts transparently. With exactly one new successful result, the manifest would have **96 rows**, retaining the previous 95 verbatim.

The new row must retain the **neutral-filename** LegalBench-RAG mini profile: 714 original documents, all 776 questions, retrieval mode, `score_type: "recall@5"`, and no category filter. Keep `AMB_LEGALBENCH_NAMES` unset. The [catalog's protocol note](https://github.com/Afloat16/agent-memory-benchmark/blob/da6766dbbc19e1771b7a5bf74b9f99887e8c28a9/catalog.json) explicitly states neutral names, five results and a 4096-token search budget.

All scores, positive-overlap counts, ingestion time, retrieval time and rendered context-token averages must come from the **new official run**. The [retrieval mode](https://github.com/Afloat16/agent-memory-benchmark/blob/da6766dbbc19e1771b7a5bf74b9f99887e8c28a9/src/memory_bench/modes/retrieval.py) times the actual provider call; its logging overhead therefore participates in the observed time. The [runner](https://github.com/Afloat16/agent-memory-benchmark/blob/da6766dbbc19e1771b7a5bf74b9f99887e8c28a9/src/memory_bench/runner.py) counts the rendered context, including its framing. This field must not be substituted with the plain joined-excerpt token-budget count. Old v2's 58.4 ms and 3434.5 tokens are not new guarded-run measurements.

The [publication CLI](https://github.com/Afloat16/agent-memory-benchmark/blob/da6766dbbc19e1771b7a5bf74b9f99887e8c28a9/src/memory_bench/cli.py) removes `raw_response`, recomputes rounded row averages, compresses the result, then rebuilds the result manifest from local `.json.gz` files. There are two concrete traps:

1. Running it against a sparse or partial outputs checkout can drop the existing 95 manifest entries. Packaging must bind the current manifest and old blobs, then verify every old row/file remains unchanged.
2. Its custom-root assignments use `OMB_ROOT`/`OMB_OUTPUT_DIR`, while the server reads `AMB_ROOT`/`AMB_OUTPUT_DIR`. Default repository paths may work, but custom-output-root behavior must not be assumed. Resolve actual paths before packaging instead of broadening this provider update into an unrelated CLI change.

The old [AI_MEMORY_BOOK_V2_PACKAGING.json](https://github.com/Afloat16/agent-memory-benchmark/blob/da6766dbbc19e1771b7a5bf74b9f99887e8c28a9/AI_MEMORY_BOOK_V2_PACKAGING.json) records removal of 776 null `raw_response` fields and preservation of every other field. The new run needs its own `AI_MEMORY_BOOK_GUARDED_PACKAGING.json`, proving its actual transformation and preserving immutable raw official evidence separately. The existing v2 packaging record must not be overwritten.

## Submission rules and external limits

The inspected official tree contains no dedicated CONTRIBUTING, SUBMITTING or AGENTS document. [CLAUDE.md](https://github.com/hindsightai/agent-memory-benchmark/blob/d0c47a0b5d84e06ffe4df0ebba1bee13d04c04b1/CLAUDE.md) directs the `uv run amb` entrypoint and references an `/open-memory-benchmark` living-documentation skill; that named skill is not present in the inspected tree or this session's available skills. No additional unseen contribution policy was inferred. The [official README](https://github.com/hindsightai/agent-memory-benchmark/blob/d0c47a0b5d84e06ffe4df0ebba1bee13d04c04b1/README.md) emphasizes reproducible scoring and recorded cost/time.

The existing submission keeps native `_store` data local. New evidence should contain the required audited receipts and provenance, without adding those store files to the upstream result commit. The deployed website [excludes outputs from Vercel deployment](https://github.com/Afloat16/agent-memory-benchmark/blob/da6766dbbc19e1771b7a5bf74b9f99887e8c28a9/.vercelignore) and uses Blob fallback. A fork artifact/manifest change or an open PR is not proof of live publication. Blob upload and maintainer publication were not attempted.

The comparable current neutral-filename Hindsight row is **87.2240702884%**. The newly audited source replay is **86.7252042272%**, still **0.4988660611 percentage points below** that reference and not yet a completed new official-provider result. The 94.9661542269% filenames profile exposes different information and must not be mixed into that comparison. No first place, accepted result or website rank is established here.

After the official validation succeeds, append a new documented stage to `AI_MEMORY_BOOK.md`, preserve its historical stages and negative outcomes, and update **the existing PR112** using its current head as the expected base. Re-read the branch head before any later write. This review creates no permission to change scores, publish a new result, upload to Vercel or create another PR.

`review.json` contains the complete source URLs, immutable Git blob identities, exact existing result rows and the conditional minimal path list. This directory's manifest fixes this review and document without changing any external artifacts.
