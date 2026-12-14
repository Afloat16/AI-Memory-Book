# Round 9: independent arithmetic audit of the hosted batched guard run

The complete raw journal confirms lower **p50 in 12/12 groups**, lower **sample p95 in 12/12 groups**, and lower **paired round medians in 144/144 group-round pairs**. This run also contains **8 slower batched repetition pairs out of 720** and **one slower group maximum**; all are disclosed below.

This audit reads existing bytes and performs arithmetic with the Python standard library. It does not import or execute a ranker, scorer, provider, benchmark, test suite or timer. Frozen source files, plans, workflows and raw evidence are unchanged.

## Evidence and integrity

- [Public hosted run 49301470784](https://github.com/Afloat16/AI-Memory-Book/actions/runs/49301470784), job `151694622110`, attempt `1`, artifact `16757863380`.
- Published source [`3662e8d0f599228cc84806d5a91ad2dd4dcfa5f4`](https://github.com/Afloat16/AI-Memory-Book/tree/3662e8d0f599228cc84806d5a91ad2dd4dcfa5f4); its sole parent is `110a859eaf1da61b541fc0447a6ce0429bff479a`.
- Downloaded artifact: **462,864 bytes**, SHA256 `3ffe425855d81af7791b3773478ad56b2b8b839665d3b933c8fa7b708f3a1d9f`. All **58 manifest payload files**, plus the manifest itself, match both the extracted bytes and all **59 ZIP members**.
- Synthetic plan SHA256 `9393fb4f97b61991f0fe76cac7b1d4087325a4809fef1dafc28a53c549929248`; replay plan SHA256 `bf9caca70009bb3a59c23013671f02d2a53b81e5e0f457b5122372c2f8be368b`. Nested plans, activation and frozen source/host pins match the committed source.
- Raw journal SHA256 `4125d70e41b155d7bb1ccfa158ec2d29416740a599f79eef2d2e1a393b3f03d0`. Exactly **1,440 unique timed records**, **12 groups**, **60 samples per arm/group**, **144 paired round medians**, and **720 repetition pairs** match the prescribed complete AB/BA journal order.
- Phase timestamps show `verify → install → prepare → contracts → synthetic → replay → archive` with no phase overlap. Native contracts ran **52 + 7 + 13 = 72 tests**, with zero failures, errors, skips, expected failures or unexpected successes.
- Every raw receipt digest matches its group/preflight digest. The frozen runner compares complete spans and guard receipts immediately after every timed call before writing that row. Synthetic full receipt objects are not saved in the timing artifact; this arithmetic audit verifies digest links and the fail-closed execution evidence without reconstructing those objects.

The accompanying `hosted-analysis.json` contains all 12 complete wall/CPU summaries, every one of the 144 paired round medians, all slower repetition pairs, maximum-call coordinates, identity checks and exact evidence hashes.

## Protocol and interpretation

The baseline is the already optimized **shared-ranking** implementation. The candidate adds request-local batching of anchor-word normalization. The timed interval starts with a prepared source index and includes both unchanged allocations and the complete occurrence guard, including every batching step. Source-index construction, native ingestion, routing, persisted-store reads, official CLI, model inference and end-to-end latency are outside this interval.

The authored source has 16, 128 or 512 sections. Q1 is “What records can an auditor inspect?”; Q2 is “Define Register and 12.5% inspection adjustment”. Each request uses `k=5`, with budget 384 tokens at 16 sections and 4,096 tokens at the other sizes. “Cold” clears the Porter normalization dictionary before each call; “warm” restores the same saved dictionary before each arm. These operations are outside the timer. Operating-system caches are not reset. There is no query-answer/result cache or token-count memo.

Each group has 12 rounds and five repetitions per arm per round. The arm order alternates by round: shared then batched on even zero-based rounds, batched then shared on odd rounds. p50 is the median of 60 samples. Sample p95 is the nearest-rank 57th sorted sample of 60, which is the fourth largest observation. A ratio is **batched ÷ shared**; values below 1 indicate lower measured time. No record was removed, trimmed or selected through a rerun.

## All 12 wall-time distributions

| Sections / query / dictionary | Shared p50 ms | Batched p50 ms | p50 ratio | Shared p95 ms | Batched p95 ms | p95 ratio |
|---|---:|---:|---:|---:|---:|---:|
| 16/Q1/cold-normalizer | 9.145970 | 2.462817 | 0.269279 | 9.899298 | 2.640460 | 0.266732 |
| 16/Q1/warm-normalizer | 2.058952 | 1.768156 | 0.858765 | 2.305313 | 1.864457 | 0.808765 |
| 16/Q2/cold-normalizer | 9.583046 | 2.541000 | 0.265156 | 9.912127 | 2.695002 | 0.271889 |
| 16/Q2/warm-normalizer | 2.058070 | 1.786465 | 0.868029 | 2.123399 | 1.866381 | 0.878959 |
| 128/Q1/cold-normalizer | 38.332997 | 17.104350 | 0.446204 | 41.349712 | 20.067874 | 0.485321 |
| 128/Q1/warm-normalizer | 18.945031 | 16.134166 | 0.851631 | 19.445537 | 17.635382 | 0.906912 |
| 128/Q2/cold-normalizer | 38.309481 | 18.046889 | 0.471082 | 39.106680 | 18.443924 | 0.471631 |
| 128/Q2/warm-normalizer | 19.772957 | 16.985274 | 0.859015 | 20.132886 | 17.335198 | 0.861039 |
| 512/Q1/cold-normalizer | 59.472974 | 37.269045 | 0.626655 | 62.396312 | 38.996311 | 0.624978 |
| 512/Q1/warm-normalizer | 38.093248 | 36.350079 | 0.954239 | 45.678692 | 40.627315 | 0.889415 |
| 512/Q2/cold-normalizer | 55.136673 | 37.955511 | 0.688390 | 57.814238 | 39.290028 | 0.679591 |
| 512/Q2/warm-normalizer | 37.946098 | 35.929301 | 0.946851 | 44.653443 | 37.441446 | 0.838490 |

Across the six cold-dictionary groups, p50 reductions range from **31.16% to 73.48%**. Across the six warm-dictionary groups, they range from **4.58% to 14.84%**. These are group-specific descriptive ranges; no pooled end-to-end speedup is inferred.

### Every minimum and maximum

| Group | Shared min ms | Batched min ms | Min ratio | Shared max ms | Batched max ms | Max ratio |
|---|---:|---:|---:|---:|---:|---:|
| 16/Q1/cold-normalizer | 8.537260 | 2.310211 | 0.270603 | 91.245585 | 5.511488 | 0.060403 |
| 16/Q1/warm-normalizer | 2.016677 | 1.732388 | 0.859031 | 2.621371 | 2.204471 | 0.840961 |
| 16/Q2/cold-normalizer | 9.011156 | 2.410893 | 0.267545 | 12.562853 | 3.738899 | 0.297615 |
| 16/Q2/warm-normalizer | 1.985751 | 1.732558 | 0.872495 | 2.458916 | 2.242548 | 0.912007 |
| 128/Q1/cold-normalizer | 36.892837 | 16.356214 | 0.443344 | 65.052477 | 24.434782 | 0.375616 |
| 128/Q1/warm-normalizer | 18.304043 | 15.326262 | 0.837316 | 33.198172 | 21.509266 | 0.647905 |
| 128/Q2/cold-normalizer | 36.936531 | 17.249809 | 0.467012 | 44.212137 | 19.096079 | 0.431919 |
| 128/Q2/warm-normalizer | 19.074867 | 16.258411 | 0.852347 | 20.399219 | 17.615311 | 0.863529 |
| 512/Q1/cold-normalizer | 56.967197 | 35.396670 | 0.621352 | 73.045325 | 39.100087 | 0.535285 |
| 512/Q1/warm-normalizer | 36.658467 | 34.759748 | 0.948205 | 59.424260 | 59.893660 | 1.007899 |
| 512/Q2/cold-normalizer | 53.009648 | 35.749049 | 0.674388 | 63.629085 | 41.163339 | 0.646926 |
| 512/Q2/warm-normalizer | 36.625623 | 34.608505 | 0.944926 | 56.895862 | 52.213788 | 0.917708 |

**All group-maximum regressions:** `512/Q1/warm-normalizer` is the only one. The batched maximum is **59.893660 ms**, versus **59.424260 ms** for shared: **+0.469400 ms (+0.7899%)**. Those maxima occur at different coordinates and are descriptive distribution endpoints. The corresponding raw calls and CPU intervals are retained in JSON. All 12 p50s and p95s are lower, but that does not imply that every request became faster.

### Paired round medians and all slower repetition pairs

| Group | Faster round medians / 12 | Round ratio minimum | Round ratio median | Round ratio maximum | Slower repetition pairs / 60 |
|---|---:|---:|---:|---:|---:|
| 16/Q1/cold-normalizer | 12 | 0.264685 | 0.267102 | 0.272322 | 0 |
| 16/Q1/warm-normalizer | 12 | 0.764206 | 0.857887 | 0.866118 | 0 |
| 16/Q2/cold-normalizer | 12 | 0.261872 | 0.264911 | 0.267319 | 0 |
| 16/Q2/warm-normalizer | 12 | 0.863016 | 0.868730 | 0.876675 | 1 |
| 128/Q1/cold-normalizer | 12 | 0.444554 | 0.447813 | 0.458748 | 0 |
| 128/Q1/warm-normalizer | 12 | 0.842235 | 0.849479 | 0.865527 | 1 |
| 128/Q2/cold-normalizer | 12 | 0.459746 | 0.472802 | 0.477368 | 0 |
| 128/Q2/warm-normalizer | 12 | 0.848921 | 0.860494 | 0.867294 | 0 |
| 512/Q1/cold-normalizer | 12 | 0.618165 | 0.626521 | 0.633252 | 0 |
| 512/Q1/warm-normalizer | 12 | 0.927027 | 0.951713 | 0.974046 | 5 |
| 512/Q2/cold-normalizer | 12 | 0.665225 | 0.688329 | 0.695568 | 0 |
| 512/Q2/warm-normalizer | 12 | 0.811183 | 0.952851 | 0.965450 | 1 |

Every one of the **144 paired round medians** is lower for batched. At repetition granularity, **712 pairs are faster and 8 are slower**, with no ties. The complete slower list follows. Round and repetition numbers are zero-based. AB means shared then batched; BA means batched then shared. CPU values are process CPU intervals for the same raw calls.

| Group | Round / rep | Order | Shared wall ms | Batched wall ms | Wall ratio | Shared CPU ms | Batched CPU ms | CPU ratio |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| 16/Q2/warm-normalizer | 8 / 2 | AB | 2.015025 | 2.242548 | 1.112913 | 2.016108 | 2.244208 | 1.113139 |
| 128/Q1/warm-normalizer | 6 / 2 | AB | 18.823598 | 19.259597 | 1.023162 | 18.827599 | 19.263540 | 1.023154 |
| 512/Q1/warm-normalizer | 0 / 3 | AB | 38.770419 | 40.627315 | 1.047895 | 38.759976 | 40.631530 | 1.048286 |
| 512/Q1/warm-normalizer | 5 / 4 | BA | 38.734498 | 41.744878 | 1.077718 | 38.739276 | 41.749727 | 1.077711 |
| 512/Q1/warm-normalizer | 10 / 0 | AB | 45.678692 | 59.893660 | 1.311195 | 45.675335 | 59.896931 | 1.311363 |
| 512/Q1/warm-normalizer | 10 / 2 | AB | 37.740747 | 40.786178 | 1.080693 | 37.735790 | 40.780471 | 1.080684 |
| 512/Q1/warm-normalizer | 11 / 1 | BA | 37.341214 | 40.109446 | 1.074133 | 37.345267 | 40.113166 | 1.074116 |
| 512/Q2/warm-normalizer | 1 / 2 | BA | 37.943765 | 38.688541 | 1.019628 | 37.947455 | 38.683693 | 1.019402 |

## CPU and SQLite diagnostics

The process-CPU interval surrounds the adjacent wall-clock reads, so CPU time can slightly exceed the narrower wall interval. It is a diagnostic and is not substituted for wall latency. The CPU summaries below are independently recomputed from all raw `process_cpu_ns` values. CPU p50 and sample p95 are lower in all 12 groups. Raw call values alone do not establish a causal explanation for a spike, and no spike is discarded.

| Group | Shared CPU p50 ms | Batched CPU p50 ms | CPU p50 ratio | Shared CPU p95 ms | Batched CPU p95 ms | CPU p95 ratio | SQLite shared → batched |
|---|---:|---:|---:|---:|---:|---:|---|
| 16/Q1/cold-normalizer | 9.149180 | 2.465584 | 0.269487 | 9.904076 | 2.646218 | 0.267185 | 38 → 2 |
| 16/Q1/warm-normalizer | 2.060064 | 1.769314 | 0.858864 | 2.307202 | 1.865613 | 0.808604 | 0 → 0 |
| 16/Q2/cold-normalizer | 9.593587 | 2.543846 | 0.265161 | 9.917015 | 2.698245 | 0.272082 | 40 → 2 |
| 16/Q2/warm-normalizer | 2.059182 | 1.787632 | 0.868127 | 2.125341 | 1.868397 | 0.879105 | 0 → 0 |
| 128/Q1/cold-normalizer | 38.339174 | 17.109627 | 0.446270 | 41.345895 | 20.073257 | 0.485496 | 102 → 2 |
| 128/Q1/warm-normalizer | 18.947973 | 16.133519 | 0.851464 | 19.448836 | 17.637884 | 0.906886 | 0 → 0 |
| 128/Q2/cold-normalizer | 38.315139 | 18.052247 | 0.471152 | 39.111361 | 18.451678 | 0.471773 | 95 → 2 |
| 128/Q2/warm-normalizer | 19.777777 | 16.990233 | 0.859057 | 20.138656 | 17.339640 | 0.861013 | 0 → 0 |
| 512/Q1/cold-normalizer | 59.478543 | 37.270815 | 0.626626 | 62.402790 | 38.989609 | 0.624806 | 115 → 2 |
| 512/Q1/warm-normalizer | 38.098014 | 36.348689 | 0.954084 | 45.675335 | 40.631530 | 0.889573 | 0 → 0 |
| 512/Q2/cold-normalizer | 55.135393 | 37.951261 | 0.688328 | 57.819723 | 39.296267 | 0.679634 | 92 → 2 |
| 512/Q2/warm-normalizer | 37.946815 | 35.933149 | 0.946935 | 44.659359 | 37.441340 | 0.838376 | 0 → 0 |

The recorded cold-dictionary SQLite connection counts fall from **38, 40, 102, 95, 115 and 92** to **2 in every group**. Warm-dictionary counts are **0 for both arms in every group**. These counts come from separate real calls made outside timing by the frozen runner, using an instrumented connection wrapper absent from all timed calls. They are bound to the verified result file but cannot be independently recounted from the timing journal; this audit executes no new diagnostic calls.

## Runtime, source and historical parity

The actual hosted environment reports Python **3.12.16**, SQLite **3.46.1**, tiktoken **0.12.0**, native memory-book **0.13.0**, and **AMD EPYC 9V45 96-Core Processor** with **4 logical CPUs**. The native binary originates in the current submission and has SHA256 `2fbe66be10589783a46b982223ac6bbd4a7661cb610d9ddc071a192d4ba2ada1`. Source and loaded-module identities match the published commit; the 18-file runtime fingerprint, tokenizer tables, source snapshots and original-input digests remain unchanged before and after execution. All three wrapper phase identities are equal.

The contract module-origin inventories grow from 67 to 70 entries because tests lazily import `memory_book.context_budget`, `memory_book.segmentation` and `memory_book.store`. No existing entry changes or disappears. Each added module matches the committed current source. This is explicitly distinguished from an exact whole-inventory equality claim.

The separate source replay has **776 query rows and 776 complete guard rows exactly equal, in order and full JSON content, to the committed historical references**. This audit decompresses and compares those existing rows; it does not call the scorer. The stored score mean remains **0.8672520422724044**, with **512 adopted / 264 fallback** guard decisions, **36,616 protected occurrences**, and a maximum joined budget of **4,096 tokens**. All **714 original documents**, **776 original questions/gold**, and their recorded input fingerprints are unchanged. Official CLI invocations, native-store ingestions and model calls are all zero in this source replay.

## Limits of the finding

This is one frozen synthetic run over six authored source/query fixtures under two dictionary states. Its 60 samples per arm/group provide descriptive sample p95 values; they do not establish population-tail bounds, independent statistical significance, production end-to-end latency or all-workload improvement. Round/repetition pairs are not assumed independent. The old and new implementations were measured on the same host in this run; no latency comparison with a different historical host is made.

The historical 776-query check establishes exact regression parity on already exposed data. It does not demonstrate an increase in retrieval quality, unseen-holdout generalization, a new official CLI/native-store score or an organizer-confirmed leaderboard rank. The next official evaluation must be described separately and retain the same source/input integrity requirements.

## Reproducing the numerical summary without executing the benchmark

Point `artifact` at the extracted artifact directory. This short standard-library calculation reproduces the 12 p50/p95/min/max tables and the paired counts directly from the original raw journal:

```python
import json, math, statistics
from pathlib import Path
artifact = Path("round9-batched-49301470784")
rows = [json.loads(x) for x in
        (artifact / "synthetic/raw-calls.jsonl").read_text().splitlines()]
groups = list(dict.fromkeys(r["group"] for r in rows))
round_ratios, repetition_ratios = [], []
for group in groups:
    arms = {a: [r for r in rows if r["group"] == group
                and r["implementation"] == a] for a in ("shared", "batched")}
    for arm, records in arms.items():
        t = sorted(r["elapsed_ns"] for r in records)
        print(group, arm, [x / 1e6 for x in
              (statistics.median(t), t[math.ceil(.95 * len(t)) - 1],
               min(t), max(t))])
    for n in range(12):
        current = {a: [r for r in v if r["round"] == n]
                   for a, v in arms.items()}
        med = {a: statistics.median(r["elapsed_ns"] for r in v)
               for a, v in current.items()}
        round_ratios.append(med["batched"] / med["shared"])
        for rep in range(5):
            pair = {a: next(r["elapsed_ns"] for r in v
                            if r["repetition"] == rep)
                    for a, v in current.items()}
            repetition_ratios.append(pair["batched"] / pair["shared"])
print("round pairs", len(round_ratios), "faster", sum(x < 1 for x in round_ratios))
print("repetition pairs", len(repetition_ratios),
      "slower", sum(x > 1 for x in repetition_ratios))
```
