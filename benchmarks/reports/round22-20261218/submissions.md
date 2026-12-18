# Submission register · December 18, 2026

The host's decision determines whether a result is accepted or ranked.
An open issue or pull request is a submission record only. The following
snapshot covers the known GitHub entries checked during this round.

| Entry | State | Revision or type |
| --- | --- | --- |
| [coldstack-dev/coldstack #36](https://github.com/coldstack-dev/coldstack/pull/36) | open | `7a617ee7dfae` |
| [adecubed/adebench #8](https://github.com/adecubed/adebench/pull/8) | merged | `e85d73a65d07` |
| [Vibernt/TeamMemBench #2](https://github.com/Vibernt/TeamMemBench/pull/2) | open | `8d21796520ef` |
| [adecubed/adebench #9](https://github.com/adecubed/adebench/pull/9) | open | `e05e909efc2c` |
| [tenurehq/precisionMemBench #22](https://github.com/tenurehq/precisionMemBench/pull/22) | open | `ab545f3f53dd` |
| [hindsightai/agent-memory-benchmark #112](https://github.com/hindsightai/agent-memory-benchmark/pull/112) | open | `f2577ec612e3` |
| [benchdai/harness #7](https://github.com/benchdai/harness/pull/7) | open | `920b6df3d0c7` |
| [aetna000/MemoryStackBench #2](https://github.com/aetna000/MemoryStackBench/pull/2) | open | `9e471a2787ca` |
| [Markgatcha/memos #129](https://github.com/Markgatcha/memos/pull/129) | open | `cf9b35ac2418` |
| [GiulioDER/agent-memory-bench #124](https://github.com/GiulioDER/agent-memory-bench/pull/124) | open | `d4e6181d606d` |
| [MemTensor/OmniMemEval #36](https://github.com/MemTensor/OmniMemEval/pull/36) | open | `b8385a721323` |
| [XMUDeepLIT/MemSyco-Bench #2](https://github.com/XMUDeepLIT/MemSyco-Bench/pull/2) | open | `c13b4c3c9c37` |
| [jamjet-labs/engram #20](https://github.com/jamjet-labs/engram/issues/20) | open | Issue |
| [ATMbench/atmbench.github.io #18](https://github.com/ATMbench/atmbench.github.io/issues/18) | open | Issue |
| [RonsenbergVI/agent-memory-benchmarks #311](https://github.com/RonsenbergVI/agent-memory-benchmarks/issues/311) | open | Issue |

- [OmniMemEval, proposed table](https://github.com/Afloat16/OmniMemEval/blob/b8385a72132317c63a0a51c0b8c59fb0bfa6805c/docs/user_memory/results.md) includes all six user-memory columns. The local adapter suite passed 337 tests with 153 subtests. For the two columns above the published maximum, the LongMemEval-S reader and prompt differ, and PersonaMem v2 uses a supervised classifier. The latter dropped 20 training rows from a user also present in evaluation. All 5,000 evaluation items remain.
- JamJet and ATM use their original issues. The former reports the original LongMemEval grader on a fixed set of answers. The latter covers retrieval on public data, with no QS score. The Hard set is small. The MemSyco contribution is an adapter without a QA score.
- For ColdStack Arena, the [signed run submission](https://github.com/Afloat16/coldstack/commit/7a617ee7dfae717e95e8b40e458a11c9976996fb) and [four-system preview](https://github.com/Afloat16/coldstack/tree/2979fa57d4244e16e9971a24d6aa8ba78b549315) have the same five-file diff. The signed commit carries the DCO trailer. The table has four systems and two controls. Do not count the controls as independent systems.
- [AI-Memory-Book main](https://github.com/Afloat16/AI-Memory-Book/commit/a275275eb38183df564e374331cfa3e9ee33a326) includes PRs #14 through #21. [#22](https://github.com/Afloat16/AI-Memory-Book/pull/22), [#23](https://github.com/Afloat16/AI-Memory-Book/pull/23) and [#24](https://github.com/Afloat16/AI-Memory-Book/pull/24) were open. Pinned scored inputs precede the latest [calendar range and tally additions](https://github.com/Afloat16/AI-Memory-Book/blob/04b97975eda560815b30c820eb9582337c15be85/docs/dated-evidence.md). Those additions passed 142 local tests on each of the Python and native backends, including the upstream V2 integration. They did not change existing answer records.
- No second AMA-Bench submission was made. The earlier receipt and a newer local candidate remain distinct. See the [earlier submission screen](../round21-20261218/screen.md) for prior work. A weekly submission rule applies.
