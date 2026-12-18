# Public leaderboard checks · 18 December 2026

This snapshot covers organizer sites, GitHub submissions and public Hugging Face records checked before the round 19 changes. No new organizer-confirmed first place surfaced. The search cannot rule out unindexed boards.

## Counting rule

Require an open entry route, a public ranking and at least six distinct scored projects. Count a scored organizer project once. Group versions, models, settings, retrieval budgets and dataset splits by project. Exclude controls, unscored adapters, placeholder rows and imported duplicates. A measured zero counts. Keep ties separate from sole first place.

## Submission history

Product PRs [14](https://github.com/Afloat16/AI-Memory-Book/pull/14) through [20](https://github.com/Afloat16/AI-Memory-Book/pull/20), including [round 11](https://github.com/Afloat16/AI-Memory-Book/pull/15), had merged. [PR 21](https://github.com/Afloat16/AI-Memory-Book/pull/21) was open at `193d90d`. The [previous audit](https://github.com/Afloat16/AI-Memory-Book/tree/ec32ffe4af5f446ead9810f13091416620d80478/benchmarks/reports/round18-20261217) records per-board counts and run receipts.

- [JamJet](https://jamjet.dev/benchmarks/engram-longmemeval/) lists six projects including Engram, counting Zep and Graphiti together. Chronos leads at 95.6% on 500 questions. The organizer requires the official GPT-4o mini judge. It retained [WARM's frozen run](https://github.com/jamjet-labs/engram/issues/12) and excluded a later configuration selected after seeing the full results. Our [issue 20](https://github.com/jamjet-labs/engram/issues/20) remains open with 449/500 submitted and no published placement. A tie takes 29 more correct answers and an outright lead takes 30.
- [ADEBench 8](https://github.com/adecubed/adebench/pull/8) merged. [ADEBench 9](https://github.com/adecubed/adebench/pull/9), [PrecisionMemBench 22](https://github.com/tenurehq/precisionMemBench/pull/22), [ATM-Bench 18](https://github.com/atmbench/atmbench.github.io/issues/18), [MemoryStackBench 2](https://github.com/aetna000/MemoryStackBench/pull/2), [AMB 112](https://github.com/hindsightai/agent-memory-benchmark/pull/112) and [MemOS 129](https://github.com/Markgatcha/memos/pull/129) remained open. Retain the existing [AMA-Bench](https://huggingface.co/spaces/AMA-bench/AMA-bench-Leaderboard) receipt pending verification.
- [TeamMemBench 2](https://github.com/Vibernt/TeamMemBench/pull/2), [Bench'd 7](https://github.com/benchdai/harness/pull/7), [RonsenbergVI 311](https://github.com/RonsenbergVI/agent-memory-benchmarks/issues/311) and [GiulioDER 124](https://github.com/GiulioDER/agent-memory-bench/pull/124) concern adapters or inclusion. [ColdStack 36](https://github.com/coldstack-dev/coldstack/pull/36) already covers the [four-row preview](https://github.com/Afloat16/coldstack/tree/preview/ai-memory-book-arena-20261215), two systems and two controls.

## Other candidates

| Source | Finding |
| --- | --- |
| [FrontierMemory v1.2](https://frontiermemory.com/) | 32 rows reduce to five harnesses. Letta Dream, Claude Managed Agents, Prime Agent, Hermes Agent and OpenAI Agents SDK. |
| [MemVerdict](https://memverdict.com/) and [OrgMemBench](https://github.com/JackCGardner/OrgMemBench) | Four systems each. MemVerdict's six pilot rows include plain RAG and full context. Graphiti was withdrawn. |
| [MemGUI-Bench](https://github.com/lgy0404/MemGUI-Bench/tree/3fb01b6cc0d13e287c67f488c76f449df7d65558/docs/data/agents) | 22 model rows and seven workflow rows. Grouping the MobileAgent pair and AndroidWorld pair leaves five workflow projects. Two workflows declare long-term memory. |
| [KurvTech](https://github.com/KurvTech/cleanroom-bench/tree/96dac0c3656d15ef8f9ba5725b5e603c13d2f912) | Axis 2 reports ClaimDB and six peers in paired experiments. Adapter PRs are welcome. A common public ranking could not be verified from the archive or dashboard. |
| [OpenHaulBench](https://github.com/open-haul/open-haul-bench/blob/main/SUBMITTING.md) and [AML](https://agentmemoryleaderboard.ai/evaluation) | OpenHaulBench explicitly declines to rank submissions. AML materials submission remains closed. |
