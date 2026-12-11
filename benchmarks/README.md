# Retrieval experiments

## Latest public retrieval submissions — 11 December 2026

The [current campaign report](reports/round4-20261211/README.md) records
three complete frozen LoCoMo hybrid trials, three unchanged ConvoMem transfer
trials, the improved official LegalBench-RAG sections-v2 replay, rejected
alternatives, source audits and original per-question artifacts. See the
[submission overview](../docs/memory-leaderboards.md#latest-audited-retrieval-results--11-december-2026)
for measured scores, limitations and the external review links. An open
submission is not an accepted leaderboard rank. Historical release results
below retain their original scope.

## Development: long-running engineering memory

The [engineering protocol](../docs/engineering-memory-evaluation.md) makes
time to a correct, tested code change the eventual application-level goal.
The current [development results](../docs/engineering-memory-results.md)
separately report chronological authored tasks, a fixed policy consumer,
targeted same-session revisions, and an actual pinned external search component.
These are synthetic development diagnostics, not a heldout real-user study or
an LLM code-generation success rate. Raw responses, adverse results, source
hashes and intermediate candidates are retained. Historical release results
below keep their original versions and claims.

## Current: v0.3.4 startup accepted and fresh comparison complete

Selected A source is [`df35007`](https://github.com/Afloat16/AI-Memory-Book/commit/df35007c29e4af61dd96146232fe4651cfc74391),
runtime SHA256 `f361d2bf64a4e1088cbd5cff6ffdaf19aa15e7f1b7ea1de4577d7a488d2ac242`.
The baseline is published v0.3.3 at
[`796cedf`](https://github.com/Afloat16/AI-Memory-Book/commit/796cedfd1f5368144037a1fb72292b8d13884b8c),
runtime SHA256 `55529a217e6dcf6af0c81639cfc0e88b3ea94c39e6911f659fcfb7543e853d45`.
The rejected B runtime is excluded; publication must retain this exact A runtime.

The sole [startup confirmation](https://github.com/Afloat16/AI-Memory-Book/actions/runs/43598913606)
completed all **480 original samples / 960 events** in four balanced
AB/BA/BA/AB rounds. Forty fresh samples per source and boundary run on Ubuntu
24.04 / Python 3.12, with fixed MCP 1.30.0 and Pydantic 2.14.3. All three
primary startup targets and six secondary guards pass; no samples were removed
or measurements repeated.

| Boundary | Median v0.3.3 → A, ms | p95 v0.3.3 → A, ms | Median / p95 change |
|---|---:|---:|---:|
| New empty-archive constructor | 24.518 → 4.164 | 27.374 → 6.358 | -83.02% / -76.77% |
| Actual CLI `--help` process | 102.903 → 48.750 | 104.104 → 49.547 | -52.63% / -52.41% |
| Actual CLI `--version` process | 101.346 → 47.479 | 103.116 → 48.259 | -53.15% / -53.20% |
| Full API import, including `MemoryBook` | 33.506 → 33.920 | 33.822 → 34.433 | +1.24% / +1.81% |
| Existing empty-archive constructor | 0.640 → 0.632 | 0.668 → 0.666 | -1.23% / -0.30% |
| Official SDK transport/server initialization | 627.601 → 620.104 | 632.233 → 624.837 | -1.19% / -1.17% |

Negative changes mean less elapsed time. Constructor timing excludes Python
launch, API import and evidence validation; actual CLI timing includes the
whole process, and MCP timing ends at successful initialization. New-archive
median saves **20.354 ms**, and CLI help/version save **54.153 / 53.867 ms**.
These are the confirmed primary gains. Full API import becomes slower by
**0.414 ms median / 0.611 ms p95**.

The original automatic verdict remains **`numeric_gate_passed:true`,
`accepted:false`**, with workflow **`failure`**. One resource increase required
independent review: existing-archive whole-helper system CPU rises
**18.646175 → 21.120575 ms**, or **+2.474400 ms / +13.270282%**, in every round.
Saved user+system CPU rises **1.228375 ms**, and whole-helper wall mean rises
**1.233748 ms / 0.889110%**; constructor median/p95 slightly improve. The exact
phase cause remains unresolved, and the increase is not dismissed as noise or
attributed to new-schema DDL. Two separate reviews support the bounded
tradeoff. The [explicit startup decision](experiments/round6-startup-decision.json)
records **`startup_accepted:true`, `publication_approved:false`** separately.

All **30 resource comparisons**, **9 pooled / 27 round resource increases**
and **6 pooled / 26 round timing increases** remain visible. Whole-child
`wait4` high-water and sampled post-initialization MCP RSS do not establish
isolated product-memory savings. Natural OS cache evolution and descriptive
gates do not imply cold-OS behavior or statistical significance.

| Evidence | Scope and current result |
|---|---|
| [Prospective startup plan](experiments/round6-startup-plan.json) and [source/evaluator binding](experiments/round6-startup-binding.json) | Exact A/v0.3.3 source identities, six boundaries, four balanced rounds, fixed numerical gates and five evaluator inputs. |
| [Complete startup report](reports/round6-startup-43598913606-1/report.json.gz), [ledger](reports/round6-startup-43598913606-1/attempts.jsonl.gz) and [completion](reports/round6-startup-43598913606-1/completion.json) | All 480 samples and 960 events at result commit `ffcc0a6f01b3b4acdf755ecd4c01b1e564d279b6`; original automatic false and workflow failure retained. |
| [Hosted saved-ledger audit](reports/round6-startup-43598913606-1/independent-audit.json), [local audit](reports/round6-startup-43598913606-1-local-audit/independent-audit.json) and [Git/blob verification](reports/round6-startup-43598913606-1-local-audit/verification.json) | Verify unchanged original records and recompute saved evidence without new timing. |
| [Full saved-result review](reports/round6-startup-43598913606-1-local-audit/review.md), [independent resource review](../docs/round6-startup-resource-review.md) and [separate acceptance](experiments/round6-startup-decision.json) | Accept the disclosed whole-helper CPU tradeoff for startup scope; all adverse observations and attribution limits remain. Publication is not approved by this decision. |
| [A development](reports/round6-development-43592983218-review.json) and [rejected B development](reports/round6-development-43595785770-review.json) | A's roughly 1% recall gains do not meet the original 10% / 15% / 10% goal; B's public native p95 rises around 19–29% and actual MCP p95 rises 23.9246%. Neither ran or passed the original formal recall matrix. |
| [Fresh comparison plan](experiments/round6-comparison-plan.json), [original binding](experiments/round6-comparison-binding.json), [original manifest](experiments/round6-hotpot256-manifest.json) and [freeze audit](reports/round6-comparison-freeze-43597613304-local-audit.json) | 256 IDs and content fingerprints retained, excluding all 896 historical IDs with zero overlap. No scoring or human question/answer inspection in preparation. |
| [First CI failure receipt](reports/round6-comparison-fixture-failure-43598914326/receipt.json) and [registered fixture-only recovery](experiments/round6-comparison-fixture-recovery-addendum.json) | Correct the isolated fixture's real-path dependency before first scoring. Preserve original files, failure logs, all IDs/statistics/freeze time and unchanged measurement logic; use separate new binding/manifest paths. |

### Complete fresh comparison and interpretation

The [single fresh run 43601518020](https://github.com/Afloat16/AI-Memory-Book/actions/runs/43601518020)
completed all **eight stages, 6,912 retrieval/search calls and 42 quality cells**
at original result commit `3e6e492422705feda61b9c967d0a07dd7766dd72`.
These comprise 3,072 native calls and 3,840 component searches; **1,280 ai-memory
page reads** are counted separately. All **1,536 native and 768 component
complete-output pairs** match between v0.3.3 and A, excluding only
`latency_ms`. The original [assessment](results/round6-comparison-43601518020-1/assessment.json)
records `complete-verified`, zero validation failures and
`performance_gate_evaluated:false`. The [frozen saved-result audit](reports/round6-comparison-43601518020-1-local-audit.json)
verifies all **28 original files and 13,824 ledger events** against the exact
result commit without dataset reads or new measurement. Retrieval quality is
retained, not newly improved relative to v0.3.3.

The [complete original report](results/round6-comparison-43601518020-1/report.md)
and [independent complete technical review](reports/round6-comparison-43601518020-1-independent-review.json)
retain every budget/tokenizer cell, paired evidence/query gain and loss,
latency distribution, resource observation and native payload/read cost.
**Two historical template statements in the immutable report need this scope
clarification:** the original v1 evaluator/assets were committed before the
original ID selection; the v2 fixture-only correction was committed **after
those same 256 IDs were fixed and before first scoring**. The new binding and
copied manifest retain all original IDs, content statistics and freeze time;
the [recovery freeze audit](reports/round6-comparison-recovery-freeze-audit.json)
verifies the separate commits and 75-file closure. Also, the report's inherited
statement that an old-data ABBA recall experiment supplies the release gate
does not apply to this startup-scoped version. The original recall
**10% / 15% / 10%** gates remain unchanged and unpassed, and that formal matrix
was not run. The prospective startup study above supplies this version's
measured improvement. Neither template statement changes the stored results.

At **1,024 cl100k tokens**, the common whole-block projection gives all five
components the same supplied-page evidence representation and budget:

| Component | Evidence recall | Complete evidence | Packed-context MRR | Mean packed tokens | First search + all reads p95, ms |
|---|---:|---:|---:|---:|---:|
| Book v0.3.3 default | 75.93% | 53.12% | 0.8556 | 715.5 | 3.535 |
| Book v0.3.4 default | 75.93% | 53.12% | 0.8556 | 715.5 | 3.573 |
| claude-mem 15.18.1 supplied-source FTS | 70.60% | 48.05% | 0.8060 | 710.6 | 43.137 |
| ai-memory v3.4.5 local hybrid | 77.87% | 57.42% | 0.8279 | 715.3 | 46.338 |
| billion-context locked search kernel | 80.94% | 60.55% | 0.8481 | 760.4 | 2.279 |

Book's complete-evidence lead over claude-mem FTS is **5.0781 percentage
points** (24 query gains / 11 losses). Book trails ai-memory by **4.2969 points**
(16 gains / 27 losses) and billion-context by **7.4219 points** (28 gains /
47 losses). Book's packed-context MRR is higher in this cell, but that does not
remove the complete-evidence deficits. The same Book quality values appear
for v0.3.3 and v0.3.4. Across both tokenizers and all three caps, Book leads
claude-mem in complete evidence, trails ai-memory, and leads billion-context
only narrowly at the 512-token caps; billion-context has higher evidence recall
in all six component cells. The full 42-cell record remains available rather
than treating this one table as the entire experiment.

Latency columns describe distinct component boundaries: Book runs in-process
Python with context assembly, claude-mem uses native SQLite/Bun, ai-memory uses
local hybrid HTTP/MCP and its locked embedding model, and billion-context uses
its Node search kernel. First-search-plus-reads percentiles sum each query's
roundtrips before aggregation; offline token counting and common packing are
excluded. The billion kernel is faster than Book at this boundary. These
measurements do not establish a whole-product speed ratio. The six quality
projections reuse each first response; three search repetitions remain in the
raw records without replacement queries. Native payload, native content and
packed evidence are separate token surfaces.

### Retained fresh timing and resource costs

All six native p50/p95 comparisons are retained here. Positive changes mean
slower. Each cell has 256 calls per source, with an 8,000-character cap,
registered token cap, top five and disabled result cache; the stages are
sequential descriptive measurements, not the unrun balanced recall gate.

| Tokenizer / cap | p50 baseline → A, ms | p50 change | p95 baseline → A, ms | p95 change |
|---|---:|---:|---:|---:|
| cl100k_base / 512 | 2.994 → 3.091 | +3.23% | 4.289 → 4.415 | +2.92% |
| cl100k_base / 1024 | 2.865 → 2.885 | +0.70% | 3.987 → 4.087 | +2.49% |
| cl100k_base / 2048 | 2.694 → 2.702 | +0.31% | 3.899 → 3.923 | +0.60% |
| o200k_base / 512 | 3.374 → 3.345 | -0.84% | 4.988 → 4.819 | -3.39% |
| o200k_base / 1024 | 2.977 → 3.010 | +1.11% | 4.245 → 4.334 | +2.11% |
| o200k_base / 2048 | 2.729 → 2.782 | +1.92% | 3.990 → 4.000 | +0.23% |

Five of six native p50 and p95 cells increase, and all six native means
increase (**+0.1360% to +3.4936%**). Component search p95 rises
**3.517899 → 3.582246 ms**; first-search-plus-reads p95 rises
**3.535148 → 3.572512 ms**. Book component setup rises
**840.939681 → 843.362073 ms**, and its recorded open step rises
**0.894878 → 0.906219 ms**. These costs are retained; no fresh recall-speed
improvement is claimed.

Native query sampled RSS rises **533.12 → 537.18 MiB**
(**+4,255,744 bytes**); component query sampled RSS falls
**511.84 → 504.87 MiB**. The complete stage records retain setup, finalization,
worker peaks and every other resource field. Sampling covers the evaluator
worker and live descendants every 20 ms, includes loaded-corpus/evaluator
memory, can count shared mappings more than once and records observed lower
bounds. It does not isolate product memory or prove general memory savings.

Book's raw search payload averages **3,992.9 cl100k tokens**, above claude-mem's
**1,634.7**, ai-memory's **1,019.3 search + 1,836.3 read** payload tokens and the
billion kernel's **585.0**. Book needs no separate page reads at this boundary,
while ai-memory records five per question; this does not imply the smallest
total payload. Book component state is **34,340,864 bytes**, compared with
claude-mem's **20,659,514** and ai-memory's **74,208,780**; billion-context's
in-memory kernel records no persisted native state, so that zero is not a
like-for-like persistence advantage. Symlinked model caches are excluded.

The small low-lexical-overlap group remains adverse: at 512 cl100k tokens,
both Book modes return complete evidence for **0/7** questions, versus
claude-mem **1/7**, ai-memory **2/7** and billion-context **2/7**. These seven
examples limit any generalization. All 256 selected questions are answerable;
this evaluates evidence retrieval from another selection of the same HotpotQA
source, not new-domain transfer, abstention, hallucination or generated-answer
accuracy. Cross-session/chapter groups reflect the supplied-paragraph mapping.
Q2 is excluded; its older results retain their historical versions and scope.

### Final publication requirements

The completed fresh comparison establishes output retention and scoped
component comparisons. It does not change the startup resource decision or
approve publication by itself. Publication requires a separate final release
decision bound to the exact A runtime, nine successful CI jobs for the exact
publication commit, and matching `main` and release refs. An earlier source CI
is not a substitute for that final-commit gate.

The release workflow builds wheel/sdist archives, verifies every runtime and
reader file against committed source, installs the two packages in separate
clean environments, and verifies all seven remote asset hashes. Normal
publication uses `prerelease:false` and verifies Latest. Its subsequent
public-install job exercises the real public installer URL and default release
wheel, including the expected version and MCP/client extras. Publication
receipts must identify those exact commits, workflow runs and asset hashes;
these requirements do not rewrite any original experiment verdict.

See [release validation](../docs/validation.md) for the startup study and retained recall history.
Historical third-party/Q2 results below retain their original versions and corpus boundaries.

## Historical: v0.3.3 completed fifth-round validation

Final C7 source is [`d0c84cb`](https://github.com/Afloat16/AI-Memory-Book/commit/d0c84cbfc9bad440ad447d41e211d070ef5b2cae),
runtime SHA256 `55529a217e6dcf6af0c81639cfc0e88b3ea94c39e6911f659fcfb7543e853d45`. Its sole
[formal run](https://github.com/Afloat16/AI-Memory-Book/actions/runs/43563390252)
passes all fixed numerical gates. Three startup costs were accepted in the
separate resource review required by the original plan.

Pooled p95 geometric mean improves **14.7976%** against published v0.3.2. Public native token512/token1024/token2048 p95 changes **-15.1867% / -14.2362% / -15.7406%**. Actual public SDK MCP token1024 p95 is **6.711 → 5.894 ms**, an improvement of **12.1734%**.

C7 combines the official MCP SDK's native stdout write and immediate flush in one worker dispatch, reducing dispatch overhead while preserving complete messages, serialization and lifecycle.

All **56,784 calls**, **28,392 complete payload pairs**, twelve pooled cells and
four balanced rounds are retained. All twelve pooled p50 and p95 values improve. The largest registered
resource mean increase is **21.4109%**. Full per-round adverse observations,
all resource samples and derived count-memo diagnostics remain in the review.

All fixed numerical gates pass. The original automated verdict remains `accepted:false` because three startup resource increases required review: import means rise 3.197 / 2.990 ms, and public-labeled fresh-empty-database opening rises 5.100 ms (21.4109%). A [separate resource review](../docs/round5-c7-resource-review.md) accepts these startup costs with all samples and attribution limits retained. No timing was repeated, threshold lowered or original automatic verdict rewritten.

| Evidence | Scope and decision |
|---|---|
| [Original plan](experiments/round5-plan.json), [C7 addendum](experiments/round5-c7-addendum.json) and [frozen binding](experiments/round5-c7-performance-binding.json) | Exact versions, 60 evaluator files, old inputs, ABBA order, cache policy and unchanged acceptance gates. |
| [C7 correctness checks](reports/round5-c7-correctness.json) and [independent source review](reports/round5-c7-source-review.json) | C7-specific correctness and fallback evidence. Publication separately checks its exact final commit and the required nine CI jobs. |
| [Retained C5 native development](reports/round5-development/candidate-c5-full/README.md) | C5's 18,928 calls / 9,464 pairs remain retained. Its best public native p95 was below 15%; this historical diagnostic does not substitute for C7 formal acceptance. |
| [Formal review](../docs/round5-c7-performance-review.md), [summary](reports/round5-c7-performance-43563390252-1/report.summary.json) and [original report](reports/round5-c7-performance-43563390252-1/report.json.gz) | All formal calls, configurations, source/invariant checks and resource observations. |
| [Independent arithmetic audit](reports/round5-c7-performance-independent-audit.json) and [frozen saved-ledger audit](reports/round5-c7-performance-local-audit.json) | Recompute saved evidence without further retrieval or timing. |
| [Explicit resource decision](experiments/round5-c7-resource-decision.json) and [independent resource review](../docs/round5-c7-resource-review.md) | Accept the three disclosed startup costs under the original review policy. Original automatic `accepted:false` and all samples remain unchanged. |
| [Final-source Hotpot compatibility](reports/round5-c7-hotpot-regression.summary.json) | All 2,304 historical default output hashes and 4,608 attempt events match. No new quality, competitor timing or Q2 evaluation. |
| [Retained C3 rejection](../docs/round5-performance-review.md), [retained C5 rejection](../docs/round5-c5-performance-review.md), [retained C6 rejection](../docs/round5-c6-performance-review.md) and [all development decisions](../docs/optimization-round5.md) | All three complete formal rejections remain intact; C5/C6 actual-MCP p95 gains were 6.673181% / 5.798911%, below 10%. C4 has development evidence, not a formal acceptance. |

Query-result caches are disabled or cleared before timers. C7's bounded exact
count memo is enabled: native token512 starts empty, later native token settings
reuse counts naturally, and each actual SDK MCP configuration has a fresh
server process. The 2 MiB text-object cap excludes container/key/value overhead;
actual RSS is measured separately. These are old-query measurements on one
host, not a significance or universal-speedup claim.

Historical competitor measurements below retain their original v0.3.2 version,
corpus and component boundaries. Competitors were not remeasured in this round.

## Historical: v0.3.2 completed fourth-round validation

The final development candidate is frozen at
[`2d7b5e3`](https://github.com/Afloat16/AI-Memory-Book/commit/2d7b5e38839fb21724ad3beec6b6ebabbda45636),
runtime SHA256
`179ab871f4f6ca197efc83b13618cccad4688fd53d4a4af93305b02e78215e93`.
It reduces repeated source-unit parsing and exact token-counting work while
preserving lexical ranking, source snapshots, budgets and the optional Q2 model.
The [formal run](https://github.com/Afloat16/AI-Memory-Book/actions/runs/43361086255)
launched from `f8f1653c0653654ed574569fff1aaf4dbaeef6d1` has **passed all
registered performance and resource gates**. The fresh 256-question comparison
also completed all ten stages with a verified assessment and saved-result audit.

[v0.3.2 is published](https://github.com/Afloat16/AI-Memory-Book/releases/tag/v0.3.2)
at source `692fb959ddf8934c5f516ba3d74ceb4385a2fa82`. Its nine exact-source CI
jobs, package checks and real public installer job all passed. The
[final release receipt](reports/round4-release-verification.json) records all
seven asset hashes, package/source equality and the unchanged frozen evidence.

| Evidence | Scope and current result |
|---|---|
| [Registered plan](experiments/round4-plan.json), [development addendum](experiments/round4-development-addendum.json), [counting addendum](experiments/round4-counting-addendum.json) | Source/output invariants, allowed changes and numerical gates fixed before the corresponding measurements. |
| [Final C2 full-cohort profile](reports/round4-development/candidate-c2-manifest.json) | All 4,732 complete non-timing payloads match the saved v0.3.1 baseline. Profiling includes cProfile overhead and has no independent start/finish ledger. |
| [Historical first-use recovery](reports/round4-development/final-hotpot-first-use-recovery-manifest.json) | 2,048 calls, 1,024 matching payload pairs and all four workers/ledgers retained. Fresh worker connections; four configurations share each connection. No OS-cold claim. |
| [Q2 paired audit](reports/round4-compatibility-final/paired-audit.json) | 1,968 calls and 984 exact payload pairs across two historical cohorts, both tokenizers and three budgets; source/vector/model/ledger checks pass. |
| [Recovery registration](experiments/round4-prelaunch-recovery.json) and [final prelaunch audit](reports/round4-development/final-prelaunch-audit.json) | Original 512-call interrupted first-use attempt, zero-recall local MCP failure, earlier candidates and adverse cells remain separate. Recovery results do not replace them. |
| [Formal source/evaluator binding](experiments/round4-performance-binding.json) | Exact candidate, baseline, evaluators, fixtures and dependencies committed before the sole formal run. |
| [Formal performance review](../docs/round4-performance-review.md), [summary](reports/round4-performance-43361086255-1/report.summary.json), [full report](reports/round4-performance-43361086255-1/report.json.gz) and [independent audit](reports/round4-performance-independent-audit.json) | 56,784 calls, twelve pooled cells; all complete-output/invariant checks pass. Pooled p95 geometric mean improves 10.1294%; no resource exception. |
| [Independent freeze audit](reports/round4-freeze-independent-audit.json) and [existing selection verifier](reports/round4-selection-local-audit.json) | Exact 256-ID order verified; excludes all 640 historical IDs with zero overlap. Frozen manifest records 635 required annotations and 2,548 supplied paragraphs. |
| [Fresh full comparison](results/round4-comparison-43363060062-1/report.md), [assessment](results/round4-comparison-43363060062-1/assessment.json) and [independent audit](reports/round4-comparison-independent-audit.json) | All 9,216 calls, 18,432 attempt events and 54 quality cells verified. Complete default payloads match in 1,536 native and 768 component pairs; all Q2 gains/losses and costs retained. |
| [Reproducible figure](../docs/assets/v0.3.2-comparison.svg) and [generator](../scripts/plot_round4_overview.py) | Uses only the hashed completed reports; includes the formal MCP character regression and fresh component latency/RSS regressions. No additional retrieval. |

The completed formal matrix contains **56,784 calls**, 16 sequential workers,
four balanced rounds and twelve pooled cohort/configuration cells. Public
native token512/1024/2048 p95 improves **19.0736% / 18.4102% / 18.2009%**;
actual SDK MCP token1024 improves **10.8021%**. Public MCP character-budget p95
increases **1.4445%**, below the fixed 5% pooled regression ceiling. The largest
registered resource mean increase is **6.0231%**, below the 10% review trigger;
no exception or waiver was needed. Complete payloads, MCP envelopes and
source/scope/cache/budget invariants pass. The aggregate p95 gain of **10.1294%**
clears its 10% gate by only 0.1294 percentage points; all rounds, adverse cells
and resource samples remain visible, without a statistical-significance or
universal-speedup claim.

The [fresh comparison](https://github.com/Afloat16/AI-Memory-Book/actions/runs/43363060062)
completed the registered **9,216 searches**: 4,608 native calls and 4,608
component searches across ten stages. Assets, evaluators and the binding were
committed before the independently verified ID-only selection. Six component
budget/tokenizer projections reuse each first response;
they are not additional searches. This remains evidence retrieval on another
selection from the same HotpotQA source, with all Q2 gains/losses, component
transport/read costs and resource measurements retained. It does not measure
generated-answer accuracy or establish a whole-product speed ratio.

At 1,024 cl100k tokens, common-page complete evidence is **53.91%** for default
Book, **55.08%** for Q2, **44.53%** for claude-mem FTS, **55.86%** for ai-memory
and **60.55%** for billion-context. Default Book exceeds claude-mem by **9.375
percentage points**, with measured adapter p95 **3.488 versus 34.655 ms**.
ai-memory and billion-context retain higher recall/completeness, while Q2 has
the highest packed MRR, 0.8663, in this slice. Q2's native 512-token complete
evidence falls 39.45% to 36.33% / 36.72% under the two encoders.

The fresh unbalanced 100,000-character component path retains **+5.56% p95**
and **+5.12% p50** against v0.3.1. Its sampled setup tree RSS is
**548.65 → 943.53 MiB**, and native lexical finalization tree RSS rises
**655.16 → 1,107.09 MiB**. These include evaluator/data memory, have unresolved
causes and are separate from the formal balanced gate. Full setup, query,
finalization, search/read and payload boundaries are in the [comparison guide](../docs/comparison.md).
The immutable result is [`eff3941`](https://github.com/Afloat16/AI-Memory-Book/commit/eff394119105d59186c730e2480d86d1436401a6).

## Historical: v0.3.1 and the completed third round

The shipped candidate is frozen at
[`2d199b9`](https://github.com/Afloat16/AI-Memory-Book/commit/2d199b93f650eccd3dd239178822b31001b880e3),
with runtime SHA256
`9c8118d26ae1a0eae4f31d9d4f44b2afa0ee5c54314bde5187deb27c473dee46`.
It preserves default lexical results and global ranking statistics while
reducing FTS work for eligible project envelopes. Q2 and indexed MCP references
remain separate explicit options.

| Completed experiment | Evidence | Decision and full records |
|---|---|---|
| Same-output retrieval performance | 47,320 calls, 16 workers, four balanced rounds, ten pooled cells | p95 geometric mean −11.3587%; public native −26.0501%, actual MCP −19.8677%. [All results and startup review](../docs/round3-performance-review.md) |
| Startup resource review | Original empty-database mean +4.8384 ms / +14.0423%; separate 80-sample diagnostic | Explicitly accept disclosed cost; original automatic `accepted: false` stays intact. [Decision](experiments/round3-startup-resource-decision.json) |
| Project-local statistics screen | All eight workers and 8,082 original calls recovered without retrieval replay | Reject after 14 loss checks; not shipped. [Recovery and quality review](../docs/round3-quality-review.md) |
| Native APIs and current supplied-page components | Ten stages, 256 questions, 607 required annotations, 9,216 searches | `complete-verified`; full default payload equality for 1,536 native and 768 component pairs. [Complete matrix](results/round3-comparison-43267797247-1/report.md), [assessment](results/round3-comparison-43267797247-1/assessment.json) |
| Independent final evidence audit | Actual summary hashes, stage/call inventory, identity and Git ancestry checks; no extra scoring | [Audit and scope limits](reports/round3-final-evidence-audit.json) |
| Local replay of the frozen verifier | Recompute the saved assessment and Markdown from all raw results; verify 71 evaluator files and 34 artifacts; zero new scoring calls | [Read-only comparison audit](reports/round3-comparison-independent-audit.json) |
| Public release assets | Download all seven assets; verify digests, checksums and the measured runtime in both packages; 30 checks pass | [Independent asset verification](reports/round3-published-assets-independent-audit.json) |
| Supplemental offline recomputation and figure | All 32 result blobs and 71 original bound evaluator files; unchanged original assessor reproduces assessment and Markdown exactly | [Independent verification](reports/round3-recovery/comparison-cross-verification.json), [reproducible figure script](../scripts/plot_round3_overview.py), [published release and audit provenance](../docs/round3-continuation.md#published-release-and-supplemental-audit) |

At 1,024 cl100k tokens in the common whole-page view, default Book complete
evidence is **52.34%**, Q2 **54.69%**, claude-mem **45.31%**, ai-memory **55.86%**
and billion-context **58.20%**. Book has a clear advantage over claude-mem in this
view; ai-memory and billion-context retain higher quality, and billion's kernel
is faster. Component transport boundaries differ, so timings are not a
whole-product speed ratio. Q2 loses native 512-token completeness under both
tokenizers and remains optional.

The single executed run is
[43267797247](https://github.com/Afloat16/AI-Memory-Book/actions/runs/43267797247),
with immutable final result
[`c99f205`](https://github.com/Afloat16/AI-Memory-Book/commit/c99f20531053b1c164fc5a5d3fa8e0c831eeb4de).
[Reconciliation](../docs/round3-reconciliation.md) retains two unused
preparations separately. Candidate, evaluator, dependency, model and upstream
identities precede selection; these 256 IDs exclude all 384 historical IDs.
This is the same public HotpotQA domain, and the first score makes these IDs
regression data. All questions are answerable; this experiment does not measure
answer generation or abstention.

[Completed optimization record](../docs/optimization-round3.md) ·
[Current comparison and project landscape](../docs/comparison.md) ·
[Release notes](../docs/releases/v0.3.1.md) ·
[Original plan](experiments/round3-plan.json).

## Historical: v0.3.0 round-two implementation and measurements

The selected runtime is
[`cbf6260`](https://github.com/Afloat16/AI-Memory-Book/commit/cbf626037b42f11f8bc5b6d46f56caac771e54ba),
source SHA-256 `d4558f6649762a09e10ad2906c06ab36b21786ef32be131906fc3213cf1a3c57`.
The default remains lexical with object-form MCP references. Q2 semantic
fusion and indexed references are separate, explicit options.

| Current experiment | Verified measurement | Complete evidence and costs |
|---|---|---|
| Default retrieval and ingestion | 56,784 actual calls; four balanced rounds; 12 configurations; complete payloads and source/index content unchanged | [Performance, ingestion, replay, memory and individual-round losses](../docs/default-recall-performance.md) |
| Optional Q2 semantic fusion | 48,492 actual recalls; four old cohorts, three budgets, four paired modes, three repetitions | [Full development matrix](reports/round2-anchor-development.md), [selection and losses](reports/round2-anchor-decision.md), [current semantic setup](../docs/semantic-retrieval.md) |
| Indexed MCP references | 56,784 actual SDK calls; 7,098 distinct complete payload pairs; every one of 6,868 archived reference entries checked | [Both tokenizers, complete metadata costs, all 12 timing configurations and per-question losses](../docs/indexed-references.md) |
| Current native components | 10 completed stages, 32,256 timed calls, 256 questions; current pinned claude-mem FTS, ai-memory local hybrid and billion-context kernel | [Complete matrix](results/round2-43207732852-1/report.md), [assessment](results/round2-43207732852-1/assessment.json), [run 43207732852](https://github.com/Afloat16/AI-Memory-Book/actions/runs/43207732852) |

The initial 256-question run stopped at an evaluator response-field error;
its [failed checkpoint](reports/round2-43201620535-1-checkpoint.json) and all 13
public output files remain preserved. The completed registered recovery keeps
the original candidate, data and settings, runs every stage on one new host,
and does not pool or select timings from different runs. All 23 final files
were [independently verified](reports/round2-recovery-independent-verification.json).
The [numeric cost audit](reports/round2-43207732852-1-component-cost-audit.md)
passes all six components and 1,536 first-pass records. The separate
[cross-run audit](../docs/round2-recovery-audit.md) preserves the difference in
the full original-store snapshot hash while showing identical supplied pages,
9,216 complete query/configuration rows and 19,968 repeated non-timing samples.
That selection is already scored and must not become a tuning set labeled as
unseen validation.

Default lexical quality is unchanged in all 3,072 native baseline/candidate
query/configuration pairs. Current Q2 improves several completeness settings,
with small-budget losses retained. In the 1,024-cl100k component view, Q2
complete evidence is 57.81%, claude-mem FTS 48.83%, ai-memory 53.91%, and
billion-context 61.72%. The current implementation is not the best component
on every metric; the complete comparison retains that result and all costs.

[Preserved v0.3.0 comparison and project landscape](../docs/comparison-v0.3.0.md) ·
[Round-two status and source identities](../docs/optimization-round2.md).

## Historical research: bounded novelty

The [complete old-data probe](../docs/novelty-probe.md) preserves **12,123
calls** across four old cohorts, three budgets and three fixed formulas.
Removing the query-term novelty bonus loses evidence and fails an existing
complementary-facet test. Capping its bonus at 0.25 gains three complete
LoCoMo questions at 512 tokens, with no observed complete-question or
annotation losses in the twelve development settings. Other quality values
are unchanged; some contexts, payload costs and single-pass timings change.
The subsequent [strict regression qualification](../docs/novelty-cap-qualification.md)
completed 4,096 small-budget calls and **rejected the cap**: every one of eight
paired default/Q2 settings loses complete questions. The 1,024/2,048-token
phase was not run under the registered stop rule. Neither experimental formula
is adopted; the current product and README comparison remain unchanged.

The original measurement files and failed final presentation audit remain
unchanged. An [independent supplemental audit](reports/novelty-probe-43214192647-1.supplemental-audit.json)
recomputes the full numerical matrix and proves the Markdown difference is
only the order of two final candidate notes. No retrieval was rerun to repair it.

## Historical: earlier completed memory validation

The earlier 2026-11-12 continuation is **complete for its named source pins**. The
[final strict audit](reports/hosted-final-aggregation.json) verifies 80 fixed
input files and eight derived reports; all four summarizers passed. Completed
source results retain their original hashes and independent Git branches.

| Experiment | Completed measurement | Full report |
|---|---|---|
| Native token budgets | 8 cohorts; 24,228 paired query/configuration cases; 251 complete-case gains and zero losses | [Evidence and cost matrix](RESULTS-native-token-budget.md) |
| Optional local semantics | 4 cohorts; 24,246 actual recalls; all gains and losses retained | [Semantic results](RESULTS-semantic-retrieval.md) |
| Actual generated answers | 768 calls over 128 LoCoMo and 128 HotpotQA questions, each in three modes | [Answer scores, latency and usage](RESULTS-local-answers.md) |
| Book / ai-memory native workflow | 42 captured sessions; 42 native model consolidations; 72 answers; complete with recorded failures | [Full workflow](RESULTS-full-workflow.md) |
| claude-mem native FTS | 1,015 questions × 3 actual native calls; all six context configurations verified | [Component report](results/claude-mem-components-public.md) |
| Earlier exact-output prefix optimization | 2,016 identical payloads; 6,048 calls per source; all 12 timing settings retained | [Performance report](../docs/token-prefix-performance.md) |

The native workflow's 35 failed consolidations are actual native
`truncated-response` errors under the fixed 0.5B model / 1,000-output-token
configuration; all requests, failed usage and later answers remain counted.
A passing integrity audit does not turn these into successful consolidations
or assert a universal quality improvement.

[Completion record and source identities](../docs/continuation-status.md) ·
[Four-component and high-star project comparison](../docs/comparison.md) ·
[Exact aggregate inventory](../docs/final-validation-aggregation.md) ·
[Interruption recovery](../docs/hosted-validation-recovery.md).

The default remains lexical. Semantic results, generated answers and complete
workflow costs have distinct boundaries. Historical records below retain the
findings available at their named source versions.

## Historical: optional coverage and answer readiness

The [coverage report](RESULTS-conjunctive-recall.md) retains the complete frozen
automatic-clause experiment and explains the final opt-in API decision. All
eleven stages completed: four existing synthetic regressions, the new authored
transfer diagnostic, public comparisons, real MCP calls and both pinned native
competitors. Gains and small-budget/latency losses remain visible.

Final `coverage=False` restores the previous score-aware default. The mode
[equivalence record](reports/coverage-mode-equivalence.json) verifies 2,774
complete non-timing payloads for each of default and explicit coverage against
their corresponding frozen runtimes. See the report's reproduction section:
running `conjunctive_manifest.json` against the final default source would test
a different mode from the original automatic-clause experiment. Its original
checkpoint is immutable evidence and cannot be resumed after changing source.

The [real-answer guide](../docs/answer-evaluation.md) documents `prepare` and
`run`, exact/reference token accounting, missing usage, errors and model
identity. At that historical checkpoint, the
[readiness record](reports/answer-eval-readiness.json) contained 128 prepared
development cases and no model calls. It records preparation only. The later
768 real answer attempts and their failures are documented in the
[completed answer evaluation](../docs/answer-evaluation.md).

## Previous score-aware continuation

The [score-aware report](RESULTS-recall-score-quality.md) evaluates runtime
`0ab49d4f2be6aabe5e51c3314bb9369041af5369`. It preserves the first frozen round
below and evaluates the single development-selected score-aware fusion rule.
Seeds 211/509 and all public heldout questions are now regression data; seeds
883/1297 were reserved before this second run. These generated templates are
not an independent domain test.

Use [the corrected full manifest](recall_score_quality_manifest_v2.json) for a
fresh reproduction. Prepare the two historical baseline worktrees described
below, plus the first-round runtime:

```bash
git worktree add --detach ../baseline-recall 6f5299004642618e606d001b4c574e1bae572a7e
```

Install `.[mcp,clients,benchmark]`, Node 24+, and the pinned corpus/competitor
caches below before starting. Plotting additionally requires `matplotlib`;
install it before a frozen run if charts will be reproduced, because dependency
changes deliberately invalidate a live execution checkpoint. Then run:

```bash
export TIKTOKEN_CACHE_DIR="$PWD/.artifacts/tiktoken"
python -m benchmarks.resume \
  --manifest benchmarks/recall_score_quality_manifest_v2.json \
  --checkpoint .artifacts/score-full-checkpoint.json
PYTHONPATH=. python scripts/assess_score_quality.py \
  --full-checkpoint .artifacts/score-full-checkpoint.json
python scripts/plot_recall_quality.py \
  --assessment benchmarks/results/recall-score-final-assessment.json
```

The measured execution used eleven completed stages from the initial manifest
and five stages from [the cost continuation](recall_score_cost_manifest.json).
The initial migration step correctly refused a schema-3-to-schema-3 comparison;
the corrected migration baseline is preserved v0.3, which supplies schema 2.
The [failure and recovery record](reports/recall-score-recovery.json) retains the
original failed stage. Neither evaluator assertions nor runtime code were
changed to make it pass. The assessment checks all stage arguments and output
hashes against the corrected full manifest, together with matching runtime and
source/data/evaluator identities. Its combined execution index is an audit
record, not a checkpoint to feed back into the runner.

For the recorded split execution, the assessor's default mode reads the two
original checkpoints and verifies their lineage; a fresh full reproduction uses
`--full-checkpoint` as shown above. The figures use separate filenames so the
first-round chart remains attributable to its own runtime.

## First frozen recall-quality round

The [first-round report](RESULTS-recall-quality.md) records the first 13-stage
continuation of the interrupted `perf/recall-quality-budget` work at runtime
`6f5299004642618e606d001b4c574e1bae572a7e`. Its source identity, development choices,
reserved seeds, public regression/expansion cohorts, native component costs and
remaining limitations are separate from the historical v0.3.0 records below.

[recall_quality_plan.json](recall_quality_plan.json) records the evaluation
rules and seeds 211/509 selected before their results.
[recall_quality_corpora.json](recall_quality_corpora.json) lists the exact six
corpus selections for structural preflight. The full public split includes the
previous 256-query regression sample; the report separates the remaining 759
queries and does not call the whole split unseen data.

[recall_quality_manifest.json](recall_quality_manifest.json) executes all final
measurements sequentially. From this checkout, prepare sibling baseline
worktrees at `../baseline-v0.3` (commit
`3ee40946c5407e65fd375a8d47472066a82ae472`) and `../baseline-v0.2` (commit
`a05f88a79ce20be3fd5912c62fc020f8b11ba4a9`). Install `.[mcp,clients,benchmark]`,
use Node 24+, and download the pinned LoCoMo file described below to
`.artifacts/data/locomo10.json`. Prepare the optional competitor cache once:

```bash
python - <<'PY'
from pathlib import Path
from benchmarks.competitors.billion import prepare as prepare_billion
from benchmarks.competitors.ai_memory import prepare, prepare_models
cache = Path('.artifacts/competitors')
prepare_billion(cache / 'billion-context')
prepare(cache)
prepare_models(cache)
PY
export TIKTOKEN_CACHE_DIR="$PWD/.artifacts/tiktoken"
python -m benchmarks.resume \
  --manifest benchmarks/recall_quality_manifest.json \
  --checkpoint .artifacts/recall-quality-checkpoint.json
```

The same command resumes an interrupted run. Completed stages are reused only
after their output hashes and JSON validation pass. Missing/corrupt reports
invalidate the affected stage and its successors. Source, corpus, manifest,
Python, installed dependency, SQLite or Node changes require a new checkpoint;
results from different implementations must not be mixed. The checkpoint uses
an atomic write and an operating-system lock. On POSIX, failed/interrupted
stage process groups are cleaned up before another stage can start.

Paired and component reports retain diagnostic output but exit unsuccessfully
for recorded source changes or context/token-budget violations. Passing these
invariants does not mean a quality target passed. Full-corpus MCP timing retains
duplicate query IDs and clears the result cache outside timing before repeated
query/scope pairs, preserving an uncached first call and a separately measured
immediate repeat for each row.

## v0.3.0 measurement records

The [release interpretation](RESULTS-v0.3.0.md) discusses improvements, remaining
failures, and comparison limits. Complete curves and per-query records are
retained in these reports:

- Paired synthetic heldout 113: [report](results/paired-heldout-113.md),
  [summary](results/paired-heldout-113.summary.json), [full records](results/paired-heldout-113.json.gz).
- Paired synthetic heldout 307: [report](results/paired-heldout-307.md),
  [summary](results/paired-heldout-307.summary.json), [full records](results/paired-heldout-307.json.gz).
- Paired public LoCoMo heldout: [report](results/paired-locomo-heldout.md),
  [summary](results/paired-locomo-heldout.summary.json), [full records](results/paired-locomo-heldout.json.gz).
- Actual shared-page components, public development: [report](results/components-locomo-development.md),
  [summary](results/components-locomo-development.summary.json), [full records](results/components-locomo-development.json.gz).
- Actual shared-page components, public heldout: [report](results/components-locomo-heldout.md),
  [summary](results/components-locomo-heldout.summary.json), [full records](results/components-locomo-heldout.json.gz).
- [Evidence-structure preflight](results/evidence-preflight.json) verifies zero
  annotations split across canonical pages in every newly evaluated corpus,
  for both baseline and candidate. No labels were removed to obtain that result.

Each report has a matching `.summary.json` and complete `.json.gz` beside it.
Synthetic tests are controlled regressions; public LoCoMo is a text-evidence
adaptation; upstream tests are bounded retrieval-component comparisons. None
is a generated-answer accuracy benchmark or proof of universal superiority.

## Version, tokenizer, and public-data comparison

The new `token_compare` harness runs an immutable baseline and the candidate in
independent Python processes. It measures the returned context with actual
`tiktoken==0.12.0` encodings (`cl100k_base` and `o200k_base`), with no character
estimate fallback. These are reference encodings, not all providers' tokenizers
or billed API usage. The production package still has no tokenizer dependency.

```bash
python -m pip install tiktoken==0.12.0
git archive a05f88a79ce20be3fd5912c62fc020f8b11ba4a9 | tar -x -C /path/to/frozen-v0.2.1
python -m benchmarks.token_compare \
  --baseline-src /path/to/frozen-v0.2.1/src --candidate-src src \
  --split development --seed 61 --projects 8 --repeats 3 \
  --budget-chars 2000 8000 --token-budgets 512 1024 2048 \
  --output benchmarks/results/paired-development-61
```

Create the destination directory before `git archive`. Tokenizer downloads may
occur on first use; set `TIKTOKEN_CACHE_DIR` to reuse a prepopulated cache offline.
Source fingerprints before and after each worker detect edits during a run.
Synthetic seeds **113 and 307** were reserved before this optimization round;
seed **61** is development. The older 11/29/47 experiments below are historical
development evidence and must not be reused as fresh heldout evidence.

The paired report separates two questions. The same character caps compare
the real retrieval API directly. A second, explicitly additional stage applies
the identical whole-evidence-block token packer to each engine's single
8,000-character retrieval. It retains blocks in rank order when they fit, may
skip a large block to fit a later one, and never consults evidence labels. It
does not trim source spans or make additional recall calls. Packing latency is
reported separately. This is an evaluation policy, not a native production
token-budget feature.

Recall timings exclude ingestion, token counting, startup, MCP transport, and
model inference. Separate fresh Python CLI timings include startup/imports,
database open, recall, and JSON serialization, with warm OS/disk caches. Real
MCP initialization, tool definitions, and full serialized responses are
measured separately by `benchmarks.mcp_costs`; neither core API JSON nor context
alone is a substitute for those costs.

### External LoCoMo corpus

[LoCoMo](https://github.com/snap-research/locomo) by Maharana et al. provides an
independent public benchmark of persona-agent-generated conversations. These
are generated dialogues, not genuine human-user histories. The upstream data has a
[CC BY-NC 4.0 license](https://github.com/snap-research/locomo/blob/3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376/LICENSE.txt),
which is separate from this repository's MIT code license. Download it outside
this repository, in accordance with that license. No dataset text is vendored
or included in our result files.

```bash
curl -L https://raw.githubusercontent.com/snap-research/locomo/3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376/data/locomo10.json \
  -o /path/to/locomo10.json
python -m benchmarks.token_compare \
  --baseline-src /path/to/frozen-v0.2.1/src --candidate-src src \
  --corpus locomo --locomo-path /path/to/locomo10.json \
  --split heldout --max-queries 256 --repeats 3 \
  --output benchmarks/results/paired-locomo-heldout
```

The loader verifies the pinned file's SHA-256 and size. `locomo_split.json`
records the upstream commit and the conversation-level split, frozen before
outcomes were inspected: two development conversations and eight heldout
conversations. Bounded query selection sorts the SHA-256 hashes of stable query
IDs; it does not select favorable questions or outcomes. `--max-queries 0` uses
all eligible questions. Reports contain IDs, counts, and metrics, never raw
questions, answers, or source quotes.

This is a **text-evidence retrieval adaptation**, not the original LoCoMo
generated-answer benchmark. Each dialogue utterance becomes one source turn
with its speaker name; summaries, answer labels, image captions, and images are
not indexed. We exclude answerable questions with missing/invalid evidence IDs
or image-bearing required evidence, and report every exclusion count. A hit
requires the complete annotated utterance and correct source span; this is
stricter than simply retrieving a relevant page and does not measure whether an
LLM could answer from a smaller fragment. Category 5 questions are retained as
unanswerable diagnostics. The other category IDs remain the upstream IDs.
Source date/time lacks a timezone; UTC is used only as a deterministic indexing
convention. Public conversations, independent wording, and conversation-level
splits reduce synthetic-template leakage but do not establish performance for
every domain or client.

### Actual upstream retrieval components

`component_eval` exports the frozen baseline's adaptive pages once and executes
the pinned Billion-context search kernel and the official ai-memory release
against the same pages and project scopes. It also runs MemoryBook against a
copy of that frozen database. Every selected page passes through the same full
source-page assembler and whole-block token packer. The book keeps its native
hierarchy/FTS fields, so only page granularity and source content are shared;
this does not remove every indexing-feature difference.

```bash
python -m benchmarks.component_eval \
  --baseline-src /path/to/frozen-v0.2.1/src --candidate-src src \
  --engines candidate billion-context ai-memory-hybrid \
  --cache /path/to/competitor-cache \
  --corpus locomo --locomo-path /path/to/locomo10.json \
  --split development --max-queries 128 --repeats 3 \
  --output benchmarks/results/components-locomo-development
```

The first execution downloads verified pinned upstream code/binaries and, for
ai-memory hybrid, the default local MiniLM model. `--offline` requires those
cache files to exist and prevents downloads. See
[competitor adapter documentation](competitors/README.md) for pins, setup,
native search routes, and model verification. No provider keys or paid model
calls are used. The shipped native embedding backfill must finish without
errors before retrieval. A separate post-measurement diagnostic verifies the
active native search streams, without adding explain fields to measured
payloads.

This comparison reports source coverage under a common context budget, native
preview payload costs, and actual ai-memory full-read costs separately. A short
preview does not receive credit for evidence available only after a read.
The native read-cost policy always reads all mapped top-k pages, even if a
preview already contains enough evidence. It is a fixed, reproducible policy,
not a minimum-read strategy or a token-budget-adaptive native policy; a
preview-only consumer can spend less.
Native auto-generated metadata pages consume top-k positions and tokens but
earn no evidence. MemoryBook timing includes in-process recall/context
assembly; Billion exposes kernel and IPC roundtrip timings; ai-memory uses its
actual HTTP/MCP transport. These boundaries differ. It does not benchmark
Billion's summarization/proxy workflow, Claude-mem's full pipeline, paid model
inference, or end-to-end agent answer quality. Lower tokens in a preview alone
cannot establish a superior complete memory system.

## Historical segmentation experiments

This harness compares `session`, `turn`, and `adaptive` segmentation, each with
`flat` and `book` ranking. It exercises the same `MemoryBook.recall` implementation
and budgets for all six configurations. It does **not** execute external memory
projects, call a language model, or claim to represent real user workloads.

## Run

From the repository root, after installing the package (or with `PYTHONPATH=src`):

```bash
python -m benchmarks.run --split development --seed 11 --projects 8 \
  --budget-chars 2000 8000 --repeats 3 \
  --output benchmarks/results/development-11
```

After finalizing parameters, use fresh seeds and the heldout wording bank:

```bash
python -m benchmarks.run --split heldout --seed 29 --projects 8 \
  --budget-chars 2000 8000 --repeats 3 \
  --output benchmarks/results/heldout-29

python -m benchmarks.run --split heldout --seed 47 --projects 8 \
  --budget-chars 2000 8000 --repeats 3 \
  --output benchmarks/results/heldout-47
```

The commands write a gzip-compressed complete JSON report with per-query evidence
outcomes, a smaller `.summary.json` with aggregate and category metrics, and a
Markdown report linking both. Gzip headers omit filenames and use a zero timestamp;
decompression is checked before writing. No evidence rows are removed from the
complete archive. The summary records its uncompressed SHA-256 checksum.
`--dump-dataset path.json` additionally exports synthetic sessions and independent
evidence labels. A nonzero exit status signals a context budget or size-accounting
violation; low recall is a reported result rather than an artificial pass/fail
threshold. `--projects 2 --repeats 1 --no-cache-measurement` makes a smaller smoke
run. `--max-page-chars` (default 900), `--min-page-chars`, and `--similarity-threshold` support
parameter experiments on development data. A narrow development sweep can use
`--segmentation adaptive --strategy book`; the final comparison should keep all
three segmentations and both retrieval strategies.

## Dataset

The original short-session portion contains four explicit tasks with three dated sessions and four
user turns per session: quote caching, authentication, release rollback, and
background workers. Half of the projects use Chinese and half use English.
The long-answer cases place evidence in the middle of an operational runbook.
The same component names recur across projects, which tests scope handling.
Explicit task identifiers are input metadata, not hidden labels available only
to the book strategy.

Dataset v2 additionally gives each project two mixed-topic engineering journals
with 64 user questions each. Twenty independently authored domain procedures
cover webhook recovery, backups, schema migration, indexing, quotas, scheduling,
attachment processing, auditing, billing, feature rollout, CDN behavior,
connection pools, exports, leases, notifications, pagination, tracing,
accessibility, configuration changes, and deletion propagation. The procedures
include code and operational review notes. A long single answer assembles these
procedures into a disaster recovery manual with evidence in the middle and near
the end. Another query requires two facts 47 turns apart in one journal.

The default eight-project development corpus exceeds one million source
characters and contains 112 sessions, 1,408 user turns and 168 queries. The
source text remains templated synthetic data: scale and varied procedures do
not make it a real-world evaluation. `--short-sessions` reproduces the original
v1 corpus; its development report is retained separately so corpus changes are
not presented as algorithm-only gains.

Cases cover factual lookup, similar terminology, project disambiguation,
cross-session evidence, original and revised decisions, short follow-up
questions, long answers, low-overlap paraphrases, and unanswerable questions.
The dataset version, complete content fingerprint, random seed, and source size
are recorded in each report. Development and heldout use separate phrasing banks.

These are generated examples with a limited set of software-task templates.
Different seeds change names, values, ordering and filler, but do not establish
generalization to arbitrary real conversations. A split is heldout only until
its results are used for tuning; the CLI cannot enforce research discipline.

## Evidence and cost

Ground truth names the **original session and zero-based user turn**, plus the
required fact text. It does not name a generated section or page. A fact counts
only if its text appears in a returned hit with the correct source reference and
survives into the actual, budgeted context. The evaluator also checks that the
reported original-turn character interval actually contains the fact, and that
the project matches the requested scope. Thus a whole-session hit does not get
credit for facts removed by excerpting. Cross-session queries require all facts
for the complete-evidence metric.

Character budgets include citation headers. Actual characters and UTF-8 bytes
are exact; engine token estimates are not tokenizer measurements. Overlapping
source content is measured using original turn coordinates, not page-local
coordinates or semantic similarity. A no-answer query returning some context is
reported as `unanswerable_nonempty_rate`; this is not an answer-generation or
hallucination metric. Old evidence returned without the requested current
evidence is reported separately from returning both versions.

## Timing boundaries

Main timings wrap the `recall` API with `perf_counter_ns()` and disable result
caching. Query order is shuffled reproducibly on each repetition. SQLite and OS
page caches are not flushed. The first query per configuration still runs in the
same Python process, so its timing is **not cold-process startup latency**.

Hot-cache timings immediately repeat a warmed query. They describe best-case
cache hits, not a mixed workload or cache-eviction performance. Import time,
MCP transport, network access, model inference and end-to-end answer time are
outside this benchmark. Hardware, runtime versions and the engine Python-source
fingerprint are recorded for interpreting the observed numbers.

Evaluator v1.2 also hashes the package's Python source after the run and reports
whether it remained unchanged. Final release measurements use a fresh Python
process for each seed, so previously imported modules cannot outlive a source
update. A source change during a run produces a nonzero CLI exit status.

## Evaluator tests

```bash
python -m unittest discover -s tests -p test_benchmark.py -v
```

Tests check deterministic generation, original-source label integrity, separate
phrasing banks, budget enforcement, exact provenance matching, partial
cross-session evidence, stale-result accounting, and continuation-page offsets.
They do not assert that the new approach must outperform a baseline.
