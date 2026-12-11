# Round 4: frozen retrieval improvements — 2026-12-11

Status updated **2026-12-11**. This round has completed the selected
LegalBench-RAG v2's actual-provider evaluation and source/store audits,
rejected a less robust v3 follow-up, and completed three unchanged
semantic-candidate LoCoMo trials and three unchanged ConvoMem transfer
trials. Both candidates improve all three mean recall metrics against their
fresh baselines, with individual losses and costs preserved. Complete LoCoMo
and ConvoMem artifact bundles and three-trial manifests are published in the
existing MemOS submission.
The three upstream submission PRs remain open and unmerged; no accepted
first-place position is established by this report.

| Workstream | Verified evidence | Current decision |
|---|---|---|
| LegalBench-RAG sections v2 | Complete official CLI run after fresh 714-document native ingestion: **86.40706448%**, up from 85.80086302%; exact frozen-ranker parity | Published in AMB PR #112; maintainer acceptance pending |
| LegalBench-RAG sections v3 | Development improved, but complete and historical-check means both regressed against v2 | Rejected; all probes, frozen sources and failures retained |
| LoCoMo semantic candidate union | Three-run mean: **88.7319% Hit / 83.3361% macro evidence recall / 78.3216% all-evidence**; paired gains +0.6223 / +0.4462 / +0.0673 pp | All three frozen complete-corpus gates pass; published in existing MemOS PR #129 at `2728a3a` |
| ConvoMem unchanged hybrid transfer | Three-run mean: **89.6641% Hit / 87.9845% macro evidence recall / 86.3049% all-evidence** on 525 inputs / 387 scoreable; gains +0.7752 / +0.6460 / +0.5168 pp over native | All three predeclared gates pass with identical rankings; still below the published reference; published in existing MemOS PR #129 at `6be63f3` |
| MemOS reproduction scripts | Symlink-safe Node CLI entry detection, four regression tests, archived result-bundle validation | Published as `a6cfc5`; retrieval scores unchanged |

## LegalBench-RAG: v2 is the selected candidate

V2 adds three general lexical concept groups for recording/retention,
ordinary business operations, and auditing/inspection. Source routing,
section extraction, numerical weights, definition matching, and window
packing retain the previous policy. Queries and source text are the only
ranking inputs. All 714 original documents remain searchable; outputs contain
at most five disjoint original source spans within 4,096 joined `cl100k_base`
tokens. The previous provider remains unchanged.

The complete source-ranker replay and subsequent actual-provider execution
use the unchanged upstream AMB scorer. The rerun baseline exactly reproduces
all 776 archived official score, correctness, and reason fields. Actual v2
results match the frozen source-ranker results for every question:

| Partition | Questions | Previous sections provider | Selected v2 | Change |
|---|---:|---:|---:|---:|
| Development | 267 | 87.1043% | 87.7853% | +0.6810 pp |
| Previously exposed historical check | 509 | 85.1171% | 85.6841% | +0.5670 pp |
| Complete mini suite | 776 | 85.8009% | **86.4071%** | **+0.6062 pp** |

Nine complete-suite question scores improve, three decline, and 764 tie.
All four complete-suite group means are at least as high as the baseline.
This is a small measured improvement; it does not establish statistical
significance, a new hidden-holdout result, or answer-generation accuracy.
The historical Hindsight neutral-name reference recorded in the
[previous full report](../round3-20261210/legalbench-rag/full-report.md)
is 87.2241%, still above this verified v2 result.

The subsequent v3 experiment evaluated six predeclared development-only
allocation policies. Its best development policy reached 88.3329%, but the
complete score fell to 86.3803%, below v2's 86.4071%; the 509-question check
also declined. V3 failed its stated promotion rule and was rejected without
further tuning after the check. V2 remains the selected provider.

