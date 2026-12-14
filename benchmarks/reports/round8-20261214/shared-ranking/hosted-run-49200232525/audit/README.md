# Independent audit of the Round8 hosted artifact

**Result: `PASS_INDEPENDENT_HOSTED_ARTIFACT_AUDIT`.** The first complete execution of `verify_artifact.py` finished with exit code 0 and **7,092 data assertions**. These are archive/receipt/hash/arithmetic checks, not unit tests. This auditor executed **zero unit tests, benchmarks, scorer calls or ranker calls** and did not modify `evidence/`.

The complete historical source replay preserves every one of the 776 original scored rows and 776 complete guard records. The optimization's quality change against that frozen reference is zero. The separate synthetic recovery has all 12 groups and 432 timed calls; performance statistics are handled by the independent timing review, not selected or rebenchmarked here.

## Provenance and durable evidence

| Identity | Verified value |
| --- | --- |
| Hosted run | [49200232525](https://github.com/Afloat16/AI-Memory-Book/actions/runs/49200232525), attempt1, success |
| Job | 151355846129, the only job; all 17 returned steps succeeded |
| Actual public source | [0291ddbd022fb0b4819f845d4f27449b11a1db28](https://github.com/Afloat16/AI-Memory-Book/commit/0291ddbd022fb0b4819f845d4f27449b11a1db28) |
| Source tree | `462c1bf47b6114f3c006e113ef0b299f047d8df4` |
| Immediate parent | `2e8b091266b39f6c48b31e3d404f0bc944013dec` |
| Artifact | 16712540828, `round8-shared-ranking-49200232525` |
| Original ZIP | 386,633 bytes, 43 members |
| Original ZIP SHA256 | `66f7d42607efd1d4528b7fa61285023c876b8a3b94a8d595060424a78faa6d72` |
| Manifest coverage | All 42 other archive files, exact lengths and SHA256 |

The independent auditor separately read the GitHub run, commit, job and artifact APIs. `github-provenance.json` preserves the relevant public fields and API URLs without temporary download URLs or unrelated account details. The ZIP's digest agrees with both the artifact API and the original transport record. All ZIP CRCs, safe paths, extracted member bytes and manifest entries passed.

The activation is byte-identical to its published source-tree file, with the exact parent, one allowed recovery timing invocation and one allowed source replay. Both frozen plans, the execution wrapper/workflow, project source, installed core and historical evidence pins are unchanged. The prior local attempt1 receipt, storage diagnosis and original empty result/log are preserved exactly. Its exit code 120 after 833.869 seconds is a failed attempt and contributes no timing sample or correctness result.

## Complete source, runtime and input identity

The recorded source/runtime identities are equal across synthetic before/after, replay-wrapper before/after and the replay's own before/after snapshots. The audit verified:

- 8 replay project source pins and the additional synthetic source/test pins against the published tree.
- 4 frozen reference evidence pins, 20 upstream source/setup pins and 33 installed core source pins.
- All 16 explicitly loaded AMB module origins and 18 captured runtime file identities.
- Actual native backend, Python 3.12.16, SQLite 3.46.1, tiktoken 0.12.0 and the complete frozen cl100k_base encoding definition.
- The original scorer file and AST method-source digest. `reference/knowledge.py` is the unchanged pinned source from [the actual upstream commit](https://github.com/Afloat16/agent-memory-benchmark/blob/595afd0c78c6721339880a2145b8087db6081310/src/memory_bench/dataset/knowledge.py); the auditor parses its AST and never imports or executes it.
- Successful corpus/tokenizer download receipts, including the 90,591,976-byte original corpus ZIP, 1,681,126-byte tokenizer file and four original benchmark JSON hashes.

Actual upstream reconstruction used `595afd0c78c6721339880a2145b8087db6081310`, a descendant of the original `da6766dbbc19e1771b7a5bf74b9f99887e8c28a9`, with the already disclosed optional-import patch and six canonical file copies. Its complete initializer matches the frozen pin. The activation explicitly records this provenance; the frozen plan was not rewritten.

The ordered content digest for all 714 sources is:

```text
ccb5a1db29081a3a73abe826667eb6d7883294d94c8a639c117132e384e1abf7
```

The ordered digest for all 776 questions and gold annotations is:

```text
6f8deeb0dbe48fa4ea2bffb208fd924c8f2c32445067cb67893d9ad6cd087ca0
```

Both match the frozen plan and remain identical before and after the hosted replay. Each of the four groups contains 194 questions, with neutral filenames. The hosted runtime's native binary receipt is SHA256 `2fbe66be10589783a46b982223ac6bbd4a7661cb610d9ddc071a192d4ba2ada1`, 669,024 bytes.

## All776 row and guard audit

The auditor decompresses both full journals and compares every complete query/guard object, in order, with the committed frozen references. It also verifies selected spans, routing indices, at most five slices, nonoverlap, recorded joined-token limits, guard decisions and occurrence arithmetic.

| Metric | Verified result |
| --- | ---: |
| Exact historical scored rows | 776 / 776 |
| Exact historical complete guard records | 776 / 776 |
| Positive overlap | 703 / 776 |
| Complete marked-span coverage | 538 / 776 |
| Maximum joined context tokens | 4,096 |
| Guard-adopted / fallback queries | 512 / 264 |
| Queries changed relative to v2 | 238 |
| Protected occurrences present in final output | 36,616 / 36,616 |
| Model / paid / official CLI / native-store invocations | 0 / 0 / 0 / 0 |
| Hosted original scorer calls | 776 |

The guard receipts also record 1,083 occurrences absent from the unguarded adaptive candidate. Their `retained` flags describe that candidate, not the final selected output. The final output preserves all 36,616 protected occurrences through the recorded adoption/fallback decisions.

All means and coverage counts were independently recomputed from the archived rows without calling the scorer:

| Partition | Questions | Mean score | Positive overlap | Complete coverage |
| --- | ---: | ---: | ---: | ---: |
| All historical questions | 776 | 0.8672520422724044 | 703 | 538 |
| Fixed development partition | 267 | 0.8807298613177945 | 251 | 173 |
| Fixed historical509 partition | 509 | 0.8601821450521310 | 452 | 365 |

The four full 194-question group means are contractnli 0.8917525773195877, cuad 0.8684873228113982, maud 0.8194730144635988 and privacy_qa 0.8892952544950332.

### One-ULP aggregate reconciliation

On the **same exact 776 per-query scores**, `statistics.mean` returns 0.8672520422724044, while `sum(scores) / 776` and `math.fsum(scores) / 776` return 0.8672520422724045. The absolute difference is 1.1102230246251565e-16, exactly one ULP at this magnitude. This is floating-point aggregation rounding, not a changed prediction, label, per-query score or quality gain/loss. Both display as approximately 86.725204%.

## Synthetic completeness and serial execution

The audit verified the exact predetermined fixture/mode groups, six alternating rounds, three repetitions per round per arm, 18 samples per arm in each group and 432 distinct raw calls. Every full receipt gate is true, all timings are finite/nonnegative, the result is nonempty and its persisted digest matches the execution receipt. The timing and replay used the same captured native runtime.

Synthetic completion precedes replay start. Every phase checkpoint is complete, both child exit codes are 0, recorded disk checks pass, and the artifact was created after replay completion. The replay's 72.89233197-second wall-clock entry is an execution record; this audit makes no latency or speedup claim from it.

## Reproduce the audit

Use Python 3.10+ and Git in this repository with the published source tree available. From the repository root:

```bash
python -X utf8 -B benchmarks/reports/round8-20261214/shared-ranking/hosted-run-49200232525/audit/verify_artifact.py \
  --output benchmarks/reports/round8-20261214/shared-ranking/hosted-run-49200232525/audit/recheck.json
```

The script reads the original ZIP, `evidence/`, the compact independent API record, the scorer reference and the immutable published Git tree. It writes only the requested audit JSON. `audit.json` contains the first complete successful audit and the auditor's own SHA256. All historical files and raw evidence remain unchanged.

## Scope of the conclusion

The artifact contains source/runtime identity receipts, not the remote host's complete corpus or binary files. This independent audit verifies those recorded identities against the frozen plan and committed source bytes; it does not rebuild the remote host or repeat corpus loading, tokenization or scoring. The unchanged hosted runner performed the original-source slice/token/scoring checks and produced the journals audited here.

The result establishes exact parity on the repeatedly exposed historical source-layer population. It does not establish a new official CLI/native-store evaluation, hidden-set improvement, organizer acceptance, leaderboard rank or end-to-end speedup. Unit-test results and synthetic performance statistics must retain their separate evidence and scope.
