# LongMemEval and LoCoMo entry routes · 18 December 2026

This check covers routes beyond OmniMemEval and JamJet. Each track needs at least six distinct projects with a published number and a way to enter a public ranking. Collapse alternate models, versions and latency settings. Exclude controls and empty rows. Keep rankings compiled from reports separate from results reproduced by an organizer.

## One additional public ranking accepts cited results

[AI Agent Infrastructure Landscape](https://mrpeppersdev.github.io/agent-infrastructure-landscape/analyses/benchmarks) publishes ranked lists from benchmark claims in a curated catalog. Its [submission form](https://mrpeppersdev.github.io/agent-infrastructure-landscape/submit) and [GitHub intake](https://github.com/MrPeppersDev/agent-infrastructure-landscape/blob/main/.github/ISSUE_TEMPLATE/intake.yml) are two ways to open the same system record. One record can include both measurements and a source URL for each. The curator reviews the record. A submission alone establishes no placement.

| Compiled list | Distinct projects in the displayed top eight | Highest displayed claim |
| --- | ---: | --- |
| [LongMemEval](https://mrpeppersdev.github.io/agent-infrastructure-landscape/analyses/benchmarks#lb-LongMemEval) | 8 | MemPalace 96.6% |
| [LoCoMo](https://mrpeppersdev.github.io/agent-infrastructure-landscape/analyses/benchmarks#lb-LoCoMo) | 8 | ByteRover 92.2% |

The [page](https://github.com/MrPeppersDev/agent-infrastructure-landscape/blob/main/web/src/routes/analyses/benchmarks/%2Bpage.svelte) limits each list to eight. Its [ranking code](https://github.com/MrPeppersDev/agent-infrastructure-landscape/blob/main/web/src/lib/analyses/benchmarks.ts) extracts absolute scores from performance or claims text, groups by catalog record, and combines LongMemEval split names. All eight shown on each list represent different named systems. Counts of catalog mentions would include systems without a comparable absolute score.

The existing public runs can be cited with the exact split, reader, judge, denominator and evaluation settings. Specify LongMemEval-S with 500 items and LoCoMo with 1,540 questions across four non-adversarial categories. Identify these as contributor runs. Reader and judge choices differ across reports. The catalog does not certify a matched-protocol win or confer an author-verified ranking.

## Original releases and additional comparisons

| Source | Eligibility and compatibility |
| --- | --- |
| [LongMemEval v1](https://github.com/xiaowu0162/LongMemEval) and [LoCoMo](https://touchstoneai.org/locomo.html) | The authors provide data and evaluation materials. I found no active author-run system ranking intake on those pages. |
| [LongMemEval V2 data](https://xiaowu0162.github.io/longmemeval-v2/static/data/leaderboard.json) and [guide](https://github.com/xiaowu0162/LongMemEval-V2/tree/main/leaderboard) | Three Small submissions including one by the organizers, zero Medium submissions, four references and two baselines. The form accepts paired web and enterprise runs at each latency setting. V1 QA scores cannot be reused. |
| [Agent Memory Benchmarks](https://github.com/RonsenbergVI/agent-memory-benchmarks/blob/main/RESULTS.md) | At k=10, LoCoMo has 10 rows from eight projects and LongMemEval XS-shared has eight from seven. Merge the Fraise variants. Its [workflow](https://github.com/RonsenbergVI/agent-memory-benchmarks/blob/main/CONTRIBUTING.md) runs adapters. Existing [request 311](https://github.com/RonsenbergVI/agent-memory-benchmarks/issues/311) covers inclusion. XS-shared differs from S. |
| [Bench'd](https://benchd.ai/docs) | The same 500 and 1,540 question counts do not establish compatibility. The host needs a signed harness manifest. [PR 7](https://github.com/benchdai/harness/pull/7) already requests a run. |
| [MemVerdict](https://memverdict.com/) | Its 30-question pilot has four projects plus plain RAG and full context. The withdrawn Graphiti run does not count. |
| [WizeMe](https://github.com/zrk222/wizeme-benchmarks/blob/main/results/comparison-latest.json) | Four systems in one LongMemEval group. The LoCoMo QA comparison uses 300 questions and two variants of one project. |
| [Core](https://github.com/RedPlanetHQ/core-benchmark#-leaderboard) and [Crossbench](https://github.com/devotion-ai-labs/crossbench#leaderboard) | Core invites full-run JSON and lists four projects. Crossbench has five projects with original LoCoMo F1, four with a judge pass rate, two controls and one unrun Mem0 variant. |
| [GlassBench](https://github.com/build-with-bala/glassbench/blob/main/results/leaderboard.json) and [Memoreal](https://github.com/kolivritech/longmemeval-memoreal-benchmark) | GlassBench uses a separate 96-item task and has five ranked rows including controls. Memoreal lists five LongMemEval systems and one LoCoMo-only comparison. |
| [Primitive Bench](https://github.com/primitive-bench/primitive-bench) and [Touchstone LongMemEval](https://github.com/qishengdong/touchstone-longmemeval) | The memory track and the live leaderboard respectively appear on roadmaps. |
| [Benchmark Almanac](https://www.benchmarkalmanac.com/benchmarks/longmemeval/) and [SOTA2](https://www.sota2.com/research/sota/long-term-agent-memory-evaluation-on-longmemeval) | The former lists language models. The latter collects paper results across protocols. I found no direct intake for this system's self-evaluations. |