The fresh [official CLI evaluation](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48710633761)
**completed successfully** on 2026-12-11 at 12:10 Asia/Shanghai (04:10 UTC).
It ran the frozen v2 through the actual provider and unchanged AMB CLI, with
fresh native source-store ingestion. All 776 official scores, correctness
flags, reasons, source routes and spans match the frozen replay. Both source
audits passed, and the 714-document stored-content receipt exactly matches
the archived original receipt. Twelve recorded audit contracts passed under
`python -OO`: one complete control and eleven deliberately altered copies.

The execution used source commit
`e2c67181250f302601c2b2b453bfcbbd6f81a41b`, native core
`856775d4e0d7fde81fb7ccc922b9922dff2cdd7f`, and AMB
`100c6c0725645b2a3199bf972fb0ad42ded1d0bd`. Actions artifact `16486666220`
is `sections-v2-48710633761` (3,838,745 bytes), with ZIP SHA-256
`84d1ec5cae8a442bf40689a602ea37ebed4e53f97790dce1da8cf651a2927de1`.
An independent extracted-file check verified all eight execution-manifest
hashes and the decompressed receipt/result hashes. These actual receipts
supersede the earlier pending-execution status without rewriting frozen
development records.

This run ingested the corpus in **44.0858 seconds**, averaged **58.4 ms** per
retrieval and **3,434.5 rendered-context tokens**, and used zero inference API
calls. Joined source excerpts remain at most 4,096 tokens; rendered-context
headers raise the largest displayed context to 4,172. The official `correct`
field is 703, while the headline is mean marked-character recall rather than
703/776. The recorded hosted timing does not establish a same-machine
latency comparison with the previous baseline.

Detailed evidence:

- [Protocol, reproduction commands, limitations and all result groups](legalbench-rag/README.md).
- [V2 freeze](legalbench-rag/freeze.json), [all development attempts](legalbench-rag/development-history.json), and [complete paired results](legalbench-rag/paired.json).
- [Six allocation probes and selection history](legalbench-rag/packing-probe-history.json), [v3 freeze](legalbench-rag/v3-freeze.json), and [v3 rejection results](legalbench-rag/v3-paired.json).
- [Actual-provider wrapper](legalbench-rag/run_official.py), [official result/source auditor](legalbench-rag/audit_official.py), and [audit tamper contracts](legalbench-rag/audit_contract_tests.py).
- [Completed actual-provider execution](legalbench-rag/hosted-v2/execution.json), [official result](legalbench-rag/hosted-v2/official-result.json.gz), and [independent artifact verification](legalbench-rag/hosted-v2/verification.json).

## LoCoMo: three complete frozen trials improve the mean metrics

The candidate unions the original first 40 lexical candidates with up to
40 semantic candidates, each representing an original speaker/text turn.
It retains the frozen neural provider's first five results and fills the
remaining slots with the existing cross-encoder. The selected own-turn/context
mixture is 0.25/0.75; additional rank fusion and neighbor penalties are zero.
The original forty candidates retain their original separate inference
batches. This bounds source expansion while preserving baseline logits.

Selection used only conversations 0 and 1: 304 inputs, of which the unchanged
upstream scorer scores 302. Both conversations were already exposed in
earlier development. The remaining public conversations were also evaluated
in earlier project rounds, so the completed full run is a regression check.

| Development metric | Frozen neural baseline | Selected candidate | Change |
|---|---:|---:|---:|
| Hit@10 | 90.0662% | 91.3907% | +1.3245 pp |
| Macro evidence recall@10 | 85.9327% | 87.2296% | +1.2969 pp |
| All-evidence recall@10 | 82.1192% | 83.4437% | +1.3245 pp |

The improvement is uneven. Multi-hop all-evidence recall increases from
12/43 to 13/43, but multi-hop hit rate decreases from 33/43 to 32/43.
Conversation 1 also loses one hit. All 28 new configurations remain archived,
including the rejected collection/diversity and less-protected semantic
policies. Earlier project development history is disclosed separately.

