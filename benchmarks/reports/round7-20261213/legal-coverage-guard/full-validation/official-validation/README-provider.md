# Portable guarded provider preparation

The opt-in provider is `ai-memory-book-sections-guarded`, class `AIMemoryBookSectionsGuardedProvider`, family `ai-memory-book`, variant `sections-guarded`. Its adapter version is `session-sections-guarded-v1` and its only policy is `guard-frontload-150`. The default v2 provider is unchanged.

The code explicitly calls its own pure core from `retrieve`; it does not monkeypatch v2 or another provider's window function. It follows the existing source router and caller scope, reads original text from a real persisted MemoryBook session when loading a source into the per-instance cache, verifies exact equality with the ingested document, and preserves original source coordinates. Existing `prepare()` clears the cache and requires fresh ingestion. Selected excerpts are rechecked for valid bounds, nonoverlap, result count and exact joined-token budget before return.

## Portable module layout

| Canonical new project source | Install unchanged in AMB |
|---|---|
| `benchmarks/amb_sections_guarded_core.py` | `src/memory_bench/memory/ai_memory_book_sections_guard_core.py` |
| `benchmarks/amb_sections_guarded_provider.py` | `src/memory_bench/memory/ai_memory_book_sections_guarded.py` |

Both use absolute standard-package imports. The existing `ai_memory_book_sections_v2.py` source must be present with SHA256 `8773283ef97feee25842b5ea3b7897a2ea866ebb1cfbdd717d728300d4092efb`. It already exists in the external PR112 packaging; an identical new file was added to this local pinned upstream runtime for integration checks. No existing frozen upstream file was modified.

Production code has no report-path imports, dynamic loaders or `sys.path` mutation. The reference contract test alone loads the preserved frozen report implementation to compare exact results. `PORT.json` documents the portability adaptations and their evidence; the new portable core is not described as byte-identical to the earlier report implementations. The canonical new files and their installed AMB copies **are** byte-identical.

## Completed checks

All **9 synthetic contracts passed** using the native backend and real temporary MemoryBook stores. These include9 window and6 direct guard cases with exact frozen span/receipt equality; actual persisted-source reads;5-result/4096-token bounds; zero/tiny/Unicode caller budgets; scope and external-ID isolation; ID/filename/context/category metadata invariance; complete append-only retrieval logs; cache reset and query-history isolation; and rejection of persisted/source mismatch. Temporary synthetic stores were cleaned after use. No benchmark data or model inference was used.

`run_official.py run --help` also imports and exits successfully through the actual unchanged CLI. It only registers this one portable provider, then calls the original CLI app. This check did not ingest data, retrieve or score benchmark questions.

Contract report SHA256: `53abf19265848e71268413ba67fc8e348c5733d7b880e5516ea3b9d35ca3b28a`.

## Interfaces for independent auditing

The portable provider exports `_parts`, `_route`, `_project`, `_index` and `_windows(text,index,question,k,budget,counter)`. The last returns final guarded spans. `provider_raw` preserves `selected_source_spans`, `project`, `session` and `passage_query`, and includes `guard_policy` plus the complete source-only receipt under **`guard`**. Receipts expose no gold input. Caller scope remains distinct from benchmark label or ID-based selection.

The reference for the upcoming official validation is `../results/guard-frontload-150/queries.jsonl.gz`, with all776 original rows. The corresponding summary SHA256 is `2306a53bf4a92fc99757ba4fae25c9425131512e1774626706d021560cf3c954`. The portable provider has **not** yet run that official full evaluation.

## Pending root-controlled official freeze

Root will combine this source/contract receipt with the independently prepared host/workflow/official-response/store audits into one official plan and execution freeze. This directory does not introduce a competing integration plan. No official full run or workflow dispatch is authorized merely by these preparation artifacts.

After root publishes and authorizes the combined freeze, the CLI invocation is:

```bash
python run_official.py run --dataset legalbench-rag --split mini \
  --memory ai-memory-book-sections-guarded --name ai-memory-book-sections-guarded \
  --output-dir <fresh-output-directory>
```

The output directory must be fresh. Do not pass category/query/document limits, oracle, skip-ingestion, skip-retrieval, skip-answer, only-failed or resume flags. The dataset's unchanged CLI protocol chooses retrieval mode automatically. Expected result: `<fresh-output-directory>/legalbench-rag/ai-memory-book-sections-guarded/retrieval/mini.json`; expected store: `<fresh-output-directory>/legalbench-rag/ai-memory-book-sections-guarded/_store/mini/all/`.

Promotion requires exact comparison of all776 score/correct/reason/route/spans/tokens fields and full guard receipts against the frozen replay, plus actual714-document native-store/source audit. Any mismatch must be preserved and blocks promotion. Historical exposure and the509 PrivacyQA subgroup decrease remain disclosed in the prior full result.
