# Hosted shared-ranking synthetic timings

The independent raw-record audit passes for all **12 groups, 432 calls, 216 repetition pairs and 72 group-round pairs**. Every published p50/p95 and ratio matches a fresh calculation from the original timings.

Shared ranking has lower pooled p50 in **12/12 groups**, with reductions from **1.2356% to 13.1206%**. Pooled p95 is lower in **9/12** and higher in **3/12**. All slower results remain below.

The six-round comparisons contain **70/72** lower shared round medians and **2/72** higher ones. These are repeated synthetic group-round measurements, not independent tasks.

## Complete pooled measurements

Q1: What records can an auditor inspect?  
Q2: Define Register and 12.5% inspection adjustment

Ratios are shared / frozen; values above one are slower. Times are milliseconds.

| Group | Frozen p50 | Shared p50 | p50 ratio | Frozen p95 | Shared p95 | p95 ratio |
|---|---:|---:|---:|---:|---:|---:|
| 16 / Q1 / cold-normalizer | 15.535636 | 15.343685 | 0.987644 | 16.508592 | 61.189525 | 3.706526 |
| 16 / Q1 / warm-normalizer | 3.214350 | 3.002924 | 0.934224 | 3.389639 | 3.095963 | 0.913361 |
| 16 / Q2 / cold-normalizer | 16.032729 | 15.731891 | 0.981236 | 16.532928 | 17.083653 | 1.033311 |
| 16 / Q2 / warm-normalizer | 3.291945 | 3.051894 | 0.927079 | 3.412937 | 3.635360 | 1.065171 |
| 128 / Q1 / cold-normalizer | 61.969841 | 60.043892 | 0.968921 | 63.316867 | 62.183790 | 0.982105 |
| 128 / Q1 / warm-normalizer | 29.068706 | 26.925199 | 0.926261 | 30.627612 | 27.300584 | 0.891372 |
| 128 / Q2 / cold-normalizer | 60.923187 | 58.830639 | 0.965653 | 61.661207 | 59.599449 | 0.966563 |
| 128 / Q2 / warm-normalizer | 30.106636 | 28.124267 | 0.934155 | 33.379404 | 28.595079 | 0.856668 |
| 512 / Q1 / cold-normalizer | 102.405145 | 93.260064 | 0.910697 | 111.647830 | 96.623756 | 0.865433 |
| 512 / Q1 / warm-normalizer | 63.952527 | 55.561582 | 0.868794 | 64.511918 | 58.608856 | 0.908497 |
| 512 / Q2 / cold-normalizer | 95.462408 | 87.008759 | 0.911445 | 99.598522 | 90.131528 | 0.904948 |
| 512 / Q2 / warm-normalizer | 63.845618 | 56.039541 | 0.877735 | 67.496907 | 57.458112 | 0.851270 |

**Each arm has 18 samples in each group. Nearest-rank p95 is therefore the maximum observed value.** It is not a high-precision estimate of a production tail distribution.

## All six paired round ratios

Each entry is median(shared three repetitions) / median(frozen three repetitions) within that round. R1–R6 correspond to stored round IDs 0–5. The first arm alternates between frozen and shared; every round retains all three repetition pairs.

| Group | R1 | R2 | R3 | R4 | R5 | R6 | Min–max | Slower rounds |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| 16 / Q1 / cold-normalizer | 1.011003 | 0.986446 | 0.982633 | 0.950517 | 0.989308 | 1.006557 | 0.950517–1.011003 | 2 |
| 16 / Q1 / warm-normalizer | 0.910442 | 0.931504 | 0.946605 | 0.934463 | 0.939956 | 0.923310 | 0.910442–0.946605 | 0 |
| 16 / Q2 / cold-normalizer | 0.992625 | 0.951320 | 0.967859 | 0.981925 | 0.990207 | 0.980275 | 0.951320–0.992625 | 0 |
| 16 / Q2 / warm-normalizer | 0.923023 | 0.943863 | 0.934055 | 0.941453 | 0.921536 | 0.917339 | 0.917339–0.943863 | 0 |
| 128 / Q1 / cold-normalizer | 0.976502 | 0.967702 | 0.971258 | 0.961199 | 0.977313 | 0.972245 | 0.961199–0.977313 | 0 |
| 128 / Q1 / warm-normalizer | 0.926479 | 0.920307 | 0.924718 | 0.934056 | 0.923191 | 0.930382 | 0.920307–0.934056 | 0 |
| 128 / Q2 / cold-normalizer | 0.959440 | 0.969032 | 0.969788 | 0.959886 | 0.953800 | 0.974643 | 0.953800–0.974643 | 0 |
| 128 / Q2 / warm-normalizer | 0.930553 | 0.931732 | 0.941872 | 0.930777 | 0.935289 | 0.934406 | 0.930553–0.941872 | 0 |
| 512 / Q1 / cold-normalizer | 0.911745 | 0.888659 | 0.909357 | 0.908699 | 0.914695 | 0.913659 | 0.888659–0.914695 | 0 |
| 512 / Q1 / warm-normalizer | 0.864062 | 0.866983 | 0.862244 | 0.868607 | 0.875892 | 0.870067 | 0.862244–0.875892 | 0 |
| 512 / Q2 / cold-normalizer | 0.910633 | 0.895953 | 0.900115 | 0.915538 | 0.916699 | 0.912595 | 0.895953–0.916699 | 0 |
| 512 / Q2 / warm-normalizer | 0.873908 | 0.877819 | 0.876483 | 0.875637 | 0.879242 | 0.880834 | 0.873908–0.880834 | 0 |

