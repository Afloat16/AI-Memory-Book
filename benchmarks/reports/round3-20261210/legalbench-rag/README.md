# Public long-document retrieval development

The selected optional provider combines SQLite Porter normalization with section headings, heading openings, and density of matching blocks inside a requested excerpt. Density grows smoothly only when a document is long relative to the context budget. The original glossary, term weights and definition detection remain visible in the dependency. A directory fallback recognizes a unique document supported by at least two distinct uppercase initialisms found in its opening text. Source IDs and filenames do not enter scores.

The fixed grouped development partition covers 267 questions about 23 documents, while the full corpus of 714 documents remains searchable. The check partition covers the remaining 509 questions. Current development did not inspect its questions, labels or results. Earlier public aggregate evidence had already been observed in the prior round. The split file and final sources are hashed in `freeze.json`.

The control scored 76.0476% on development. The selected provider scored 87.1043%. Per-group development was 80.4177% PrivacyQA, 100% ContractNLI, 82.1274% MAUD and 85.5072% CUAD. The per-query file and complete development iteration history are retained. No model or embedding service is used.

After selecting and freezing this candidate, the full fresh official run scored **85.8009%** across all 776 questions, compared with the earlier provider's **78.4196%**. The 509-question check scored **85.1171%**, up from **79.6638%**. Independent replay and all 714 native session content checks passed. See `full-report.md`, `full-comparison.json`, `full-source-audit.json` and `full-store-audit.json`. No ranking changes followed check access.

`ai_memory_book_sections.py` implements the AMB provider `ai-memory-book-sections`. It inherits the original document-scoped ingestion routine and obtains text through `MemoryBook.get_session`. The provider reads only document contents and the request, routes to one scoped source, and returns at most k disjoint contiguous exact source slices under the joined cl100k_base budget. It logs the actual source coordinates for each query. `test_sections.py` contains six synthetic contracts, including cache eviction after 65,536 distinct tokens. `audit_sections.py` rebuilds the scoped directory, reruns ranking and the original scorer, and checks all source coordinates, response rendering, complete query order and aggregate metrics. The complete fresh AMB run and audit are finished; publication remains a separate parent task.

A post-freeze review found that cache eviction removed requested existing words before they could be normalized again. The fix recalculates all requested tokens after clearing. It changes no ranking parameters, and the repeated development run is identical query by query. The earlier freeze remains in `freeze-pre-cache-fix.json`.

The frozen provider is copied exactly to `benchmarks/amb_sections_provider.py`; its original copy remains here to verify the freeze. AMB's published provider and registry must match that copy. From the core repository root, reproduce the selected run in a new working directory using:

```bash
bash benchmarks/replay_sections.sh /path/to/new-sections-replay
```

The script fetches pinned AMB and core revisions, installs the existing constrained retrieval dependencies, checks frozen bytes, runs the six synthetic contracts, and performs complete fresh ingestion and retrieval. It then requires exact agreement with the stored 776-question source audit and the content digest of all 714 native sessions. `portable_audit_store.py` only supplies fresh replay paths to the preserved original `audit_store.py`. The original frozen `audit_sections.py` is unmodified and imports the identical adjacent provider file. Historical development scripts retain their original workspace assumptions; the replay script is the portable entry point.

Before publication, replace the script's `__AMB_COMMIT__` placeholder with the reviewed AMB commit. The script refuses to create a replay directory while the placeholder is unpinned. The stored local validation covers source bytes, the six integrated contracts, shell syntax, this refusal, and the portable store audit. A clean network replay must be checked after the AMB commit is available.

The private stored corpus and receipt text should stay local. Publish standard AMB result artifacts and source/audit receipts appropriate to the upstream rules.
