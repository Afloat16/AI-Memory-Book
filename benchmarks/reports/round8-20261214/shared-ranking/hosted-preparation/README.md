# Inactive hosted Round8 recovery draft

This directory is a review artifact outside `.github/workflows`. Nothing here starts a workflow or a benchmark. The activation template has `execution_authorized: false`. No full776 replay has been executed locally or by this draft.

## Feasibility and unchanged scientific inputs

The frozen replay plan allows this host change. Its `runtime_policy.binding` requires actual interpreter/native/SQLite/tokenizer/scorer identities to remain the same before and after this execution; it explicitly does not assume binary identity across hosts. The runner takes upstream, cache and output directories as CLI arguments. Its committed-freeze gate compares the current HEAD's exact plan/source bytes, so adding reviewed execution infrastructure in a later commit does not require changing the frozen plan.

| Frozen input | SHA256 |
| --- | --- |
| All776 replay plan | `458e5b6b4317e12b955a3c073091afa6bc63bb811660af50e5a97f811de4dd2e` |
| Replay runner | `c1a4d8797b5e252aa8d7870c324f4e362d553844ef2a88474123f3375a08565f` |
| Synthetic plan | `c04b426a5ec9acef22e78c8f2fd36393ee80b7640f1f334aceff8e3f3b31b835` |
| Synthetic runner | `adc702cd9b61088c6d9dcb2873aabf82e8666d9dd0f0cb5019500c7f03a2f43a` |
| Original official run49075657672 ZIP | `3d001e097f8f45eb21f105d2a95c3edd9b837b4584d34e92888b2ace9b4d47c2` |
| Original public LegalBench-RAG ZIP, 90,591,976 bytes | `27431be37db9b1db23f8ab790a42d076adb1f72d7f9e7562e36a10573405f88d` |
| Original cl100k_base data | `223921b76ee99bde995b7ff738513eef100fb51d18c93597a113bcffe865b2a7` |

The 714 complete source texts, 776 ordered question/gold records, four original benchmark JSON files, frozen spans/guard rows, and all canonical/project/core runtime inputs remain bound by the existing plan. The frozen runner verifies these before retrieval and again afterward. Neither ranker is changed or tuned by the host wrapper.

## Exact runtime reconstruction

Use `Afloat16/agent-memory-benchmark@595afd0c78c6721339880a2145b8087db6081310`, the newly published descendant of the original `da6766dbbc19e1771b7a5bf74b9f99887e8c28a9` fork. This is an explicit provenance correction in the new execution record, not an edit to the frozen plan. The plan's prose names da6766 as the original source, but its pinned full memory registry includes the guarded provider import and registry entry. Those two lines exist in 595afd0, while they do not exist in the original da6766 initializer.

Apply only the already disclosed `benchmarks/reports/amb-20261210/optional-imports.patch`, then copy all six canonical provider/core files according to the plan. Leave the full three initializers unchanged. A fresh scratch reconstruction from the exact 595afd0 git blobs, this patch and these copies passed **20/20 runtime source/setup SHA256 checks**; see `source-reconstruction-audit.json`. No runtime module was imported and no benchmark was evaluated for that static check.

The draft installs the existing 12 direct retrieval requirements constrained by the existing upstream constraints. It adds the already constrained `setuptools==82.0.1` as the native build backend, then installs the project with `--no-deps --no-build-isolation`, `CC=gcc`, `LDSHARED='gcc -shared'`, and mandatory native build/backend flags. Pip caches are disabled. All installed core source bytes and the actual native binary/backend are checked by the frozen runtime helper.

Python `3.12.16` is an existing successful hosted version, not a guessed release. Both `runtime-before.json` and `runtime-after.json` in the verified original run49075657672 ZIP record `3.12.16 (main, Oct 26 2026, 02:48:44) [GCC 15.2.0]`, with executable `/opt/hostedtoolcache/Python/3.12.16/x64/bin/python3.12`. The draft retains that version and the same pinned checkout/setup/upload actions.

`PYTHONPATH` contains the independent AMB `src` and the submission repository root. The installed wheel supplies `memory_book`, including its mandatory native extension. Adding the unbuilt submission `src` would shadow that installed extension, so it is deliberately absent in this wheel-based hosted setup. The runner verifies the actual installed core source hashes and the origins of all relevant AMB modules.

## Single execution sequence and failure handling

