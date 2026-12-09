# Open memory leaderboards: submission routes checked on 2026-12-09

This document distinguishes an executable benchmark, a public results table,
and a route that accepts a new memory system for a published result. It records
the maintainers' published requirements as checked on **2026-12-09**. Submission
instructions can change; the linked primary sources take precedence.

**AI-Memory-Book has no accepted official rank from the evaluation described
below.** An adapter, a local run, an uploaded package, and a published leaderboard
entry are separate milestones. This document is a route assessment, not a
submission receipt or a promise of a future position.

Execution update: the official PrecisionMemBench single-turn and session
suites have now been completed locally and reproduced in a pinned Docker
container. A reproducible provider has been submitted as
[official repository PR #22](https://github.com/tenurehq/precisionMemBench/pull/22).
It is open for maintainer evaluation; a published leaderboard row remains
pending. The [December 9 results report](../benchmarks/reports/memory-ranking-20261209/README.md)
records measured scores and the qualified historical comparison.

The [later same-day status audit](../benchmarks/reports/precision-recall-20261209/README.md#official-placement-and-version-identity)
checked the Space's actual CSV as well as the submission PR. At 13:23:51 UTC,
the pinned and live CSVs matched and contained 13 providers with no
AI-Memory-Book row; PR #22 remained open without a maintainer result. The
Space's July data and the README's September-corrected table are separate
snapshots. The experimental lexical frontier is also separate from the
native provider submitted in PR #22. Its higher single-turn pass count comes
with recall regressions and is not a new official rank.

## What the existing scores establish

The [December evaluation report](../benchmarks/reports/memory-leaderboards-20261208/README.md)
contains the frozen protocol, source revision, traces, denominators, and limits.
The candidate is the opt-in `complete_turn` evidence packer. Both methods return
at most five pages within a final 2,400-character context budget, including
citations; the candidate can inspect 20 pages internally.

| Repository diagnostic | Native retrieval | Candidate | Meaning of the candidate score |
|---|---:|---:|---|
| LoCoMo, eight held-out conversations | 969 / 2,054 = 47.18% | **1,047 / 2,054 = 50.97%** | Fraction of annotated source units returned completely, under this repository's context budget and source-unit scorer. |
| LongMemEval cleaned-S, 389 test questions without development-family overlap | 213 / 699 = 30.47% | **222 / 699 = 31.76%** | The same source-unit diagnostic; the denominator is annotated units, not questions answered correctly. |

Neither run generated or judged answers. These percentages cannot be converted
into a LoCoMo, LongMemEval, AML, or other official rank. A comparison needs the
same dataset revision, split, task, scorer, reader and judge where applicable,
resource budget, and accepted submission policy. Returning a complete source
message does not establish that an answer is correct.

## Prioritized routes

Priority reflects the next integration and publication opportunity for this
project, rather than the prestige or comprehensiveness of a benchmark. The first
route has the clearest small, model-free submission protocol. Later routes test
broader or different capabilities, with additional compute or review costs.

| Priority / route | Concrete submission route | Runtime, identity, and cost requirements | Publication gate and comparability | Checked |
|---|---|---|---|---|
| **1. PrecisionMemBench — Tenure** | GitHub PR containing a reproducible local provider wrapper. Maintainers run it and export accepted results to the Hugging Face board. | GitHub contribution identity; Docker wrapper and Node-based harness. A lexical AI-Memory-Book implementation needs no answer LLM, judge, or model API key. Local compute still has a cost. | Maintainer review and execution. This is a small vendor-origin retrieval diagnostic: **77 single-turn cases plus 12 turn assertions, 89 scored items in total**. It does not establish general memory SOTA. | 2026-12-09 |
| **2. LongMemEval-V2 — benchmark authors** | Run the official harness, build the official package, and submit through the linked Google Form. | Complete web and enterprise results at the same Small or Medium tier. The required reader name contains `qwen3.5-9b`; judge name contains `gpt-5.2`. Local reader inference needs suitable compute; judging needs an API account/key and inference budget. No public memory API deployment is required. | Maintainer validation before publication. Ranking combines accuracy and query latency through LAFS; a retrieval percentage or accuracy alone is insufficient. Form login requirements were not independently verified. | 2026-12-09 |
| **3. GateMem — benchmark authors** | Implement the agent interface or produce predictions, run the required local scoring/judging, and upload the prescribed ZIP to the Hugging Face submission Space. | Submission metadata includes system/backbone, domain, contact, and code/artifact information. Current format instructions require an OpenAI `gpt-4o` judge, temperature 0, using the submitter's key. The Space checks artifacts; it does not fund or perform that judging step. | Accepted uploads enter the Community track; Verified requires maintainer rescoring. The Space was sleeping when inspected, so an end-to-end upload was not tested. Governance metrics cover utility, access control, and forgetting, rather than ordinary QA accuracy alone. | 2026-12-09 |
| **4. ATM-Bench — benchmark authors** | Open a PR against the leaderboard site's `leaderboard.html` data, or an issue containing a reproducible result and supporting details. | GitHub identity and local execution. Released processed SGM text can avoid new visual preprocessing calls. Retrieval recall can be scored without an LLM; the full QA protocol uses an LLM judge for open-ended answers, with `gpt-5-mini` the documented default. | Maintainer review. Disclose harness/code, models, logs, and costs. **Acceptance of a retrieval-only row is not explicitly established**; do not assume a free recall run qualifies for the main QA ranking. | 2026-12-09 |
| **5. AMB — Hindsight maintainers** | Add a provider to the open Python harness and contribute reproducible outputs through GitHub. The official site invites new systems, but the current README does not specify a complete self-service publication contract. | Public provider implementation and reproducible configuration. The harness has model-free PrecisionMemBench retrieval and knowledge-retrieval modes. Its ordinary answer-and-judge workflow uses Gemini and requires a key. A local provider need not expose a public server. | Maintainer-controlled publication, with acceptance details to resolve for the selected track. Keep harness-produced results separate from externally reported reference results. The repository has moved from `vectorize-io` to `hindsightai`. | 2026-12-09 |

### Primary entry points

| Route | Maintainer sources and submission entry points |
|---|---|
| PrecisionMemBench | [Submission protocol](https://github.com/tenurehq/precisionMemBench/blob/main/SUBMITTING.md), [harness and diagnostic scope](https://github.com/tenurehq/precisionMemBench), [published board](https://huggingface.co/spaces/tenurehq/precisionmembench), [dataset](https://huggingface.co/datasets/tenurehq/precisionmembench). |
| LongMemEval-V2 | [Project and leaderboard](https://xiaowu0162.github.io/longmemeval-v2/), [package and submission requirements](https://github.com/xiaowu0162/LongMemEval-V2/blob/main/leaderboard/README.md), [submission form](https://forms.gle/rxUpiuRKDERqpqSi9). The repository's existing [integration guide](longmemeval-v2.md) describes the local adapter. |
| GateMem | [Repository](https://github.com/rzhub/GateMem), [current prediction and judging format](https://github.com/rzhub/GateMem/blob/main/docs/prediction_format.md), [agent integration](https://github.com/rzhub/GateMem/blob/main/docs/adding_new_agent.md), [submission Space](https://huggingface.co/spaces/Ray368/GateMem-Submit), [board](https://rzhub.github.io/GateMem/). Follow the current format document where a shorter overview omits the required judge. |
| ATM-Bench | [Submission section](https://atmbench.github.io/leaderboard.html#submit), [benchmark repository](https://github.com/JingbiaoMei/ATM-Bench), [metric definitions](https://github.com/JingbiaoMei/ATM-Bench/blob/main/docs/metrics.md), [leaderboard source](https://github.com/atmbench/atmbench.github.io/blob/main/leaderboard.html). |
| AMB | [Live board](https://agentmemorybenchmark.ai/), [current harness README](https://github.com/hindsightai/agent-memory-benchmark), [provider interface](https://github.com/hindsightai/agent-memory-benchmark/blob/main/src/memory_bench/memory/base.py), [provider registry](https://github.com/hindsightai/agent-memory-benchmark/blob/main/src/memory_bench/memory/__init__.py), [maintainers' invitation to contribute](https://github.com/vectorize-io/hindsight/blob/main/hindsight-docs/blog/2026-03-23-agent-memory-benchmark.mdx). |

## PrecisionMemBench: the smallest concrete submission

The [official submission protocol](https://github.com/tenurehq/precisionMemBench/blob/main/SUBMITTING.md)
asks for **wrapper source, not a claimed score**. Its main track runs a pinned
local implementation; a hosted cloud API is not an accepted substitute unless
the maintainers announce a separate hosted track.

| Requirement | Implementation consequence for AI-Memory-Book |
|---|---|
| Provider directory | Supply `wrappers/<provider>/`, a thin service, Dockerfile, Compose configuration, and `SUBMISSION.md`. Pin packages/artifacts and infrastructure image digests. |
| Port 8080 protocol | Implement `POST /add`, `POST /search`, and `DELETE /reset`. Keep the existing memory engine behind the adapter. |
| Identity | Preserve input `metadata.beliefId`; each search result's `id` must equal that original belief ID. An ID mapping is allowed; it must not implement a second retrieval engine. |
| Scope and reset | Search must respect `user_id`; reset must remove every fixture user's data and adapter mappings. |
| Reproducibility | Declare source revision, dependencies, environment variables, and network access. Avoid mutable artifacts. |
| Evaluation integrity | Use the upstream fixtures and scorer unchanged. Do not special-case benchmark IDs, cache answers, or hide ranking logic in the wrapper. |
| Publication | Maintainers review and rerun the wrapper, attach results, and update the board after acceptance. A local pass count does not itself create a ranked entry. |

The [README's scope analysis](https://github.com/tenurehq/precisionMemBench/blob/main/README.md)
identifies only **43 active query-dependent single-turn cases**; the remainder
include structural and trivially empty cases. The fixed corpus contains 35
beliefs, with dynamic changes in the session tests. Report total assertions,
active retrieval performance, and failure categories separately. A high total
pass rate in this suite needs that context.

## Other public routes and their limits

These are potentially useful follow-up venues, but their scores, evidence, and
publication mechanisms differ from the benchmark-author routes above.

| Venue | Verified mechanism | Constraint for this project | Primary sources | Checked |
|---|---|---|---|---|
| **Bench'd** | Open harness and a signed-manifest submission API that creates a pending-review record. A deterministic `--no-judge` path exists. | Its LongMemEval implementation uses the **oracle** dataset and deterministic substring scoring for relevant dimensions; these results cannot be labeled cleaned-S QA accuracy. Confirm a server receipt and published entry; a client success screen alone is insufficient. Local signing does not imply independently reproduced results. | [Docs](https://benchd.ai/docs), [submission page](https://benchd.ai/submit), [LongMemEval implementation](https://github.com/benchdai/harness/blob/main/benchd_harness/benchmarks/longmemeval.py), [server submission route](https://github.com/benchdai/benchd/blob/main/app/api/submit/route.ts). | 2026-12-09 |
| **Community MemOS board — Markgatcha/memos** | Documented Track A measures evidence-ID retrieval without an LLM; results and artifacts are proposed through GitHub PRs. Three runs and dispersion are requested, with provisional treatment for fewer runs. | This is the community `Markgatcha/memos` project, not MemTensor's MemOS. The automated validation/ingestion work is still tracked as unfinished; publication is manual and the comparison set is small. | [Board protocol](https://memos.readthedocs.io/en/latest/benchmark-leaderboard/), [source](https://github.com/Markgatcha/memos/blob/main/docs/benchmark-leaderboard.md), [implementation issue](https://github.com/Markgatcha/memos/issues/83). | 2026-12-09 |
| **MemJudge** | Hosted runner with GitHub OAuth and approved provider connectors; new connectors go through source review and release. | Hosted runs require the user's judge key. Local runs remain private rather than automatically entering the public board. Arbitrary self-hosted endpoints are not an established shortcut to an accepted connector. Do not infer free inference from an open-source runner. | [Repository](https://github.com/memjudge/memjudge), [connector contribution guide](https://github.com/memjudge/memjudge/blob/main/docs/adding-a-connector.md), [runner API](https://github.com/memjudge/memjudge/blob/main/runner/src/memjudge_runner/api.py), [season configuration](https://github.com/memjudge/memjudge/blob/main/src/memjudge/judge/seasons.json). | 2026-12-09 |
| **MemVerdict** | The methodology page invites systems through email contact. | The published pilot uses 30 of 500 questions; the full run and public harness are pending. There is no verified self-service execution/upload route or guaranteed publication schedule. Do not treat a contact invitation as a completed submission. | [Methodology and system submission](https://memverdict.com/methodology/#submit-a-system), [about and status](https://memverdict.com/about/). | 2026-12-09 |
| **AML — Agent Memory Leaderboard** | Participant-hosted Add/Search service, admission review, Eval Key, and organizer evaluation when a cycle is open. | **The current admission window is closed.** Cycle 2 closed formal evaluations on 2026-11-04 and released results on 2026-11-19; the 2026-12-03 FAQ says the next cycle's timing/rules await announcement. Existing version/task controls do not establish a new submission window. | [Official site](https://agentmemoryleaderboard.ai/), [rules](https://agentmemoryleaderboard.ai/rules), [post-cycle FAQ](https://agentmemoryleaderboard.ai/blog?lang=zh&post=phase2-post-competition-faq-20261203). The repository's [AML adapter](aml.md) is preparation, not an accepted evaluation. | 2026-12-09 |

## How to record the next result

For each selected track, preserve the exact source and harness revisions,
dataset revision, configuration, complete per-item results, exclusions, and
resource measurements. Use the organizer's definitions and disclose model or
preprocessing choices that affect comparison. A retrieval-only track and an
answer-quality track should retain their own names and denominators.

Freeze each candidate before its reporting run. Diagnose failures on designated
development material or separately created cases; do not select changes on a
public test score and then describe that score as an independent holdout result.
For a small public diagnostic such as PrecisionMemBench, disclose that its
cases are visible and report the scope of any development exposure.

Record publication status with concrete evidence: local run artifacts; then a
submission PR, form receipt, or server receipt; then maintainer acceptance; and
finally the published row, track, metric, date, and rank if the board assigns
one. Until the last stage, an official position remains unmeasured.
