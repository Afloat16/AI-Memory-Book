# Independent Legal coverage-guard development audit

This audit passes for the frozen 267-question development run. It independently reconstructs the protected occurrence intervals from the original documents and checks the complete saved allocations. It does not perform retrieval, window selection, guard execution, official scoring, or model inference.

The development plan is SHA256 `22509af90dad18740a8a1f653ca61a1dfdeb5eb64a58ceb3ad2b07cfdadf3ac2`; its result summary is SHA256 `c6a5d8e4bf13199a2fb0651f4c5d93d779bffa8edc972d49c6b2757d887626d3`. The original plans, scripts and result files were not changed by this audit.

## Independently verified facts

`audit_source.py` loaded the original 714 documents and 776 questions, verified every document against the existing content receipts and checked neutral filenames. It then used only the already-selected 267 development rows. The fresh baseline archive equals the historical v2 development archive in every field, including query order, route, original source spans, actual token count, correctness, score and reason.

For each baseline allocation, the auditor scanned the **complete original document**, matched whole original word/number occurrences, and only then filtered for full interval containment in baseline excerpts. It reused the pinned v2 lexical normalization but did not call the coverage-guard implementation. Every independently reconstructed occurrence, its type/value/coordinates, and its retention flag equals the saved receipt. The audit also recounted the joined original-source excerpts with `cl100k_base`, verified valid original-source coordinates and nonoverlap, and confirmed the limits of 5 excerpts and 4096 tokens.

There are **14,359 per-query protected lexical occurrence records** for each candidate. This is not a count of globally distinct document positions. The cohort contains **zero protected numeric occurrences**, so the observed development improvement must not be attributed to the numeric rule; that rule is only covered by the existing synthetic contracts.

| Saved policy | Mean character-overlap score | Wins / losses / ties | Frozen four-group decision |
| --- | ---: | ---: | --- |
| Exact v2 baseline | 0.8778526631968395 | Reference | Reference |
| `guard-frontload-150` | 0.8807298613177945 | 6 / 8 / 253 | Eligible; selected |
| `guard-sqrt-relevance` | 0.8812357466487704 | 7 / 7 / 253 | Rejected; MAUD decreases |

The frontload gain is 0.0028771981209550603, or **0.2877198121 percentage points**. All four group means are nondecreasing. The higher overall sqrt mean does not override its failing MAUD group.

| Group | Exact v2 | Guard frontload | Guard sqrt |
| --- | ---: | ---: | ---: |
| privacy_qa | 0.8063543838930447 | 0.8086651316816537 | 0.8144037946863407 |
| contractnli | 1 | 1 | 1 |
| maud | 0.8328789459824159 | 0.8354701917989947 | 0.8305813081220222 |
| cuad | 0.8693577930322747 | 0.8758454651175626 | 0.8758533796407126 |

## Actual guard behavior and its limits

Frontload adopts the adaptive allocation in 161 questions and falls back in 106: 100 because an adaptive allocation omits at least one protected baseline occurrence, and 6 because the baseline has no qualifying occurrence. Only 86 span lists change; the other 75 adopted allocations already equal v2. Before the guard, the adaptive allocations omit 476 protected lexical records. The final chosen allocations omit zero. Sqrt adopts 168, falls back in 99 (93 missing-occurrence cases and 6 no-anchor cases), changes 93 span lists, and eliminates its 341 missing protected records.

The guard chooses one complete allocation. It never unions baseline and adaptive spans or increases the output budget. Source inspection found no IDs, categories, gold spans, answers, filenames or internal document IDs passed into the guard/allocation functions. Query IDs and group labels are attached by the outer harness for saved-row joining, scoring and the fixed aggregate gate. Existing source routing and caller scope are unchanged.

All **eight frontload loss rows** remain in `audit.json`. Each was adopted, retains all defined protected occurrences, and deletes other baseline source characters. This demonstrates the scope of the guarantee: preserving normalized query-word occurrences does not preserve every relevant source span. The audit did not read gold spans to infer a per-loss semantic cause and does not claim that the guard ensures nondecreasing per-question quality.

All 267 questions are exposed, post-diagnostic development data. The larger historical 776/509 populations are exposed as well. These results support candidate selection under the recorded rules, not unseen-data generalization or an official leaderboard position. Source-ranker replay also does not establish a fresh persisted-provider/native-store/official-CLI result.

## Files and execution boundary

- `audit_source.py`: independent original-source interval and token reconstruction; no guard/retrieval/scorer calls.
- `audit.json`: complete reconstructed decisions, aggregates, all loss rows and bound source/result digests.
- `verify_pins.py` and `source-pins.json`: independent check of seven upstream source files, two disclosed optional-import setup files, four original benchmark JSON files, and the unchanged 25-file frozen development inventory.
- `full-preparation-audit.json`, when present: a separate static review of the newly frozen full-stage preparation. Its presence is not a full execution, result, publication authorization or promotion.

The independent original-source audit used the existing isolated environment with `AMB_LEGALBENCH_NAMES` unset and the existing original corpus cache. No model inference, new installation, retrieval or official score recomputation was performed. It loaded original questions/documents only to validate recorded source intervals and actual excerpt token counts.

The full preparation is separately owned and frozen. Its saved-row audit checks receipt consistency, aggregate metrics and recorded budgets; it is not a second independent reconstruction of every full-corpus anchor or token count. The full runner is responsible for its own immediate source boundaries, nonoverlap, joined-token count and original-content checks. Any successful historical regression still requires a separate persisted-store/official-CLI validation before promotion.
