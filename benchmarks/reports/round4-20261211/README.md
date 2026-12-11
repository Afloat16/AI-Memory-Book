# Round 4: frozen retrieval improvements — 2026-12-11

Status updated **2026-12-11**. This round has completed the selected
LegalBench-RAG v2's actual-provider evaluation and source/store audits,
rejected a less robust v3 follow-up, and started the frozen semantic-candidate
LoCoMo experiment's first full evaluation. The
MemOS submission also contains a published reproduction-script fix. The
three upstream submission PRs remain open and unmerged; no accepted
first-place position is established by this report.

| Workstream | Verified evidence | Current decision |
|---|---|---|
| LegalBench-RAG sections v2 | Complete official CLI run after fresh 714-document native ingestion: **86.40706448%**, up from 85.80086302%; exact frozen-ranker parity | Passed response/source/store audits; selected for upstream submission update |
| LegalBench-RAG sections v3 | Development improved, but complete and historical-check means both regressed against v2 | Rejected; all probes, frozen sources and failures retained |
| LoCoMo semantic candidate union | 302 scoreable development questions: roughly **+1.3 percentage points** on each of the three overall recall metrics | Frozen; first full CI trial running; existing submitted neural provider remains current |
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

## LoCoMo: semantic coverage candidate frozen before full evaluation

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
in earlier project rounds, so the planned full run is a regression check.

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

The candidate must improve or tie all three complete-suite recall metrics
against the fresh baseline before promotion. The first
[complete CI trial](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48711223964)
started at source `653dce2fc023fadbf422fb77e62c09f6017edc17` and was running
at this report's status check; no full-corpus candidate score is claimed here.
Only a passing source-audited first trial justifies additional complete
repeats for a three-run submission.

Detailed evidence:

- [Development protocol, costs, regressions and reproduction commands](dialogue/README.md).
- [Frozen configuration, source/model identities and runtime pins](dialogue/hybrid-freeze.json).
- [All development artifact hashes](dialogue/development-artifacts.json) and [selected development changes](dialogue/development/hybrid-protected/selected-development-paired.json).
- [Synthetic independent/shared wrapper parity](dialogue/wrapper-smoke.json) and [source/model guard checks](dialogue/wrapper-guard-checks.json).
- [Previously submitted three-run neural results](../round3-20261210/dialogue-neural/README.md).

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

## Upstream submission and leaderboard status

The following statuses were read from the live GitHub API on 2026-12-11.
An open submission is not an accepted leaderboard entry.

| Upstream submission | Latest visible state | Existing submitted evidence | This round's pending replacement |
|---|---|---|---|
| [MemOS #129](https://github.com/Markgatcha/memos/pull/129) | Open, unmerged; head `a6cfc5` | Three-run LoCoMo neural and original LongMemEval-S retrieval artifacts; symlink fix published | Semantic-union LoCoMo candidate only if complete evaluation and required repeats pass |
| [Agent Memory Benchmark #112](https://github.com/hindsightai/agent-memory-benchmark/pull/112) | Open, unmerged; head `100c6c0` at the submission-status check | Sections 85.8009% on all 776 questions; separate identity-provider evidence | Sections v2's 86.4071% actual-provider run and source/store audits have passed; upstream artifact update pending |
| [PrecisionMemBench #22](https://github.com/tenurehq/precisionMemBench/pull/22) | Open, unmerged; head `58c306f` | Reproducible native wrapper with all 77 single-query and 12 multi-turn result records; semantic failures retained | No new native PrecisionMemBench result from these retrieval experiments |

The currently submitted MemOS configurations retain their complete metric
sets:

| Submitted configuration | Dataset and depth | Hit | Macro evidence recall | All-evidence recall |
|---|---|---:|---:|---:|
| Existing local cross-encoder dialogue provider, three-run mean | LoCoMo, 1,986 inputs / 1,982 scoreable, K=10 | 88.0928% | 82.8773% | 78.2375% |
| Original native session retrieval, three runs | LongMemEval-S, full 500, K=20 | 99.8% | 97.9700% | 95.6% |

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

## Remaining gates

1. Publish the completed v2 actual-provider evidence in the existing AMB
   submission, preserving all 776 emitted responses, official scores,
   714-document source/store verification and prior failed attempts.
2. Finish the frozen LoCoMo full trial, merge all five disjoint shards, and
   inspect the complete and previously exposed conversations 2–9 results,
   including category losses. Apply the declared three-metric gate before
   deciding whether to repeat or reject.
3. Update the existing upstream submissions only with complete, reproducible
   evidence for the selected configuration. Preserve earlier submissions,
   rejected candidates, measured costs and all regression rows.
4. Use a genuinely new evaluation set for an independent generalization
   claim. Repeated optimization on these public suites cannot provide that
   independence, even when each execution is fresh.

The goal of multiple accepted leading results remains active. The current
evidence supports a verified actual-provider legal improvement and a promising
development-only dialogue candidate; it does not yet establish that goal.
