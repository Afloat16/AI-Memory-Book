# Legal source occurrence coverage guard: post-diagnostic development

## Decision

`guard-frontload-150` is the only candidate that passes the predeclared development gate. It improves the fixed267 mean and does not reduce any of the four group means. `guard-sqrt-relevance` has a higher overall development mean but fails the MAUD non-regression requirement and remains rejected. No full776/509 evaluation, default-provider change, external submission or score promotion was performed by this experiment. The passing candidate must wait for root to freeze a separate complete historical regression stage.

The two preceding unguarded allocation failures in `../legal/` remain rejected under their own original plan. Their source, plan, scores and decision have not been changed.

| Policy | Fixed267 mean | Delta vs v2 | Wins/losses/ties | Decision |
|---|---:|---:|---:|---|
| baseline | 87.7852663197% | +0.0000000000 pp | 0/0/267 | control |
| guard-frontload-150 | 88.0729861318% | +0.2877198121 pp | 6/8/253 | PASS: eligible for separately frozen historical regression only |
| guard-sqrt-relevance | 88.1235746649% | +0.3383083452 pp | 7/7/253 | REJECT: MAUD group regressed |

| Group | Questions | v2 | Guard frontload150 | Guard sqrt relevance |
|---|---:|---:|---:|---:|
| privacy_qa | 72 | 80.6354383893% | 80.8665131682% (+0.2310747789 pp) | 81.4403794686% (+0.8049410793 pp) |
| contractnli | 68 | 100.0000000000% | 100.0000000000% (+0.0000000000 pp) | 100.0000000000% (+0.0000000000 pp) |
| maud | 57 | 83.2878945982% | 83.5470191799% (+0.2591245817 pp) | 83.0581308122% (-0.2297637860 pp) |
| cuad | 70 | 86.9357793032% | 87.5845465118% (+0.6487672085 pp) | 87.5853379641% (+0.6495586608 pp) |

All267 baseline rows matched the archived v2 reference **in every field before either guard was evaluated**. The official scorer was unchanged. Maximum output was4096 joined cl100k tokens and at most5 original, nonoverlapping excerpts. Measured scoring loop: 28.690s. Independent metric aggregation and interval-receipt checks passed without another retrieval/scorer run.

## Mechanism and development exposure

The initial read-only diagnosis examined the existing MAUD losses of both unguarded policies:14 policy-question pairs,8 deleting specific baseline query occurrences, but only1 losing a distinct query term entirely. A repeated term remaining elsewhere can therefore hide the deletion of a relevant occurrence. This observation motivated an occurrence guard, not another allocation parameter search.

For each question, the guard computes unchanged v2 and the unchanged frozen adaptive allocation. It extracts meaningful query terms using v2's existing Porter normalization and query numbers using an explicitly frozen exact printed-number regex. It finds **complete matches in the full original text**, then retains those occurrence intervals wholly covered by v2. The adaptive allocation is used only if at least one such baseline anchor exists and all of them are still wholly covered. Otherwise, the output is the exact v2 span list. There is no partial merge of allocations, new ranking score, category rule, MAUD-template route or source-ID condition.

The pure guard interfaces receive only original text, question text, baseline/adaptive spans and caller limits. IDs appear only in receipts after selection; group labels and gold are used only by the unchanged official scorer and offline aggregation. The prior1.5 frontload factor and sqrt policy parameters are unchanged. Numeric tokens may appear as both a lexical match and a printed-number match; the two kinds need not be disjoint.

The diagnostic script originally searched within selected slices. It is preserved as originally run. The implemented guard searches whole original-source matches before containment filtering, so clipping cannot invent a partial-word anchor. Synthetic fixtures explicitly cover this difference, repeated occurrences, word clipping, numeric percent/thousands formats, Unicode coordinates, zero anchors, caller limits and input/history independence. All14 contracts passed before any guard benchmark score.

This is a **second post-diagnostic development experiment on repeatedly used public267 questions**, following inspection of the two allocation failures. Its success is selection evidence, not independent validation or evidence of generalization. The exposed historical776/509 sets are also not a hidden holdout. Preserving query anchors does not guarantee preserving all gold evidence: the passing guard still has8 individual losses.

