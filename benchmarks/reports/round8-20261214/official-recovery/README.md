# Recovery of completed Round 7 official validation

## Result

The previously pending [official workflow 49075657672](https://github.com/Afloat16/AI-Memory-Book/actions/runs/49075657672) completed successfully on 2026-12-13. Its exact source was `fee80a8d0cc390a18d81fb9b25e6bb345bb0da32`. No new benchmark run, model call, workflow rerun or external write was performed during this recovery.

The original hosted completion status is **PASS_FRESH_OFFICIAL_CLI_STORE_RESPONSE_PARITY**. Both hosted audits passed:

- **PASS_ALL776_ACTUAL_OFFICIAL_RESPONSES**: all 776 score, correctness, reason, route, source spans, joined-token counts and complete guard receipts match the separately frozen full replay.
- **PASS_COMPLETE_ACTUAL_NATIVE_STORE**: all 714 native sessions and original-source directory contents were read in the actual persisted databases and compared to the complete original sources. All 714 content receipts are byte-identical to the frozen historical source receipts.

The independent local receipt verifier now passes **55,941 data assertions**. These are integrity/arithmetic/receipt assertions, not 55,941 unit tests. It checks exact ZIP bytes, inventory hashes, lossless gzip identities, all frozen rows/guards, actual response rendering, source mappings, occurrence predicates, complete loss inventory and every partition aggregate.

## Measured official result

| Measure | Actual value |
|---|---:|
| Original documents | 714 |
| Queries | 776 |
| Mean marked-character recall at 5 | 86.72520422724045% |
| Previous v2 mean | 86.40706447935782% |
| Change | +0.318139747883 pp |
| Per-question wins / losses / ties | 17 / 15 / 744 |
| Positive overlap | 703 |
| Complete marked-character coverage | 538 |
| Actual ingestion time | 50,792.3 ms |
| Actual mean retrieval time | 90.2 ms |
| Mean official rendered context tokens | 3,435.6 |
| Maximum joined-excerpt tokens | 4,096 |
| Maximum rendered context tokens | 4,172 |

The 4,096 limit applies to joined original-source excerpts. Official headings and identifiers add rendered tokens. The published timing includes actual provider receipt logging. It is not a controlled performance comparison against old v2 timing.

All four complete 194-question group means are nondecreasing. Historical other509 mean improves from 85.684117737969% to 86.018214505213%. The historical509 PrivacyQA subgroup still declines by 0.069006503481 percentage points; all 15 individual losses remain preserved. These are repeatedly exposed historical data, not a new hidden holdout.

The guard has 512 adoptions, 264 fallbacks and 238 changed span lists. All 36,616 recorded protected lexical occurrences remain covered. The unguarded proposal would omit 1,083. No numeric query anchors occur in this cohort.

## Original artifact identity

- Artifact ID: `16659877211`
- ZIP: `round7-legal-official-49075657672.zip`
- Size: **4,658,592 bytes**
- GitHub-reported and locally verified SHA256: `3d001e097f8f45eb21f105d2a95c3edd9b837b4584d34e92888b2ace9b4d47c2`
- 29 unique files; 27 declared inventory entries plus the inventory and `SHA256SUMS`.
- Plan SHA256: `2caa319a2455f8e10159c60d17ce3747be79b2f7e8a3d5a32128c8ac5f535a91`
- Original official result SHA256 after decompression: `899a113f5a76bb1799126022c7beddb58b938e780a5c2a6153430767de430080`

`extracted/` contains the unchanged archive members in the working audit directory. To avoid committing duplicate compressed evidence, the published recovery bundle retains only the ZIP; the verifier reconstructs `extracted/` after checking the pinned ZIP digest and safe paths when it is absent. `reference/` contains five frozen reference files read at the exact source commit and verified against the original plan. `reference-provenance.json` preserves their Git blob IDs.

Run the local verifier with:

```sh
python benchmarks/reports/round8-20261214/official-recovery/verify_receipts.py \
  benchmarks/reports/round8-20261214/official-recovery
```

It writes `independent-receipt-audit.json`. `audit.json` is an exact convenient copy of this completed result. One initial verifier-development error is disclosed in `initial-auditor-error.json`: its newly authored ZIP member count mistakenly said 30 rather than the actual 29. Only this local auditor was corrected; original evidence and frozen scientific files were untouched.

## Scope limits

The actual ~862.6 MB native SQLite file, ~109.0 MB directory database and full corpus cache were deliberately **not** included in the original artifact. Their direct original-content audit ran successfully in the hosted job; the exact audit code, logs, hashes and all 714 original-content receipts are retained. This recovery verifies those receipts but does not claim a second direct read of those absent databases.

The local receipt verifier also does not re-tokenize text or re-run the official scorer against a newly loaded original corpus. Those checks are evidenced by the preserved complete hosted response audit. It independently recomputes saved-row arithmetic and frozen parity with the unchanged original artifact.

## Exact original corpus for a subsequent separately declared experiment

The public URL is pinned by the original AMB loader and official LegalBench-RAG download:

https://www.dropbox.com/scl/fo/r7xfa5i3hdsbxex1w6amw/AID389Olvtm-ZLTKAPrw6k4?rlkey=5n8zrbk4c08lbit3iiexofmwg&st=0hu354cq&dl=1

- Archive size: **90,591,976 bytes**
- SHA256: `27431be37db9b1db23f8ab790a42d076adb1f72d7f9e7562e36a10573405f88d`
- ZIP members: 725; the one known empty root directory marker `/` is skipped. Other paths must remain within the cache destination.
- Environment variable: `AMB_KNOWLEDGE_CACHE`
- Extraction directory: `<cache>/legalbench_rag`
- Keep `AMB_LEGALBENCH_NAMES` unset for neutral filenames.
- Fixed official AMB upstream commit: `100c6c0725645b2a3199bf972fb0ad42ded1d0bd`

Lightweight retrieval setup is already recorded in project files `benchmarks/reports/amb-20261210/retrieval-requirements.txt`, `upstream-constraints.txt` and the disclosed `optional-imports.patch`. Exact public download and dataset identity checks are implemented in the original `official-validation/host.py` function `prepare_public_corpus` and `audit_common.py` function `load_originals`. Do not run the original frozen one-shot host merely to populate a cache; a new experiment should have its own explicit preparation and provenance.

The four benchmark JSON digests are in `extracted/plan.json` under `benchmark_data_hashes`. The plan also pins all714 corpus-content receipts and the original776 query/gold/order identity.

## Existing submissions

The read-only current checkpoint is in `external-pr-checkpoint.json`. On 2026-12-14, all three existing external PRs remained open and unmerged:

- [AMB PR #112](https://github.com/hindsightai/agent-memory-benchmark/pull/112), fork head `da6766dbbc19e1771b7a5bf74b9f99887e8c28a9`.
- [MemOS PR #129](https://github.com/Markgatcha/memos/pull/129), fork head `cf9b35ac24189c5580caf596225e25aa8105b355`.
- [PrecisionMemBench PR #22](https://github.com/tenurehq/precisionMemBench/pull/22), fork head `58c306f402adc949800de6930afb50c056df6a1a`.

This completed official-provider transfer permits preparing a concrete update to the existing AMB submission under the user's current authorization. It does not itself update that submission, merge a PR or establish organizer acceptance/rank. The organizer's current comparable neutral-filename reference must be rechecked before any ranking statement.