## Every arm's minimum and maximum

| Group | Frozen min–max ms | Shared min–max ms |
|---|---:|---:|
| 16 / Q1 / cold-normalizer | 14.265435–16.508592 | 14.478358–61.189525 |
| 16 / Q1 / warm-normalizer | 3.180000–3.389639 | 2.975815–3.095963 |
| 16 / Q2 / cold-normalizer | 15.758829–16.532928 | 15.476638–17.083653 |
| 16 / Q2 / warm-normalizer | 3.249624–3.412937 | 3.000749–3.635360 |
| 128 / Q1 / cold-normalizer | 61.114877–63.316867 | 59.220048–62.183790 |
| 128 / Q1 / warm-normalizer | 28.782994–30.627612 | 26.746384–27.300584 |
| 128 / Q2 / cold-normalizer | 60.112544–61.661207 | 58.163555–59.599449 |
| 128 / Q2 / warm-normalizer | 29.926178–33.379404 | 27.899625–28.595079 |
| 512 / Q1 / cold-normalizer | 101.547908–111.647830 | 92.516625–96.623756 |
| 512 / Q1 / warm-normalizer | 63.446833–64.511918 | 55.289421–58.608856 |
| 512 / Q2 / cold-normalizer | 94.378934–99.598522 | 86.111334–90.131528 |
| 512 / Q2 / warm-normalizer | 63.506158–67.496907 | 55.775178–57.458112 |

## Slow groups and limits

The worst p95 ratio is **16 / Q1 / cold-normalizer**, at **3.706526×**: frozen 16.508592 ms, shared 61.189525 ms. Its largest shared call is stored round 5, repetition 0. The measurement does not diagnose the cause; the observation is retained without removal.

All p95 regressions: 16 / Q1 / cold-normalizer; 16 / Q2 / cold-normalizer; 16 / Q2 / warm-normalizer.

The descriptive, equally weighted geometric mean of the twelve p50 ratios is 0.932106907. It does not represent a traffic-weighted system or end-to-end acceleration.

The timed boundary begins with a prepared source index and ends after both allocations and the complete occurrence guard. Cold means the Porter normalization dictionary was cleared; it does not mean cold SQLite, disk, operating-system or model caches. Warm restores the same saved dictionary before both arms. No result cache is used.

Source ingestion, routing, persisted-source reads, official CLI execution, LLM inference and end-to-end task time are outside these timings. This is one hosted machine with three authored sources and two queries, not a production workload, new quality score or accepted leaderboard place.

## Exact-output evidence and recovery

The frozen runner checks complete span/guard equality after every timed call and only then writes a complete result. The timing artifact records group receipt digests and durations, not a separate full span body for every call. This audit independently checks record integrity and recomputes all timing statistics; it does not claim to have independently regenerated the spans. The complete 776-question source replay is a separate artifact and audit.

The failed local attempt remains preserved with exit 120 and empty timing outputs. It supplies no performance sample. Its 833.869-second process duration is not a comparison baseline for this hosted recovery; no best-of selection or parameter change was made.

## Environment and initialization

- CPU: INTEL(R) XEON(R) PLATINUM 8573C; 4 logical CPUs.
- Python: 3.12.16 (main, Oct 26 2026, 02:48:44) [GCC 15.2.0].
- SQLite: 3.46.1; tiktoken: 0.12.0.
- MemoryBook: 0.13.0; identified backend: native.
- Native binary SHA256: 2fbe66be10589783a46b982223ac6bbd4a7661cb610d9ddc071a192d4ba2ada1.
- Tokenizer initialization: 121.040885 ms.
- Complete hosted synthetic process including identity checks: 21.884847 seconds.

| Source sections | Characters | Tokens | Index blocks | Index construction ms |
|---:|---:|---:|---:|---:|
| 16 | 6798 | 1258 | 16 | 5.115951 |
| 128 | 54354 | 10022 | 126 | 26.355479 |
| 512 | 217990 | 40070 | 501 | 101.439849 |

Index construction was measured once for each source and reused across its query/cache groups. Those costs are not multiplied by the number of table rows.

## Reproduce this read-only analysis

From this directory run:

```bash
python analyze_timings.py --evidence ../evidence --output .
```

Only Python's standard library is needed. The script does not import or run the retriever, and it refuses to write inside the evidence directory. Existing identical reports may be rechecked; differing reports are not overwritten.

[Original raw results](../evidence/synthetic-attempt2/results.json) · [Hosted receipt](../evidence/synthetic-receipt.json) · [Complete derived metrics](metrics-analysis.json) · [Read-only analyzer](analyze_timings.py).

Source commit: 0291ddbd022fb0b4819f845d4f27449b11a1db28.  
GitHub Actions run: 49200232525, attempt 1.  
Original results SHA256: cf1c4c7174d821056a403bef50241d617b8084c1b08a4f64758e0db4b531a6b4.