The semantic expansion costs more. Development hybrid feature generation
averaged 1,326.77 ms per query versus 782.79 ms for the independently executed
baseline, approximately 1.69 times as much. Feature generation excludes the
subsequent scanned selector and is not a final-provider latency measurement.
Indexing the two conversations took approximately 14.836 seconds versus
0.078 seconds, excluding model initialization. The extra semantic model
requires about 118.45 MB of weights plus 9.08 MB of tokenizer data. These
costs and the category losses remain relevant to any promotion decision.

Read-only review verified all eight frozen retrieval/harness hashes and all
32 pinned core-source hashes. Seven new and three existing dialogue contracts
passed against the pinned native core. The tests exercise original-source
membership, session/conversation isolation, cache invalidation, candidate
bounds, query-order independence, preserved baseline batches, and invalid
feature rejection. The fresh development inference independently reproduced
all 304 baseline rankings from the preserved first-forty block. The worker
accepts raw sessions and question strings; gold IDs, categories and benchmark
identifiers stay in the scoring harness.

The frozen full evaluation runs as five disjoint conversation-pair jobs.
Those shards form **one complete trial**, containing all 1,986 inputs and
1,982 scoreable questions. The aggregator verifies complete question and
conversation coverage, gold identity, source membership, unique returned IDs,
and the ten-result bound, then reruns the unchanged upstream scorer. In
shared-quality mode the baseline is reconstructed from fresh preserved
inference and has **unmeasured latency (`null`)**; its per-question rows omit
latency. Candidate search calls are measured, with indexing, model loading
and shard hardware separately disclosed. This cannot establish a comparative
end-to-end latency advantage.

The first [complete CI trial](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48711223964)
at source `653dce2fc023fadbf422fb77e62c09f6017edc17` and the
[two unchanged repeats](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48713461777)
at `fd77b6cd10d8f687376f473e2b0240e7ba8816a0` are complete and independently
audited. Across all 18 original archives and 123 extracted files, digests,
source/model/runtime receipts and frozen code identities match. Independent
invocations of the unchanged scorer and aggregator reproduce each trial's
summary and both full question files byte-for-byte. The source commits
differ because the repeat workflow packages subsequent executions; retrieval
parameters and all eight frozen retrieval/harness files are identical.

The following are **three-run means ± sample standard deviation**. Scores
are percentages; the standard deviations are percentage points and use
denominator `n - 1` across three full trials.

| Complete-corpus metric | Fresh preserved baseline | Frozen semantic union | Mean paired difference |
|---|---:|---:|---:|
| Hit@10 | 88.1097% ± 0.0291 pp | 88.7319% ± 0.0771 pp | +0.6223 pp |
| Macro evidence recall@10 | 82.8899% ± 0.0136 pp | 83.3361% ± 0.0715 pp | +0.4462 pp |
| All-evidence recall@10 | 78.2543% ± 0.0000 pp | 78.3216% ± 0.0771 pp | +0.0673 pp |

All three complete-corpus non-regression gates pass. Trial 1 ties on
all-evidence recall; trials 2 and 3 improve all three metrics. Net complete
all-evidence successes increase by zero, one and three per run. Each
question's improvements and losses remain preserved; the result uses the
mean of all three executions, including the tie.

The previously exposed conversations 2–9 lose all-evidence successes in
**every run**, by four, one and one questions. Their mean all-evidence
recall falls **77.5595% → 77.4405%**, while their hit and macro recall means
improve. Development gains offset these losses in the complete scores.
Multi-hop all-evidence improves from 74/282 in each baseline to 78, 78 and
79/282, a candidate mean of 27.7778%. Adversarial and single-hop each lose
five complete successes in every trial. These consistent regressions and
the very small overall all-evidence gain limit the improvement claim.

The mean of the three candidate run medians is **876.51 ms**; the mean of
their mean latencies is **928.30 ms**. Pooling all 5,958 timed queries instead
gives p50 **883.40 ms** and p95 **1,755.64 ms**. Four CPU models occur across
the 15 jobs. Baseline timing remains unmeasured, so no cross-method latency
ratio is available. Per-trial indexing sums are 93.456, 101.767 and 75.675
seconds; the extra embedding weights/tokenizer total 127,535,388 bytes.
The original fixed policy passed its stated gate; statistical significance,
hidden-holdout generalization and accepted rank remain unestablished.

