# AI-Memory-Book · Public benchmark audit · 17 December 2026

This is a maintainer's working record. None of these measurements establishes an organizer-confirmed first place. Count a project once per board, even if several models, releases or retrieval budgets have rows. Count a scored organizer system explicitly. Exclude controls, unrun placeholders and bare directory listings. A published score of zero counts if the run actually took place. Eligibility for outreach here requires more than five distinct scored systems and a public submission and ranking route. An adapter contribution can precede a scored submission.

## Public development measurements

- [Product PR 21](https://github.com/Afloat16/AI-Memory-Book/pull/21), [trajectory results](https://github.com/Afloat16/AI-Memory-Book/blob/193d90d0a53c83ebfb3f099bfe5eaec33836e37e/benchmarks/trajectory/action-results.json). Search, focus and focus with action completion retained 2,134, 2,400 and 2,400 complete named pairs out of 2,502 mentions. The corresponding complete action counts were 25,118, 23,409 and 27,506 out of 29,888. The last two modes each kept 15,764 complete nonempty observations. Each window had the same 32,000-byte cap. No model answers were graded.
- [PrecisionMemBench](precision/README.md). Control 52/77 and 3/12, candidate 77/77 and 12/12 in each of three local runs. The [subsequent Docker run](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50067255646/job/154353130412) built the actual submitted image and repeated both results. The image pins ec51cade. The next product commit changes trajectory handling only. The public examples influenced the rules. Client-side request order can still vary.
- [ATM-Bench](atm/README.md). Main and Hard Recall@10 went from 76.52% and 28.64% to 80.86% and 37.22% with the same local settings. Two independent builds matched, including the top ten lists. This is benchmark-tuned. No answer-quality score was submitted.
- [ADEBench file search](https://github.com/Afloat16/adebench/tree/7455ddcf36c8672e99350ca0837f352d744bf533/examples/ai_memory_book_report/document_search). 45/45 file probes across six builds. Core remained 51.9/55 on quick and 53.3/55 on public2. Full rose to 61.9/65 and 63.3/65. File search is outside the ranking metric.

### LongMemEval-S after judging

[Offline audit](jamjet/coverage.json) of the original fixed inputs, using only
public annotations for diagnosis after scoring. For 458 of 470 answerable
questions, all marked turns appeared verbatim in context. Of 51 misses,
39 had all marked turns, 8 had some, 2 had none, and 2 were abstention
questions. Multi-session and temporal reasoning accounted for 27 and 12
misses respectively. Restoring missing marked turns alone would leave most
of the gap unexplained. Matching turn text does not prove the annotations
are exhaustive or the context is easy to interpret.

To repeat the audit, use the [frozen client](https://github.com/Afloat16/AI-Memory-Book/tree/4c3a00ea8a67eeed40ef13ae29f40a64d9259b68/benchmarks/jamjet_20261217)
through its offline prepare step, then run
`python audit_coverage.py report.json source.json inputs.jsonl` with the
[original verdict file](https://github.com/Afloat16/AI-Memory-Book/blob/ebac88c7c4a3b06fdf86b93f5b5d81f8210e1470/benchmarks/reports/round18-20261217/jamjet/report.json).
No additional model calls are needed. The script verifies exact source and
input digests. Matching uses the date, role, unabridged text and occurrence
count. A partial excerpt cannot earn a complete match. IDs and annotations
are only read during this separate analysis.

## Ranked or publicly scored comparisons

These are point-in-time counts. Product boundaries can be ambiguous. The sources and conservative decisions below make the counts checkable. A pending request for inclusion is not proof of acceptance.

| Board and source | Counting rule | Entry status |
| --- | --- | --- |
| [JamJet LongMemEval-S](https://jamjet.dev/benchmarks/engram-longmemeval/) | Six scored systems including Engram. Zep / Graphiti counts once. An excluded judge variant and subsequent post-selection scores do not count. | [Issue 20](https://github.com/jamjet-labs/engram/issues/20) submitted. [449/500, 89.8% with the specified judge](https://github.com/Afloat16/AI-Memory-Book/tree/ebac88c7c4a3b06fdf86b93f5b5d81f8210e1470/benchmarks/reports/round18-20261217/jamjet). No official placement yet. |
| [TeamMemBench v2-Hard S1](https://github.com/Vibernt/TeamMemBench/tree/029bd3b581dac16f5ff46cdf8dae1d4bd7a586c0) | 13 rows less Oracle and Shared Artifacts controls and two in-harness Markdown baselines gives 9 upstream projects. S2 blanks do not count. | [PR 2](https://github.com/Vibernt/TeamMemBench/pull/2) adds S1 and S3 only. [Ubuntu 22.04 sandbox and v2 tests](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50071326546/job/154367309735) passed after missing local isolation and an unsuccessful [Ubuntu 24.04 probe](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50069527467). The [submission process](https://github.com/Vibernt/TeamMemBench/blob/main/CONTRIBUTING.md) requires a separate confined matrix and archived logs for a leaderboard entry. No score submitted. |
| [PrecisionMemBench](https://github.com/tenurehq/precisionMemBench/tree/61a712a1754e7d27b6dee42da32a2c214b003ece) | 13 single-turn provider rows. Even excluding vector, open-knowledge-format and the organizer's tenure leaves 10. Single-turn and session results do not create separate projects. | [PR 22](https://github.com/tenurehq/precisionMemBench/pull/22) updated in place. Publication is reserved to the maintainers. |
| [ADEBench](https://adebench.dev/) | 18 scored entries on the site. Merge the two Counterparts variants and the two agentmemory variants for 16 including ADE Brain. | [PR 8](https://github.com/adecubed/adebench/pull/8) merged. [PR 9](https://github.com/adecubed/adebench/pull/9) updated. A public Core match alone cannot establish a private holdout result or rank. |
| [ATM-Bench](https://atmbench.github.io/leaderboard.html) | Restrict to Memory rows with numerical recall. Main has 16 rows across 11 projects, Hard has 13 across 9. Collapse ScrapMem, Rolling-Memory, Memexa, Graphon, A-Mem and MemPalace variants within each split. Exclude separately labeled RAG and harness controls from these counts. | [Issue 18](https://github.com/atmbench/atmbench.github.io/issues/18) revised. Retrieval-only inclusion remains conditional. Main and Hard are two splits of one submission. |
| [AMA-Bench](https://huggingface.co/spaces/AMA-bench/AMA-bench-Leaderboard) | 18 verified entries. Exclude long context and the standalone embedding baseline for 16 named systems including AMA-agent. | Prior weekly submission awaits independent verification. The new retrieval experiment provides no replacement QA score. |
| [MemoryStackBench](https://aetna000.github.io/MemoryStackBench/) | 21 ranked runs. Combine three TencentDB runs and group the AutoGen Mem0 integration with Mem0 for 18. The toy adapter is outside the ranking. | [PR 2](https://github.com/aetna000/MemoryStackBench/pull/2) remains pending. 33/33 on the public suite is shared by multiple existing entries. |
| [Bench'd](https://benchd.ai/leaderboard) | 13 scored rows. Remove LLM Baseline and combine Mem0 and Mem0 OSS for 11. Ignore the unscored index entries. | [PR 7](https://github.com/benchdai/harness/pull/7) requests an independent run. No overall score. |
| [Agent Memory Benchmarks](https://github.com/RonsenbergVI/agent-memory-benchmarks/blob/main/RESULTS.md) | At k=10, 10 LoCoMo rows yield 8 distinct system keys. 8 LongMemEval rows yield 7 keys. | [Issue 311](https://github.com/RonsenbergVI/agent-memory-benchmarks/issues/311) is an inclusion request. |

## Other submissions and separate checks

- [ColdStack 36](https://github.com/coldstack-dev/coldstack/pull/36). The DCO-signed commit and [four-system preview](https://github.com/Afloat16/coldstack/tree/preview/ai-memory-book-arena-20261215) have identical Git trees, c3a95b988398b9358698d0de17f78e8588b4e22a. The preview contains two systems and two controls. It does not reach the project threshold.
- [AMB 112](https://github.com/hindsightai/agent-memory-benchmark/pull/112). The [run manifest](https://github.com/hindsightai/agent-memory-benchmark/blob/0bdeccdce268c9ca70330497d459f18a0e8c1f08/results-manifest.json) and [imported results](https://github.com/hindsightai/agent-memory-benchmark/blob/0bdeccdce268c9ca70330497d459f18a0e8c1f08/external_results.json) are separate. The port's PrecisionMemBench score cannot count as a second independent organizer result. Multiple AI-Memory-Book section providers count as one project.
- [MemOS 129](https://github.com/Markgatcha/memos/pull/129). The [current entries](https://github.com/Markgatcha/memos/blob/main/docs/benchmark-leaderboard.md#current-entries) contain multiple datasets for one system. Exclude the separate unverified claims register.
- [Agent-memory-bench 124](https://github.com/GiulioDER/agent-memory-bench/pull/124). The [eight arms](https://github.com/GiulioDER/agent-memory-bench#arms) include controls, retrieval references and a held product. They do not represent eight independently ranked products.
