# Full historical regression result: source occurrence coverage guard

## Decision

**PASS of the separately frozen historical regression gate.** `guard-frontload-150` improves complete776 character recall from **86.407064479358% to 86.725204227240%**, a gain of **0.318139747883 percentage points**. All four complete group means are nonregressing. The historical509 mean also improves. All six predeclared fresh/historical comparisons pass.

This result permits preparation of the next independent native-store/provider and official CLI validation. It does **not** authorize a default-provider promotion, an external submitted score or a claim of a leaderboard rank. All776 inputs were already exposed historically; this is not an independent holdout or new generalization evidence.

| Complete group | Questions | Fresh/historical v2 | Guard | Delta |
|---|---:|---:|---:|---:|
| privacy_qa | 194 | 88.887161580157% | 88.929525449503% | +0.042363869347 pp |
| contractnli | 194 | 89.175257731959% | 89.175257731959% | +0.000000000000 pp |
| maud | 194 | 81.709466858773% | 81.947301446360% | +0.237834587587 pp |
| cuad | 194 | 85.856371746543% | 86.848732281140% | +0.992360534597 pp |

Across776 questions, there are **17 wins,15 losses and744 ties**. Complete gold coverage increases from534 to538 questions; positive overlap remains703. All15 losses are retained with complete before/after spans, scores and reasons in `results/guard-frontload-150/losses.json`.

## Development and historical509 partitions

The267 development rows of both the candidate and baseline exactly reproduce every field of their already frozen development results. Their observed mean remains88.07298613177945% versus87.78526631968395%, with6 wins,8 losses and253 ties.

The509 historical non-development mean increases from **85.684117737969% to 86.018214505213%**, or **0.334096767244 percentage points**, with11 wins,7 losses and491 ties.

| Historical509 subgroup | Questions | Fresh/historical v2 | Guard | Delta |
|---|---:|---:|---:|---:|
| privacy_qa | 122 | 93.757031004266% | 93.688024500785% | -0.069006503481 pp |
| contractnli | 126 | 83.333333333333% | 83.333333333333% | +0.000000000000 pp |
| maud | 137 | 81.052748748191% | 81.281725455033% | +0.228976706842 pp |
| cuad | 124 | 85.247028770996% | 86.433353279985% | +1.186324508990 pp |

The historical509 PrivacyQA subgroup decreases by **0.069006503481 percentage points**. The frozen509 gate concerns its overall mean, while the four per-group non-regression gates apply to the complete194-per-group776 cohort. The declared gates all pass, but this result must not be described as an improvement in every historical subgroup or every question. There is no post-result change to the gates.

## Control, source and runtime evidence

Fresh v2 was run on all776 questions **before the candidate**, and every complete row exactly matched the historical full v2 reference. The original714 document content hashes and neutral filenames were verified. Both outputs retained at most5 nonoverlapping contiguous original-source excerpts and at most4096 joined `cl100k_base` tokens.

All frozen project source/evidence, upstream scorer/setup, benchmark-file and actual runtime identities matched before and after the run. `runtime-before.json` and `runtime-after.json` equal the frozen runtime identity, including native extension/C/header inputs, tiktoken implementation and cl100k encoding table, built-in SQLite/interpreter, and unchanged official scorer file/method. The temporary upstream `.git` remains absent; source identities use SHA256 and the disclosed optional-import patch.

The native backend was imported and verified, but this execution directly calls the original source ranker and unchanged official `score_retrieval`. It does not perform persisted-store ingestion or the complete official CLI workflow. Those next-stage checks remain necessary.

## Guard behavior

The guard adopts the frozen adaptive allocation for512 questions and returns exact v2 for264. The fallbacks comprise245 questions that would lose baseline query occurrence intervals and19 with no baseline query anchor. Only238 questions have span lists that actually differ from v2;274 accepted allocations already equal v2.

All **36616** protected baseline lexical occurrence intervals remain covered in the final output. The unguarded allocation would omit1083 of them. There are **0 protected query-number occurrences** in the complete776 cohort, so numerical protection has only synthetic-contract validation and no benchmark gain is attributed to it.

All776 per-question source-only guard receipts are saved. They include baseline/adaptive spans, query stems/numbers, every protected character interval, retention flags, adoption/fallback reason and counts. Gold is not passed into the guard. Query/document IDs and group labels serve only unchanged scoring and after-selection audit/partition joining.

## One authorized execution and audits

- Published source: `4b7108b0dbcbe7a7f51d8e10c3f9cd24590a580e`; tree `b88250f14997750e16d654afeec55f98f9ba0a16`.
- Frozen plan: `6faa8b6d65bdba2013b3966d059f7e0534551e1ac213ebcff4c9f276c08dc6f5`.
- Full process started `2026-12-13T05:44:05.043302+00:00` and ended `2026-12-13T05:47:44.672542+00:00`, exit code0. Actual process wall time **219.629s**; measured evaluation loop **207.126s**.
- Frozen saved-row audit started `2026-12-13T05:48:10.123039+00:00` and ended `2026-12-13T05:48:11.004501+00:00`, exit code0, wall time **0.881s**.
- `full-run.log` and `audit-run.log` preserve complete stdout/stderr. Execution receipts retain exact commands, selected environment, UTC timestamps and exit codes.
- There was one authorized full baseline/candidate process and one frozen saved-row audit. No frozen file was modified, no candidate was added, and no score-driven retuning or rerun occurred.

The frozen `audit_full.py` independently reconstructed every aggregate, all six gate decisions,15 complete loss rows and all recorded guard interval predicates. It passed. Its scope is saved-row/interval auditing: it does not independently reconstruct the entire anchor set from original full text or retokenize excerpts. The separate external original-source/token audit is tracked independently and is not implied by this audit's result.

## Artifact identity

| Artifact | SHA256 |
|---|---|
| `results/summary.json` | `2306a53bf4a92fc99757ba4fae25c9425131512e1774626706d021560cf3c954` |
| `results/independent-audit.json` | `9514d8721bf5f518504c6ee5ac8c0794066f3cef1868f349c900de098e84d9fb` |
| `full-run.log` | `da426e0afa2dce58ce3328ff4dcff96da9e301bebc93d4c41803d103d234f75f` |
| `audit-run.log` | `9514d8721bf5f518504c6ee5ac8c0794066f3cef1868f349c900de098e84d9fb` |

`result-files.json` lists this execution's new result/log/receipt artifacts, excluding itself and the independently managed external audit directory. The original preparation publication manifest and all prior267/unguarded experiment manifests remain unchanged.