Detailed evidence:

- [Development protocol, costs, regressions and reproduction commands](dialogue/README.md).
- [Frozen configuration, source/model identities and runtime pins](dialogue/hybrid-freeze.json).
- [All development artifact hashes](dialogue/development-artifacts.json) and [selected development changes](dialogue/development/hybrid-protected/selected-development-paired.json).
- [Synthetic independent/shared wrapper parity](dialogue/wrapper-smoke.json) and [source/model guard checks](dialogue/wrapper-guard-checks.json).
- [Previously submitted three-run neural results](../round3-20261210/dialogue-neural/README.md).
- [First complete trial, category/subset losses and costs](dialogue/FIRST-TRIAL.md) and [independent verification](dialogue/first-trial-verification.json).
- [Final three-trial means, losses, costs and execution identities](dialogue/FINAL-THREE-TRIALS.md) and [complete independent verification](dialogue/final-three-trial-verification.json).
- [Supplemental later CI of the previous neural policy](dialogue/baseline-validation-48712165211/README.md), kept separate from the three paired hybrid trials.

## ConvoMem: three unchanged transfer trials improve the native baseline

The new evaluation retains all **525 original inputs**, including 138 with
empty gold evidence; the unchanged official scorer scores 387. Every question
gets a fresh store containing only its original messages. The worker receives
only its question and speaker/text sessions. It cannot see gold evidence,
answers, categories, benchmark IDs or evidence flags. Original conversation
boundaries and all 24,696 original messages are preserved.

First, the unchanged native retriever ran three complete times. After its
aggregate result was observed, the already-frozen LoCoMo hybrid was transferred
without ConvoMem parameter search. A separate pre-query freeze fixed the
source, input and model identities, the exact LoCoMo policy, and the first-run
continuation gate. That gate required all three recall metrics to meet or
exceed native before allowing exactly two unchanged repeats. All three pass.

| Complete-corpus metric | Three-run native mean | Three-run transferred hybrid mean | Change | Published reference |
|---|---:|---:|---:|---:|
| Hit@10 | 88.8889% | **89.6641%** | +0.7752 pp | 90.9561% |
| Macro evidence recall@10 | 87.3385% | **87.9845%** | +0.6460 pp | 89.4057% |
| All-evidence recall@10 | 85.7881% | **86.3049%** | +0.5168 pp | 87.8553% |

All three hybrid executions return identical ordered rankings. The displayed
sample standard deviations are 0.0000 pp; the original JavaScript summary's
approximately 1.36e-16 macro-recall residual is preserved as floating-point
rounding, not measured ranking variation. Each trial has 15 improved and 12
worse hit outcomes, and 20 improved and 18 worse all-evidence outcomes against
native. The best tested configuration still trails the published reference
by 1.2920, 1.4212 and 1.5504 pp respectively.

The frozen output cap is `min(10, max(0, N-1))`, where N is the original
message count. No case is padded with dummy sources, dropped, or allowed to
return its entire source corpus. All 14 scoreable small-corpus cases reach
100% on these three metrics in both methods, so the stricter cap does not
explain the remaining reference gap. All six data files are now pinned, and
all question and gold-ID arrays match the published reference. Its historical
artifact lacks source-text hashes for five files, which limits full historical
byte-identity claims.

The local CPU hybrid takes **676.09, 729.13 and 724.54 seconds** for the three
complete runs; the two repeats run concurrently on a shared host. Their query
p50 values are 681.21, 745.19 and 738.56 ms. Source indexing, model loading,
and query costs remain separate in the receipts. Native completes each full
run in roughly 3.2–3.7 seconds, so the small recall gain has a substantial
local compute cost. These observed timings are not a controlled cross-system
speed comparison. This public sample is a known regression set, with native
results observed before transfer; it is not an unseen generalization test.

