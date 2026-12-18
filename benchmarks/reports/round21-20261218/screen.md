# Entry and comparison checks · 18 December 2026

We count each measured project once. We exclude unmeasured adapters, variants
of an already counted system, controls and standalone reference baselines.
We list imported results separately. Our entry threshold is six distinct
projects with scores and a route to public ranking. See the
[round 20 counts](../round20-20261218/) and [broader screen](../round19-20261218/screen.md).
Search coverage is limited to the publicly accessible sources we could identify.

## Follow-up checks

- [ColdStack 36](https://github.com/coldstack-dev/coldstack/pull/36)
  contains a DCO sign-off. The signed commit 7a617ee7 and the
  [preview](https://github.com/Afloat16/coldstack/tree/2979fa57d4244e16e9971a24d6aa8ba78b549315)
  both have tree c3a95b988398b9358698d0de17f78e8588b4e22a. The
  [four-column table](https://github.com/Afloat16/coldstack/blob/7a617ee7dfae717e95e8b40e458a11c9976996fb/benchmarks/memory-arena/results/LEADERBOARD.md)
  has two projects and two controls. All after-compaction question passes
  were 100% versus 90.6% for ColdMemory. This is an earlier development
  comparison. There is no new sealed result or aggregate ranking.
- [MemOS 129](https://github.com/Markgatcha/memos/pull/129) remains open.
  [The table](https://memos.readthedocs.io/en/latest/benchmark-leaderboard/)
  reports one system in several tests. It does not meet the participation threshold.
- [DolphinBench](https://dolphinbench.ai/leaderboard/results.json) has 13
  configurations, four separate memory projects (Mem0, Honcho, Hindsight and
  Supermemory) and harness built-ins. Its self-submitted table returned zero
  rows on this check. Public self-submission alone is unverified.
- [LongMemEval V2](https://xiaowu0162.github.io/longmemeval-v2/) has three
  Small submissions and zero Medium submissions. Operating points and reference
  methods are not separate entries. [AML](https://agentmemories.ai/evaluation)
  is closed to new materials.
- [JamJet 20](https://github.com/jamjet-labs/engram/issues/20) remains at
  449/500 submitted. [Chronos](https://jamjet.dev/benchmarks/engram-longmemeval/)
  has 478/500. The frozen attempt was not repeated to select a higher score.
  [Bench'd 7](https://github.com/benchdai/harness/pull/7),
  [TeamMemBench 2](https://github.com/Vibernt/TeamMemBench/pull/2),
  [GiulioDER 124](https://github.com/GiulioDER/agent-memory-bench/pull/124)
  and [RonsenbergVI 311](https://github.com/RonsenbergVI/agent-memory-benchmarks/issues/311)
  remain open. Adapter or inclusion requests do not confer a rank.
