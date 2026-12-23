# Public results and submissions · 23 December 2026

This is a snapshot before the Round 24 submissions. Rows from different readers,
budgets and grading prompts are not controlled comparisons. A merged adapter
can exist without any reported number.

## OmniMemEval

[Summary at f3d8d35](https://github.com/MemTensor/OmniMemEval/blob/f3d8d35cfce8aead40e028eaea243f0fc25a162a/docs/user_memory/results.md#result-summary).
The positions below count strictly higher numeric cells plus one, excluding
dashes and separate reference tables. The maintainers merged the contributor
row in [#36](https://github.com/MemTensor/OmniMemEval/pull/36) on December 18.
The numbers come from the contributor runs, with different models and budgets.
The table does not award official benchmark titles.

| Column | AI-Memory-Book | Position among numeric rows | Best other row | Difference |
| --- | ---: | ---: | --- | ---: |
| LoCoMo | 92.14 | 1 / 21 | Counterparts 90.97 | +1.17 |
| LongMemEval | 96.00 | 1 / 19 | Maasv 91.20 | +4.80 |
| BEAM 100K | 75.90 | 3 / 18 | Maasv 76.38 | −0.48 |
| BEAM 10M | 68.29 | 1 / 15 | Maasv 65.09 | +3.20 |
| PersonaMem v2 | 54.36 | 1 / 16 | MemOS 40.58 | +13.78 |
| HaluMem | 83.76 | 6 / 17 | EverOS 88.66 | −4.90 |

The separate [BEAM 100K checkpoint](https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round23-20261218/beam100k)
still lacks 71 judgments for 26 of 400 questions. Even its optimistic
bound rounds to 76.38. The older complete run is the only reported score.
HaluMem would need 171 additional correct decisions to exceed 3,074 of
3,467 under the same scoring. New evidence coverage cannot resolve whether
the reader handles that evidence correctly.

## Other results

* [JamJet LongMemEval-S](https://jamjet.dev/benchmarks/engram-longmemeval/)
  lists the first run fourth of seven at 89.8%, behind Chronos at 95.6%.
  The [maintainer](https://github.com/jamjet-labs/engram/issues/20#issuecomment-7979410794)
  counted 449 and 462 positive verdicts. The 92.4% update is a footnote
  because it followed full-set development. The 96% OmniMemEval judgment
  uses a different prompt.
* The ATM-Bench [Main](https://github.com/ATMbench/atmbench.github.io/blob/33fa6738888ef855ffed97174b730ea6e92b2266/leaderboard.html)
  maximum Recall@10 is 94.05% for RE-call among 22 numeric Memory/RAG rows,
  or 92.32% for Memexa v2 within Memory. [Hard](https://github.com/ATMbench/atmbench.github.io/blob/33fa6738888ef855ffed97174b730ea6e92b2266/static/js/atm_hard_rows.js)
  has 16 numeric rows, led by duorou-memory at 80.76%. AI-Memory-Book
  does not appear in either table. The earlier local 80.8311% is just
  0.0711 points above that Hard value on 31 questions. The site primarily
  ranks answer quality. We have no QS measurement.
* [AMA-Bench verified rows](https://huggingface.co/spaces/AMA-bench/AMA-bench-Leaderboard/blob/28caca2eb9017d3ea403baaccef13be0517a6867/data/agent.jsonl)
  now include 21 verified entries. GCompact Graph (MiMo-V2.6-Pro) averages
  80.8863% over the 24 cells, and TAM 14.7.0 scores 74.8529%.
  There is no verified AI-Memory-Book row. The 71.36% local result is
  9.53 points behind the high. The earlier receipt does not cover it.
* [ADEBench](https://github.com/adecubed/adebench/tree/02784f2b66ee4b1632850fd0142fa6c64c5ccaac)
  still shows Dakera at 51.9/55 on Quick Core. The newer local tie in
  #9 awaits review. The older adapter in #8 was merged. [TeamMemBench](https://github.com/Vibernt/TeamMemBench/pull/2)
  merged its S1/S3 integration on December 21 without ranking the backend.
* The [AMB manifest](https://github.com/hindsightai/agent-memory-benchmark/blob/f98e7c5a78f61a1f63fbfde71189f4d21dfcfbf2/results-manifest.json)
  lists Hindsight at 87.22% on neutral-filename LegalBench-RAG mini and
  94.97% with filenames. Only the neutral run matches the local 88.51%
  setting. The project is absent from the manifest.
* [MemoryStackBench](https://github.com/aetna000/MemoryStackBench/blob/e5abeb0c169fde2fbd8501ffa253310e52a09918/site/leaderboard/leaderboard.json)
  already has 13 perfect overall scores across 21 entries. A 33/33 local
  result has no unique lead. [PrecisionMemBench](https://github.com/tenurehq/precisionMemBench/tree/61a712a1754e7d27b6dee42da32a2c214b003ece)
  still has the wrapper under review. [Bench'd](https://benchd.ai/leaderboard)
  advertises 13 scored systems and 64 indexed entries. The submitted
  adapter is pending. The [landscape](https://github.com/MrPeppersDev/agent-infrastructure-landscape/blob/e642e807cbe512c56a07aa2115993115923434dd/data/landscape.json)
  does not include the proposed entry. Its draft positions are unpublished.

## GitHub register

The 15 entries from Round 22 and two associated landscape records were
checked individually. The two landscape records describe one proposal.

| Entry | State at check | Scope |
| --- | --- | --- |
| [MemTensor/OmniMemEval #36](https://github.com/MemTensor/OmniMemEval/pull/36) | merged | Six contributor results in the summary |
| [jamjet-labs/engram #20](https://github.com/jamjet-labs/engram/issues/20) | closed | 89.8% ranked, 92.4% in a note |
| [ATMbench/atmbench.github.io #18](https://github.com/ATMbench/atmbench.github.io/issues/18) | open | Retrieval only, QS unmeasured |
| [hindsightai/agent-memory-benchmark #112](https://github.com/hindsightai/agent-memory-benchmark/pull/112) | open | LegalBench-RAG mini, neutral files |
| [tenurehq/precisionMemBench #22](https://github.com/tenurehq/precisionMemBench/pull/22) | open | Native provider |
| [adecubed/adebench #9](https://github.com/adecubed/adebench/pull/9) | open | Updated Core reports |
| [aetna000/MemoryStackBench #2](https://github.com/aetna000/MemoryStackBench/pull/2) | open | Safety and preference tests |
| [coldstack-dev/coldstack #36](https://github.com/coldstack-dev/coldstack/pull/36) | open | Arena adapter and comparison |
| [adecubed/adebench #8](https://github.com/adecubed/adebench/pull/8) | merged | Initial native adapter and baseline |
| [Vibernt/TeamMemBench #2](https://github.com/Vibernt/TeamMemBench/pull/2) | merged | S1/S3 adapter only |
| [benchdai/harness #7](https://github.com/benchdai/harness/pull/7) | open | Local note adapter |
| [Markgatcha/memos #129](https://github.com/Markgatcha/memos/pull/129) | open | Three retrieval datasets |
| [GiulioDER/agent-memory-bench #124](https://github.com/GiulioDER/agent-memory-bench/pull/124) | open | Claude Code MCP arm |
| [XMUDeepLIT/MemSyco-Bench #2](https://github.com/XMUDeepLIT/MemSyco-Bench/pull/2) | open | Adapter only |
| [RonsenbergVI/agent-memory-benchmarks #311](https://github.com/RonsenbergVI/agent-memory-benchmarks/issues/311) | open | System listing |
| [MrPeppersDev/agent-infrastructure-landscape #546](https://github.com/MrPeppersDev/agent-infrastructure-landscape/issues/546) | open | Catalog intake |
| [MrPeppersDev/agent-infrastructure-landscape #547](https://github.com/MrPeppersDev/agent-infrastructure-landscape/pull/547) | open | Draft generated from #546 |
