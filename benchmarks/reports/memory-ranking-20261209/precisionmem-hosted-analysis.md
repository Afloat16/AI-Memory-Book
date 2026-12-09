# PrecisionMemBench: hosted Docker reproduction and upstream submission

The frozen AI-Memory-Book native provider completed both official PrecisionMemBench suites in a real GitHub-hosted Docker container: **23 / 77 single-turn cases passed, and 0 / 12 session turns passed across 2 sessions**. An independent audit found identical per-case scoring in the hosted and earlier local runs. The workflow completed successfully after checking full coverage, HTTP operations, source integrity, and report consistency. These infrastructure checks do not change the semantic pass counts. See the [original reports](precisionmem-hosted/retrieval-report-ai-memory-book.json), [session report](precisionmem-hosted/session-retrieval-report-ai-memory-book.json), and [independent audit](precisionmem-hosted/independent-audit.json).

The official upstream submission is [tenurehq/precisionMemBench PR #22](https://github.com/tenurehq/precisionMemBench/pull/22). A read-only GitHub connector observed it **open, non-draft, and unmerged at 2026-12-09 04:10:07 UTC / 12:10:07 Asia/Shanghai**. It is awaiting maintainer evaluation. No accepted leaderboard result, official rank, or leading rank is claimed. The [submission receipt](precisionmem-hosted/upstream-pr-receipt.json) records the observation separately from the earlier CI evidence.

## Complete official-suite results

| Measurement | Single-turn suite | Session suite |
| --- | ---: | ---: |
| Scored units | 77 unique cases | 12 unique turns in 2 sessions |
| Passed / failed | 23 / 54 | 0 / 12 |
| Pass rate | 29.87% | 0% |
| Official mean precision | 0.3195 | 0.1968 |
| Non-null precision denominator | 61 cases | 12 turns |
| Official mean recall | 0.9468 | 1.0000 |
| Non-null recall denominator | 43 cases | 11 turns |
| Active retrieval passes | 6 | 0 |
| AVA tests / failed AVA tests | 77 / 54 | 2 / 2 |
| Seed beliefs ingested per suite | 35 | 35 |

These are the official runner's reported means, independently recomputed from the raw rows. The implementation excludes null precision and null recall values separately when forming each mean; their denominators differ. The single-turn pass breakdown is **6 active retrieval, 11 structural, and 6 trivially empty**. The 6 active passes are among 43 cases with non-null recall. Session recall of 1.0 is averaged over 11 non-null values; all 12 session turns still fail one or more official assertions. The session report's `caseCount: 2` counts sessions, while `totalCases: 12` and `turnCount: 12` count scored turns. Sources: [raw single-turn report](precisionmem-hosted/retrieval-report-ai-memory-book.json), [raw session report](precisionmem-hosted/session-retrieval-report-ai-memory-book.json), [recomputed denominators](precisionmem-hosted/independent-audit.json).

Both AVA processes exited with code 1 because assertions failed. Each process finished, emitted a complete TAP plan, and wrote its full report. The controller executed the two suites independently and validated all 77 case identities and all 12 `(caseId, turnIndex)` identities, so the session suite was not skipped after the single-turn failures. The [execution matrix](precisionmem-hosted/matrix.json), [coverage record](precisionmem-hosted/coverage.json), [single-turn TAP](precisionmem-hosted/single-turn.tap), and [session TAP](precisionmem-hosted/session.tap) retain that distinction.

## What the results show

The frozen native configuration retrieves many expected beliefs, but frequently returns extra beliefs that violate the official precision and noise-isolation requirements. A direct count of the raw failure lists finds an `unexpected belief in relevantBeliefs:` assertion in **52 of 77 single-turn cases**. Required-belief absence assertions occur in **3 of 77 cases**; these groups can overlap. This supports prioritizing precision and unwanted-context control when designing a later general retrieval improvement. It does not establish which algorithmic change will generalize. These counts are derived from the [unaltered single-turn failure lists](precisionmem-hosted/retrieval-report-ai-memory-book.json).

The official category breakdown also exposes narrower limitations:

| Official category | Cases | Passed |
| --- | ---: | ---: |
| Alias resolution | 23 | 5 |
| Scope disambiguation | 12 | 3 |
| Fuzzy matching and prefix guards | 7 | 2 |
| Type routing and open questions | 6 | 1 |
| Design boundary cases | 6 | 3 |
| Budget eviction and capacity | 5 | 3 |
| Persona prelude content | 4 | 3 |
| Relation expansion | 4 | 0 |
| Supersession chain exclusion | 3 | 0 |
| Ranking stability | 3 | 1 |
| Counter-signal retrieval | 2 | 0 |
| Cross-user isolation | 1 | 1 |
| Cold start behavior | 1 | 1 |
| Session-level noise isolation | 12 turns | 0 |

The category labels and counts come directly from the two official report summaries. These are public benchmark cases, evaluated with the first frozen wrapper. They are not a newly created independent holdout. A later change informed by these failures should be identified as development on this benchmark and separately validated before any generalization claim.

## Hosted and local latency

| Environment and suite | Mean retrieval latency | p50 | p95 | Total seed ingestion |
| --- | ---: | ---: | ---: | ---: |
| Hosted Docker, single-turn | 7.51 ms | 6.64 ms | 17.22 ms | 268.78 ms |
| Earlier local process, single-turn | 10.38 ms | 9.34 ms | 21.23 ms | 396.01 ms |
| Hosted Docker, session | 24.63 ms | 25.70 ms | 44.67 ms | 270.62 ms |
| Earlier local process, session | 33.05 ms | 31.15 ms | 68.28 ms | 481.90 ms |

The official `retrievalLatencyMs` measurement wraps the runner adapter's context construction, including the HTTP request and relevant harness processing. It is not an isolated measurement of the MemoryBook search function or an end-to-end answer-generation time. These are single executions on different environments, with no repeated-trial speedup claim. Sources: [hosted single-turn](precisionmem-hosted/retrieval-report-ai-memory-book.json), [hosted session](precisionmem-hosted/session-retrieval-report-ai-memory-book.json), [local single-turn](precisionmem-local/retrieval-report-ai-memory-book.json), [local session](precisionmem-local/session-retrieval-report-ai-memory-book.json), and the [pinned official adapter implementation](https://github.com/tenurehq/precisionMemBench/tree/61a712a1754e7d27b6dee42da32a2c214b003ece/src).

For quality comparison, rows were matched by case identity and session turn identity. Every case field was compared after excluding only `retrievalLatencyMs`. All **77 single-turn rows and all 12 session rows matched exactly**. Report-level ingestion times and generated provenance were excluded from quality equality because they describe the execution environment. The unchanged raw reports retain those differences. See [local/container comparison](precisionmem-hosted/local-container-comparison.json) and [independent audit](precisionmem-hosted/independent-audit.json).

## Execution identity and fixed inputs

| Component | Recorded identity |
| --- | --- |
| Hosted CI | [Run 48225017073, attempt 1](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48225017073), push event, completed / success |
| CI job | `148034468066`; all 21 reported steps completed successfully |
| CI source commit | `f9e8b8a42954637b1273bc038c9d82ab9a1da2b5` |
| Official runner commit | `61a712a1754e7d27b6dee42da32a2c214b003ece` |
| MemoryBook core commit | `38c4b88d9efb908f879e18f7a097aa8bbe15e8a9` |
| Frozen service SHA-256 | `667ad0851a83196578e62fad3de80da071565f6c49834a73b97995cd7f217307` |
| Container platform | Linux / amd64 |
| Container Python | 3.12.16 |
| Runner Node / npm | v24.22.3 / 11.19.1 |
| Docker client and server | 28.0.4 |
| Built Docker image ID | `sha256:99c6fb8c48e1f5a0985ee0c4fd86be0e2dd5fb8d6c8e89a6f47f933e39576304` |
| Docker image size | 139,455,160 bytes |
| Source files checked in container | 34 files, 771,847 bytes |

The built image ID identifies this locally built Docker image; it is not a published registry digest. The immutable base image reference is `python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64`. The workflow forced the Python text backend and used the model-free native provider without an external model API. Evidence: [CI receipt](precisionmem-hosted/ci-receipt.json), [image inspection](precisionmem-hosted/image-inspect.json), [resolved Compose configuration](precisionmem-hosted/resolved-compose.yml), [Python packages](precisionmem-hosted/container-python-packages.txt), [container source verification](precisionmem-hosted/container-source-verification.json), and [frozen workflow](precisionmem-hosted/workflow.yml).

The official checkout records `workingTreeClean: false` because the provider registration and wrapper were added for execution. The independent audit verified **20 protocol files** against the pinned official commit. The unchanged official runner performed the scoring. The [HTTP log](precisionmem-hosted/service.log) contains 72 `/add`, 88 `/search`, 2 `/reset`, and 3 `/openapi.json` requests, all with HTTP 200. Each suite ingested 35 seed beliefs; the operation counts also include the benchmark's other protocol checks. The [completion record](precisionmem-hosted/completion.json) and [independent audit](precisionmem-hosted/independent-audit.json) preserve those checks.

## Evidence preservation

The GitHub artifact is `precisionmembench-48225017073-1`, artifact ID `16247491589`. The complete original download is retained as [original-artifact.zip](precisionmem-hosted/original-artifact.zip), **56,882 bytes**, SHA-256:

```text
cdc8e01a0053e63b6b00916db73afa5ac9937a77a35c88870560150a10c84c27
```

The download digest matches GitHub's artifact metadata. The ZIP CRC check passed, and all **37 file hashes** in the original artifact manifest were verified; the archive contains **38 files** including that manifest. The two raw report SHA-256 values are:

| Report | SHA-256 |
| --- | --- |
| Single-turn | `5c8e52f205418576debca81a8a52e9507cb043fa9c314b7b3c8935e7b2e100f7` |
| Session | `90deb8d8c6fcf1adea2bb9f4d33af47f5897f331000ee0163b3e49d36d717c28` |

The [preservation manifest](precisionmem-hosted/preservation-manifest.json) inventories the 30 files in the archived report directory, hashing all 29 other files. All **24 original top-level artifact files** and the prior independent audit and CI receipt were copied without reserialization. The **14 expanded `submission-bundle/` files** were omitted from the expanded report directory to avoid duplicating the existing source package; their exact bytes remain inside the original ZIP, and their paths, sizes, and hashes are listed in the preservation manifest. The original [artifact-manifest.json](precisionmem-hosted/artifact-manifest.json) consequently describes the complete ZIP, including those bundle files, rather than only this selected expanded directory.

The unchanged CI receipt's `extracted_directory: artifact` describes the original download staging layout. Its artifact files are mirrored directly into `precisionmem-hosted/` for this report. Public benchmark outputs are accompanied by the [benchmark's MIT license](precisionmem-hosted/BENCHMARK-LICENSE.txt). No credentials or signed artifact-download URLs are included.

For reproducing the submitted package, use its [SUBMISSION.md](../../competitors/precisionmembench/SUBMISSION.md). The optional `run_official.py --upstream` controller requires a separate official checkout fixed at commit `61a712a1754e7d27b6dee42da32a2c214b003ece`; the submitted fork head includes the wrapper commit and is not the expected value for this strict pin.

## Formal submission receipt

The read-only [PR receipt](precisionmem-hosted/upstream-pr-receipt.json) records one submitted commit, 15 changed files, 1,347 additions, and no deletions. Its head is `Afloat16/precisionMemBench:submission/ai-memory-book-20261209` at `58c306f402adc949800de6930afb50c056df6a1a`; its base is `tenurehq/precisionMemBench:main` at `61a712a1754e7d27b6dee42da32a2c214b003ece`.

The hosted reproduction establishes that the submitted provider can run the full pinned official protocol in Docker and reproduces the local scoring. Official acceptance, any maintainer rerun, and public leaderboard placement remain pending on PR #22 at the recorded observation time.
