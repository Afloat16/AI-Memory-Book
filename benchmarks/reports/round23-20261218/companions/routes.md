# LongMemEval entry routes checked on December 18, 2026

- [JamJet](https://jamjet.dev/benchmarks/engram-longmemeval/) has six
  ranked systems counting Engram itself and grouping Zep and Graphiti.
  Chronos leads on raw official-judge accuracy at 95.6%, or 478/500.
  [The existing entry](https://github.com/jamjet-labs/engram/issues/20)
  remains open at 462/500 with the earlier 449/500 retained in its
  description. Strictly beating the top raw count requires 17 additional
  correct answers. The organizer explicitly declined to rank a later
  WARM configuration selected after seeing all 500 results. The page
  does not promise eligibility for subsequent revisions. Prior full-set
  results informed our current work. No new result is claimed here.
- [OmniMemEval](https://github.com/MemTensor/OmniMemEval/blob/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7/docs/user_memory/results.md)
  has 18 measured backends on the LongMemEval-S reproduced column.
  The published maximum is 91.20 for Maasv. The [pending PR](https://github.com/MemTensor/OmniMemEval/pull/36)
  reports 480/500 with a different reader and prompt. It reuses the
  exact predictions graded under the original protocol at 462/500.
  The two prompt-specific scores cannot be merged.
- [LongMemEval-V2](https://xiaowu0162.github.io/longmemeval-v2/) accepts
  validated submissions through a [formal package](https://github.com/xiaowu0162/LongMemEval-V2/tree/main/leaderboard).
  The required reader and judge are Qwen3.5-9B and GPT-5.2.
  The [live data](https://xiaowu0162.github.io/longmemeval-v2/static/data/leaderboard.json)
  showed three Small submissions with five operating points in total.
  AgentRunbook-C v2 Online leads at +2.8231 LAFS gain. There were four
  references and two baselines. No Medium submissions were scored.
  Download SHA-256 was `28f8f5659746bdd39f317ae09ab0f2f14c5e366df70b95738009bb8672518581`.
- [MemVerdict](https://memverdict.com/) showed four measured projects
  on its 30-question pilot, two controls, a withdrawn Graphiti run
  and four planned systems. Its [intake](https://memverdict.com/methodology/)
  currently asks for a system and ingestion documentation by email.
  [WizeMe](https://github.com/zrk222/wizeme-benchmarks/blob/main/results/comparison-latest.json)
  lists four unique systems across its two LongMemEval comparison groups.
  [Glasshouse](https://github.com/wontopos/glasshouse) has an intake
  procedure but no verified submissions. [AML](https://agentmemories.ai/evaluation)
  reports materials closed. [Benchmark Almanac](https://www.benchmarkalmanac.com/submit/)
  collects already published results. We found no additional verified
  open ranking with six distinct scored systems in these checks.

Counts exclude blank or withdrawn runs, baseline controls, multiple
operating points for the same project and rows merely quoted from
external papers on the OmniMemEval page. JamJet specifically ranks
published results using its own evidence requirements.
