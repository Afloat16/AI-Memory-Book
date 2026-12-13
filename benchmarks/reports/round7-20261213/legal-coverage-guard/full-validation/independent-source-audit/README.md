# Independent full original-source audit

**PASS:** all 776 saved outputs match the independently reconstructed source-occurrence guard, original-source excerpt boundaries and actual token budgets. Independently reaggregating the saved official outcomes reproduces all six preregistered historical-regression gates. This audit performed **zero retrieval, window-selection, guard, official-scoring or model-inference calls**.

The audited full plan is SHA256 `6faa8b6d65bdba2013b3966d059f7e0534551e1ac213ebcff4c9f276c08dc6f5`, published in source commit `4b7108b0dbcbe7a7f51d8e10c3f9cd24590a580e`. The completed full result summary is SHA256 `2306a53bf4a92fc99757ba4fae25c9425131512e1774626706d021560cf3c954`. The audit independently verified that the published commit contains that exact plan, and checked frozen project/upstream/setup/data/runtime files before and after its own run.

## Original-source verification

The auditor loaded the 714 original documents and 776 original questions using the frozen upstream loader. Every original content hash matches the recorded document receipts; all filenames are neutral. Every fresh baseline row exactly equals historical v2, and both baseline/candidate 267-question development subsets exactly reproduce their previously frozen rows.

For each query, the auditor scanned the complete original document for whole words and exact printed numbers, then filtered complete intervals contained in baseline excerpts. It reused only the pinned v2 lexical normalization and source-hint parser. It did not call the guard implementation, router or window selector. All independently reconstructed anchor intervals/types/values and recorded retention flags match exactly.

- **36,616 protected query-term occurrence records**, counted per query rather than globally deduplicated document positions.
- **0 numeric anchor occurrences and 0 questions with numeric anchors.** Numeric protection remains covered by synthetic contracts, without measured contribution in this full benchmark cohort.
- The raw adaptive allocations omit **1,083** protected lexical records. The guard's final allocations omit **0**.
- **512 adopted allocations**, **264 fallbacks**: 245 missing-occurrence cases and 19 no-anchor cases.
- **238 changed span lists**. Adoption is not equivalent to changing an output: 274 adopted allocations already equal v2.
- Baseline, adaptive and final allocations all contain at most **5 valid, contiguous, nonoverlapping original-source excerpts**. All three sets were independently tokenized from original text, joined with the original separator. The actual maximum is **4096 tokens** for each set, matching the limit. Recorded baseline/final token counts match actual counts for every row.
- Every unchanged final span list also has the exact unchanged complete official outcome row; no scoring change is attributed to identical source output.

`source-checks.jsonl.gz` contains one audit row for every question, including original source hash, reconstructed-anchor digest, counts by kind, adoption/fallback reason, actual baseline/adaptive/final tokens, interval changes and saved score difference. It contains no original document body or newly generated score.

## Independent outcome aggregation

Scores below are mean character-overlap coverage, expressed as percentages. The audit binds and reaggregates the saved official outcomes; it does not re-run gold-span scoring.

| Population | Fresh/historical v2 | Guard frontload | Change, percentage points | Wins / losses / ties |
| --- | ---: | ---: | ---: | ---: |
| All 776 | 86.4070644794% | 86.7252042272% | +0.3181397479 | 17 / 15 / 744 |
| Fixed development 267 | 87.7852663197% | 88.0729861318% | +0.2877198121 | 6 / 8 / 253 |
| Historical other 509 | 85.6841177380% | 86.0182145052% | +0.3340967672 | 11 / 7 / 491 |

Each complete benchmark group has 194 questions:

| Full group | Fresh/historical v2 | Guard frontload | Change, percentage points |
| --- | ---: | ---: | ---: |
| PrivacyQA | 88.8871615802% | 88.9295254495% | +0.0423638693 |
| ContractNLI | 89.1752577320% | 89.1752577320% | 0 |
| MAUD | 81.7094668588% | 81.9473014464% | +0.2378345876 |
| CUAD | 85.8563717465% | 86.8487322811% | +0.9923605346 |

The six fixed gates pass: overall strictly improves versus fresh and historical v2, all four complete groups are nondecreasing versus each reference, and the overall 509 mean is nondecreasing versus each reference. The auditor independently recomputed all conditions at the frozen tolerance of `1e-12`.

### Material regressions remain visible

Within the **509 historical subset**, PrivacyQA's 122 questions decrease from **93.7570310043% to 93.6880245008%**, a decrease of **0.0690065035 percentage points**. The original full plan did not require each 509 subgroup to be nondecreasing; it required all complete 194-question groups and the overall 509 mean. This observation is disclosed without changing the gate after seeing results.

All **15 individual losses** are independently enumerated in `audit.json`, with before/after scores and source spans, deleted baseline character counts and protected-anchor counts. Eight are previously known development losses and seven belong to the historical 509 subset. The largest saved decrease is **47.9522184300 percentage points** in one MAUD question (`maud-430`). All fifteen keep the defined protected query occurrences while removing other baseline source characters. Query-term protection therefore does not guarantee complete relevant-evidence preservation or per-question nonregression. The audit did not inspect gold spans to infer a semantic cause for these losses.

## Scope and immutable artifacts

All 776 questions were already historically exposed; the 509 subset is not a hidden or independent holdout. This is a historical regression and source-integrity result, not an unseen-data generalization claim or official leaderboard placement.

The experiment is source-ranker replay using an unchanged official scorer. Both the experiment and this audit retain `promotion_authorized: false` and `official_cli_and_native_store_validated: false`. A successful result still needs the separately frozen persisted-provider/native-store and official-CLI validation before a submitted-score or default-provider promotion.

The completed 267 audit and full-preparation audit were not modified. This new directory contains:

- `audit_source.py`: independent full-source auditor, authored before opening completed full outcomes and executed only after the full and saved-row audit processes ended.
- `audit.json`: input/source/runtime bindings, independently reconstructed guard, all three population summaries, all six gates and all 15 losses.
- `source-checks.jsonl.gz`: complete 776-row source/token checks, deterministic gzip with no source body text.
- `README.md`: findings, material subgroup/individual regressions and scope.
- `publication-manifest.json`: hashes and byte sizes for the other four immutable files.

The audit source SHA256 is `1be7e2237e979ceacc6cd24a2cbbe320476139ce6408600db720a2d78cb52cd9`. Its report SHA256 is `1a429b5f5e104bc36746b93fea1283ed15150c50f8a22d110f18e89855f40958`; the per-query checks SHA256 is `fdabd8a7199b271ffa5af6f0a6ce7ccf7974108a71436fbd214439fc983fd7ff`.