1. Write a small workflow-start envelope before checkout, then read one new activation record. Verify the original plan/source/input pins, original official ZIP, dependency/patch/build files, and the exact wrapper/workflow hashes. Require one reviewed commit on the recorded branch head, public repository visibility, `GITHUB_RUN_ATTEMPT=1`, and a recorded count of zero prior full776 replays. Copy the complete failed local synthetic attempt1 evidence into the hosted artifact. Non-cone sparse checkout includes only the necessary source, selected reports, dependency files, test and workflow; all 60 required paths were statically checked against the sparse rules without fetching unrelated historical blobs.
2. Require at least 3 GiB free space before installation and public data preparation. Reconstruct the exact runtime, download the original public corpus once and verify archive length/SHA256 before safe extraction, check all four JSON hashes, and prepare the exact tokenizer cache. Download streams are bounded at the known archive/BPE byte lengths and have a seven-minute overall time limit plus a 60-second socket timeout. A started/complete/failure receipt records each download. No source scorer or ranker is called during setup.
3. Execute the unchanged six-round, three-repetition synthetic workload once as **attempt2**. All 12 groups and 432 raw timed calls, all exact receipts, native tokenizer/runtime identity, nonempty results and durable readback must pass. This is recovery of an environment failure, not best-of selection. The failed attempt1 produced empty output/log and exit120 after833.869s while the shared host disk was full; no timing or correctness result is inferred from it.
4. Only after complete synthetic success, execute the sole all776 source-layer historical replay. The original loader and scorer verify complete frozen/optimized spans, guard receipts, exact original scored rows and token limits. The wrapper independently reopens both compressed journals, verifies all776 ordered rows against the frozen references, and checks their recorded digests.
5. Each phase writes and fsyncs a small checkpoint. Every benchmark phase also requires at least 2 GiB free beforehand, captures durable started/exit receipts and logs, and verifies before/after source/runtime identity. Successful outputs are reopened, fsynced and hashed. Exceptions retain started/failure receipts and any partial files. Synthetic work has a 20-minute child timeout and replay a 40-minute child timeout; child timeouts leave room in the 120-minute job for failure evidence upload. Installation commands have 10-minute limits.
6. `always()` preserves and uploads the complete evidence directory, including failures, partial replay journals, previous failed attempt, logs, package/compiler identities, source/runtime snapshots, inputs and manifest. If checkout fails before the helper exists, the independent fallback still records that setup failure. Only small evidence is uploaded; the 90 MB corpus archive/cache is excluded. Seven-day artifact retention limits storage. A stage is merely `COMPLETE_AWAITING_ARTIFACT_UPLOAD`; the upload ID/digest is printed for both successful and failed runs, and the final claim remains pending independent artifact download/audit.

This is one **source-layer historical replay using the official loader and scorer**. It is not a new official CLI run, persisted native-store evaluation, hidden holdout, leaderboard acceptance, or new quality claim. The plan keeps model calls, paid calls, official CLI invocations and native store ingestions at zero. Synthetic speed results apply only to the frozen prepared-index/window/guard boundary; there is no provider/end-to-end speed claim.

## Publication after root review

Copy the workflow to `.github/workflows/leaderboard-round8-shared-ranking.yml`, and the helper to `benchmarks/reports/round8-20261214/shared-ranking/hosted_runner.py`. Preserve all frozen source and plan bytes. Publish the prior attempt1 files, including the empty original result/log, with their failure record.

After independent review, create `benchmarks/reports/round8-20261214/shared-ranking/hosted-execution.json` from the inactive template. Refresh only host wrapper/workflow hashes if review changed them, set the actual immediate public parent commit, verify the final prior-attempt receipt hash, then set the new activation's authorization to true under the parent's existing user authorization. Publish these infrastructure/activation files in one commit on that exact parent. The push path filter includes only this new workflow and activation record. Documentation-only pushes do not start another run. Re-runs are rejected, and there is no scheduled, dispatch, automatic retry, or parallel benchmark path.

The `ubuntu-latest` label selects a standard GitHub-hosted runner. GitHub's official documentation states that standard runner compute in public repositories is free; artifact storage has separate allowances, so the draft minimizes uploaded evidence and retention rather than claiming unlimited free storage. See [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions) and [standard public runners](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#standard-github-hosted-runners-for-public-repositories).

## Review files

- `leaderboard-round8-shared-ranking.yml`: inactive workflow draft.
- `hosted_runner.py`: setup/execution/evidence wrapper; imports alone never execute a benchmark.
- `execution-freeze.template.json`: explicitly disabled activation template.
- `source-reconstruction-audit.json`: complete 20-pin static reconstruction evidence.
- `static-validation.json`: syntax-only validation and draft hashes; no benchmark execution.

The parent will choose and publish the single concrete activation. This draft has not started any run and has not changed any frozen plan, algorithm or historical report.
