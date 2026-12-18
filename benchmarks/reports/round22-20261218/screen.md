# Additional public entry routes • 18 December 2026

Count one scored system per track. Merge versions, settings and shared aliases, and separate controls, unrun rows and imported scores. A published number alone does not establish an entry route. This supplements the earlier screens and is limited to the sources checked.

## Popular benchmarks

The original [LongMemEval](https://github.com/xiaowu0162/LongMemEval), [LoCoMo](https://github.com/snap-research/locomo) and [BEAM](https://mohammadtavakoli78.github.io/beam-light/) releases provide data and evaluation materials. We found no author-run intake for external system rankings on those original releases. An external [LoCoMo issue](https://github.com/snap-research/locomo/issues/33) requests such a facility. The [LongMemEval-V2 board](https://xiaowu0162.github.io/longmemeval-v2/) is distinct. The [JamJet S comparison](https://jamjet.dev/benchmarks/engram-longmemeval/) uses a separate protocol from OmniMemEval.

[OmniMemEval](https://github.com/MemTensor/OmniMemEval/blob/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7/docs/user_memory/results.md) lists 21 distinct measured backends across the six columns, with Zep and Graphiti together. Its [submission rules](https://github.com/MemTensor/OmniMemEval/blob/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7/CONTRIBUTING.md#submitting-benchmark-results) accept contributor runs through a reviewable adapter and the project pipeline. Each proposed score requires a reproducibility record and per-question evidence. Published references are excluded from these counts. The summary mixes reader configurations and is a public comparison table. No overall rank is defined.

| Reproduced column | Scored | Missing | Highest listed | Metric |
| --- | ---: | ---: | --- | --- |
| LoCoMo, four categories | 20 | 1 | Counterparts 90.97 | Judge accuracy |
| LongMemEval-S | 18 | 3 | Maasv 91.20 | Judge accuracy |
| BEAM 100K | 17 | 4 | Maasv 76.38 | Nugget score |
| BEAM 10M | 14 | 7 | Maasv 65.09 | Nugget score |
| PersonaMem v2 | 15 | 6 | MemOS 40.58 | Option matching |
| HaluMem | 16 | 5 | EverOS 88.66 | Judge accuracy |

## Other routes reviewed

| Route | Observed scope |
| --- | --- |
| [MemSyco-Bench](https://github.com/XMUDeepLIT/MemSyco-Bench/tree/3c3aa013ac5bee2f0e252fe8748644edc7f9af0a) | Issues and PRs for memory systems are welcome. The [sortable results](https://xmudeeplit.github.io/MemSyco-Bench-Leaderboard/) have six organizer-tested systems, three controls and five reader configurations per row. No explicit external score-admission protocol. |
| [Core LoCoMo](https://github.com/RedPlanetHQ/core-benchmark/tree/0a73c18a02b82a88885b8ea2f5b655d644d432c5#-leaderboard) | Invites full-run JSON. Four listed projects including Core. Its sample results use a different denominator from OmniMemEval. |
| [Engrava](https://github.com/sovantica/engrava-benchmark/blob/56f6af39224ff5aeb1055a4d866173ed867417b5/leaderboard.json) | Accepts result PRs under its own runner. Four separate comparison segments, one scored system. |
| [Crossbench](https://github.com/devotion-ai-labs/crossbench/tree/af149f3e5c04cade9d768d04d164031261c14258#leaderboard) | Original LoCoMo has five scored projects, two controls and one unrun Mem0 version. Graphiti has F1 only among the two pass rates. No published external score intake located. |
| [Past.dev BEAM](https://past.dev/benchmarks/beam) | Six projects overall, one host and five external sources. 100K has five reported numbers. No open submission instructions found. |
| [Glasshouse](https://github.com/wontopos/glasshouse) | Manifest review exists. Verified submissions are empty. |
| [Agora / RAMR](https://dancenitra.github.io/agora/public/leaderboard/) | Accepts systems via PR, three measured projects. |
| [LF Labs](https://github.com/LF-Labs-Inc/memory-bench/blob/main/docs/submit.md) | Draft procedure asks for a complete dev run and an adapter for private replay. Two systems in the published held-out comparison. |
| [LedgerMem Eval](https://github.com/getgaldo/getmnemo-eval/tree/bc25509bee323db1c34e08bd6db01e44047bd1ed) | Accepts adapter PRs. The four named integrations plus baseline do not establish five scored projects. The linked live results could not be verified. |
| [AML](https://agentmemories.ai/evaluation) | Materials submission closed. Its generic API guide still describes the workflow. |

The primary pages for [MemoryAgentBench](https://github.com/HUST-AI-HYZ/MemoryAgentBench), [MemoryArena](https://memoryarena.github.io/), [MemBench](https://github.com/import-myself/Membench), [THUIR MemoryBench](https://github.com/THUIR/MemoryBench), [Supermemory MemoryBench](https://github.com/supermemoryai/memorybench) and [Mem0's harness](https://github.com/mem0ai/memory-benchmarks) did not show a current external ranking process that we could verify. The older [Letta leaderboard](https://github.com/letta-ai/letta-leaderboard) is archived and compared language models inside Letta.