Detailed evidence:

- [Native three-run protocol, results and data limitations](convomem/README.md).
- [Hybrid transfer protocol and all three results](convomem/hybrid-transfer/README.md).
- [Pre-query hybrid freeze](convomem/hybrid-transfer/freeze.json) and [unaltered three-trial summary](convomem/hybrid-transfer/summary.json).
- [Independent fresh-directory rescoring and raw-source checks](convomem/hybrid-transfer/independent-three-trial-verification.json).

## Published MemOS reproduction fix

Commit [a6cfc585172da8eb6a1c2226826fa65814ed7c4c](https://github.com/Afloat16/memos/commit/a6cfc585172da8eb6a1c2226826fa65814ed7c4c)
fixes Node CLI entry-point detection when the reproduction checkout is
accessed through a symlink. Previously `summarize.mjs` could exit without
writing its summary in that configuration. The fix canonicalizes the entry
paths and covers ordinary and symlinked invocation, including
`--preserve-symlinks-main`.

Four CLI regression tests pass against three archived 500-question receipts;
the two pre-fix failures are retained. The 49-file bundle manifest and all
50 checksum entries were verified. This is a reproduction reliability fix:
it introduces no new model inference, retrieval policy or scorer changes,
and does not increase any previously submitted score. It is already included
in [MemOS PR #129](https://github.com/Markgatcha/memos/pull/129).

## Published complete result bundles

The active LoCoMo manifest was promoted at
[`2728a3a`](https://github.com/Afloat16/memos/commit/2728a3a2e44c26997147e4c61242a47c5524bcb5)
only after the immutable
[three-trial artifact bundle](https://github.com/Afloat16/memos/tree/3a6d21097fe7303fe6506f910199a19c5eddb61a/benchmarks/leaderboard/artifacts/ai-memory-book-hybrid-dialogue)
was published. It retains all 18 original archives, raw complete outputs,
independent rescoring, exact previous valid manifest and sixteen portable
replay controls. A clean setup/model-initialization preflight passed; the
packaged three-fresh-local-run command was not executed end to end. Its quality
evidence is the three actual hosted trials.

The new ConvoMem manifest was published at
[`6be63f3`](https://github.com/Afloat16/memos/commit/6be63f38383aa838123ed2aa58f30be96070b1bc),
after its immutable
[six-trial artifact bundle](https://github.com/Afloat16/memos/tree/2054b5245eb28eac7f93597a4ea2ab451acd819d/benchmarks/leaderboard/artifacts/ai-memory-book-convomem).
The bundle has 79 files and 1,478,732 bytes; its inventory covers every other
file, and 47 archived files exactly match the original final evidence.
It preserves both original freezes and creates explicitly separate local
execution bindings for freshly compiled binaries. Clean native-only setup,
prepared native/hybrid preflight, all six archive replays and seventeen
portable controls passed. All six scored gzip files remain byte-identical in
the clean-source offline check. Packaging ran zero new benchmark queries;
the full packaged native-plus-hybrid inference sequence was not rerun end to
end. All scientific source/model/input/reference identities remain fixed.

All publication trees were independently matched to the reviewed local Git
tree before branch updates. Existing LongMemEval-S scores and other systems'
entries remain intact. The [submission snapshot](SUBMISSION-STATUS.json)
records exact public heads, immutable bundles and observed review state.

## Upstream submission and leaderboard status

The following statuses were read from the live GitHub API on 2026-12-11.
An open submission is not an accepted leaderboard entry.

| Upstream submission | Latest visible state | Submitted evidence | Round 4 status |
|---|---|---|---|
| [MemOS #129](https://github.com/Markgatcha/memos/pull/129) | Open, unmerged; head `6be63f3` | Three-run LoCoMo hybrid, three-run ConvoMem transfer with all native baselines, and preserved original LongMemEval-S | Updated manifests and immutable complete bundles published; awaiting maintainer reproduction and acceptance |
| [Agent Memory Benchmark #112](https://github.com/hindsightai/agent-memory-benchmark/pull/112) | Open, unmerged; head `da6766d` | Selected sections v2 **86.4071%** on all 776 questions, retained v1 85.8009%, and unchanged identity-provider evidence | New result and byte-identical provider published with source/store audits; awaiting maintainer acceptance |
| [PrecisionMemBench #22](https://github.com/tenurehq/precisionMemBench/pull/22) | Open, unmerged; head `58c306f` | Reproducible native wrapper with all 77 single-query and 12 multi-turn result records; semantic failures retained | No new native PrecisionMemBench result from these retrieval experiments |

The currently submitted MemOS configurations retain their complete metric
sets:

| Submitted configuration | Dataset and depth | Hit | Macro evidence recall | All-evidence recall |
|---|---|---:|---:|---:|
| Frozen semantic-candidate dialogue provider, three-run mean | LoCoMo, 1,986 inputs / 1,982 scoreable, K=10 | 88.7319% | 83.3361% | 78.3216% |
| Unchanged frozen hybrid transfer, three-run mean | ConvoMem public sample, 525 inputs / 387 scoreable, K<=10 with strict source cap | 89.6641% | 87.9845% | 86.3049% |
| Original native session retrieval, three runs | LongMemEval-S, full 500, K=20 | 99.8% | 97.9700% | 95.6% |

The predecessor LoCoMo neural submission (88.0928% / 82.8773% / 78.2375%)
and all its original artifacts remain preserved; it is not the active hybrid
manifest. ConvoMem's preserved native mean is 88.8889% / 87.3385% / 85.7881%.

The separate lexical LongMemEval-S candidate has 99.6% Hit@20 and 96.6%
all-evidence recall. Its all-evidence result must not be combined with the
native configuration's 99.8% hit rate. See the
[LongMemEval-S submission record](../round3-20261210/longmemeval-s/SUBMISSION.md).

At the status check, the upstream
[MemOS current-entries table](https://github.com/Markgatcha/memos/blob/main/docs/benchmark-leaderboard.md)
listed MemOS 1.6.27 at 65.0% Hit@10 / 59.8% evidence recall for the complete
LoCoMo corpus, from one run, and 99.4% Hit@20 / 96.4% all-evidence recall for
full LongMemEval-S, from three runs. Our pending LoCoMo submission is
numerically higher on the displayed full-corpus retrieval metrics; our
submitted native LongMemEval-S configuration has higher hit rate but lower
all-evidence recall. These are published-row comparisons, not newly executed
same-machine comparisons. The upstream table's separate conversations 0–1
subset must not be compared with a complete-corpus score. Maintainer
acceptance and the chosen metric still determine any leaderboard position.

The [11 December entry audit](entry-audit/README.md) also rechecks AML and
LongMemEval-V2 against official sources. No new AML admission opening was
confirmed. LME-V2's complete two-domain reader/judge/package requirements
remain; its readable public form is not evidence that a submitted package
has been accepted. Neither target receives a ranking from retrieval-only
scores in this report.

## Remaining gates

1. Address concrete maintainer reproduction/review findings in the three
   existing submissions; their code and complete measured evidence are now
   published. Acceptance and official ranking remain external decisions.
2. Use retained question/category losses to predeclare the next general
   retrieval experiment: LoCoMo complete multi-hop evidence, ConvoMem
   preferences/implicit connections, remaining legal coverage and CPU costs.
   Preserve the current candidates and promote only a complete verified gain.
3. Follow confirmed AML admission and LME-V2 model/domain requirements before
   extending accepted-ranking claims. Keep free-compute constraints and the
   current text-only adapter limitation explicit.
4. Use a genuinely new evaluation set for an independent generalization
   claim. Repeated optimization on these public suites cannot provide that
   independence, even when each execution is fresh.

The goal of multiple accepted leading results remains active. The current
evidence supports a published actual-provider legal improvement, three
complete improved dialogue trials and three complete improved ConvoMem
transfer trials, with costs and regressions retained. It does not yet
establish that goal.