## Guard receipts

Both policies have all267 per-question decisions in `development/<policy>/guard-decisions.jsonl.gz`. Each contains original baseline/adaptive spans, query stems/numbers, every baseline occurrence's original character interval and retention flag, per-kind counts, adoption/fallback reason, and whether output differs from v2. No gold spans are included in guard receipts.

| Policy | Adopt adaptive | Fall back to v2 | Actual changed span lists | Missing-anchor fallbacks | No-anchor fallbacks |
|---|---:|---:|---:|---:|---:|
| guard-frontload-150 |161|106|86|100|6|
| guard-sqrt-relevance |168|99|93|93|6|

Each policy protects14359 baseline lexical occurrence intervals. Unguarded frontload would omit476 of these; unguarded sqrt would omit341. Final guarded outputs omit0 protected intervals. The267 cohort contains **0 protected query-number occurrences**; number handling was validated only in synthetic fixtures, and no benchmark gain is attributed to that part of the guard. Adoption counts include allocations whose output already equals v2; frontload has75 such identical-output adoptions.

## Freeze, data and runtime identity

- Plan frozen at `2026-12-13T05:27:38.164034+00:00`, before guard scoring, SHA256 `22509af90dad18740a8a1f653ca61a1dfdeb5eb64a58ceb3ad2b07cfdadf3ac2`.
- Result summary SHA256 `c6a5d8e4bf13199a2fb0651f4c5d93d779bffa8edc972d49c6b2757d887626d3`.
- Independent decision/receipt audit SHA256 `e7f6637368edfe0ae38369eb840a6c4b76c68c686d38890c15d856e8ad86b411`.
- Pinned10 project source files,7 official scoring-path source files,2 exact optional-import modified-file hashes, all4 original benchmark JSON file hashes, the original split, diagnostic evidence and synthetic contracts.
- All714 original document content hashes matched the archived source receipts; all776 original questions were loaded, and only the unchanged267 development IDs/order were evaluated. Every filename was neutral `document.id + ".txt"`.
- Original public corpus archive remains SHA256 `27431be37db9b1db23f8ab790a42d076adb1f72d7f9e7562e36a10573405f88d`,90591976 bytes. Public source provenance is retained in `../legal/public-data-provenance.json`.
- Reused Python3.12.16, tiktoken0.12.0, native MemoryBook backend and existing isolated environment. No new installation, paid API or model inference.
- This is a fresh **source-ranker replay**, not a fresh persisted-store/provider ingestion run.
- The temporary upstream clone's rebuildable `.git` database has been removed. Identity uses the previously recorded revision100c6c0725645b2a3199bf972fb0ad42ded1d0bd and actual frozen source SHA256 values; no current Git HEAD is claimed. The only setup changes are the precisely archived optional-import patch in `../legal/upstream-optional-imports.diff` and the two patched module hashes. Their providers are never instantiated in this scoring path.

## Files and reproduction

`plan.json`/`PLAN-SHA256` establish the pre-run declaration. `coverage_guard.py` imports the frozen allocation implementation in `../legal/allocation_candidate.py` without changing it. `test_guard_contracts.py` and `contracts.json` hold independent synthetic checks. `run_development.py` enforces all pins and the complete baseline gate. `development/` holds all scored rows and source-only decision receipts; `audit_decision.py`/`independent-decision-audit.json` reconstruct the chosen policy and interval predicates from those receipts.

The exact environment variables and paths are in `runtime.json`. Reproduction must use the pinned upstream source tree plus disclosed optional-import patch, original data and a fresh output directory. Running `run_development.py --output <fresh-directory>` first rechecks all267 baseline fields and then evaluates exactly the two declared candidates. It refuses to reuse an existing output directory. No policy addition or retuning is authorized by this plan.

`files.json` lists artifact SHA256 values and lengths, excluding itself. Original reports are linked by relative path and remain separate experiments.
