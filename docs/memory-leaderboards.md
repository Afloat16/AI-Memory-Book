# External memory evaluations and leaderboard submissions

## Public retrieval experiments and submissions — 16 December 2026

[Round 13](../benchmarks/reports/round13-20261216/README.md) compares the
new opt-in snapshot with ordinary recall on ADEBench and reports separate
model-free Bench’d, LMEB and ATM-Bench experiments. The [status review](../benchmarks/reports/round13-20261216/STATUS.zh-CN.md)
counts independent projects separately from configurations, reference methods
and pending listings. No organizer-confirmed rank is claimed.

## Audited retrieval results — 14 December 2026

The [current campaign report](../benchmarks/reports/round9-20261214/README.md)
retains development attempts, frozen source identities, complete hosted
results, failed candidates and independent rescoring. External submissions
remain subject to the corresponding maintainer's reproduction and acceptance;
these measurements do not establish an accepted first-place ranking.

| Evaluation | Complete measured result | Evidence and submission |
| --- | --- | --- |
| MemOS LoCoMo retrieval, 1,986 inputs / 1,982 scoreable, `k=10` | Three frozen hybrid trials: **88.7319% Hit**, **83.3361% macro evidence recall**, **78.3216% all-evidence recall**. Sample SDs are 0.0771, 0.0715 and 0.0771 percentage points. | [Three-trial report](../benchmarks/reports/round4-20261211/dialogue/FINAL-THREE-TRIALS.md); [submission PR #129](https://github.com/Markgatcha/memos/pull/129). |
| MemOS ConvoMem public sample, 525 inputs / 387 scoreable, `k<=10` | Three frozen ConvoMem-specific trials: **91.7313% Hit**, **90.6977% macro evidence recall**, **89.6641% all-evidence recall**; all full rankings identical and all three primary sample SDs zero. Gains over the prior hybrid: **+2.0672 / +2.7132 / +3.3592 pp**. | [Complete three-trial result](../benchmarks/reports/round5-20261211/convomem-quality/FULL-RESULTS.md); [independent audit](../benchmarks/reports/round5-20261211/convomem-quality-full-independent-audit.json); [separate portable replay](../benchmarks/reports/round5-20261211/convomem-quality/portable-validation/README.md) matches every ordered result and quality field; [new three-trial manifest](https://github.com/Afloat16/memos/blob/96e32e1849d6d5c3723cc2aa750e77e90d66d91a/benchmarks/leaderboard/ai-memory-book-convomem-retrieval.json) is submitted through [existing PR #129](https://github.com/Markgatcha/memos/pull/129). |
| Agent Memory Benchmark LegalBench-RAG mini, 776 questions | Frozen guarded-frontload mean character recall **86.7252%**, up from sections-v2 **86.4071%** under the same source and context constraints. The completed official CLI and all 714 native stored documents passed the original audits; recovered results match every frozen row and guard receipt. | [Recovered official result and independent receipt audit](../benchmarks/reports/round8-20261214/official-recovery/README.md); [existing submission PR #112](https://github.com/hindsightai/agent-memory-benchmark/pull/112). |
| Agent Memory Benchmark LegalBench-RAG mini, opt-in batched implementation | All **714 fresh native ingestions / 776 queries** preserve guarded quality at **86.72520423%**. Observed mean retrieval **69.0 ms**; ingestion **22,907.3 ms**. No controlled comparison against earlier official-run latency. | [Complete original official artifact and independent review](../benchmarks/reports/round9-20261214/official-batched/official-analysis.md); [official CLI run 49304640228](https://github.com/Afloat16/AI-Memory-Book/actions/runs/49304640228); additive update to [existing PR #112](https://github.com/hindsightai/agent-memory-benchmark/pull/112). |
| ADEBench public Core diagnostic | Quick **37.9/55**, public2 **38.8/55**, each reproduced in three fresh stores. **129 PASS / 69 FAIL**, zero ERROR/SKIP over 198 scored checks. Each run also fails both unscored writeback checks. | [Submission PR #8](https://github.com/adecubed/adebench/pull/8) retains actual native adapter, complete public reports, interrupted cohort and separate recovery. This is public Core 55/100 coverage, a community diagnostic, and no accepted ranking. |
| MemOS LongMemEval-S retrieval, original 500 inputs, `k=20` | Existing three-run native result: **99.8% Hit**, **97.97% macro evidence recall**, **95.6% all-evidence recall**. This round does not change that measured system. | [Preserved submission](https://github.com/Afloat16/memos/blob/a6cfc585172da8eb6a1c2226826fa65814ed7c4c/benchmarks/leaderboard/ai-memory-book-longmemeval-s-retrieval.json); [submission PR #129](https://github.com/Markgatcha/memos/pull/129). |

The hybrid candidate passes the frozen overall non-regression rule in all
three trials. Its all-evidence result on the previously exposed conversations
2–9 nevertheless falls from **77.5595% to 77.4405%** on average. The candidate
adds a local semantic model and averages **876.51 ms** across the three
complete-trial median query latencies. The paired baseline latency was not
measured, so this comparison does not establish a speed ratio. Full public
LoCoMo and LegalBench-RAG results are historical regressions, not unseen tests.

ConvoMem now uses a dataset-specific configuration selected from six alternatives
fixed before a 105-question source-hash development split. Only context mixture
changes from 0.75 to 0.25; the five protected baseline positions, original models,
candidate collection and source budgets remain fixed. All 525 output prefixes
through rank five and all at-five metrics are observed unchanged across the
three full trials. The [previous unchanged transfer](../benchmarks/reports/round4-20261211/convomem/hybrid-transfer/README.md)
remains archived at 89.6641% / 87.9845% / 86.3049%; native remains 88.8889% /
87.3385% / 85.7881%. Against the prior hybrid, complete evidence improves on
14 questions and declines on one. Implicit-connection complete recall remains
50%, despite aggregate improvement.

Every question keeps its original corpus and a fresh isolated store, with cap
`min(10, max(0, N-1))`. All 138 empty-gold inputs and 24,696 original messages
remain in the execution records. The three full runs take 692.129 / 713.444 /
716.068 seconds; the last two run concurrently. No controlled speed improvement
is claimed. These are previously exposed public regression questions. The new
scores exceed the preserved published reference snapshot (90.9561% / 89.4057% /
87.8553%), which does not establish an accepted ranking. That reference lacks
historical text hashes for five data files, so complete historical source-byte
identity cannot be established.

A separately built runtime completes all 525 inputs in 707.145416 seconds and
matches every ordered output and all official quality fields against each
original trial. It keeps the original scientific freeze read-only and records
its actual new native/Python/package identity, including a different native
binary. It is not counted in the three-trial mean. This is observed parity on
the same host and public inputs; cross-host or unseen-input equivalence is not
established.

The current organizer-source check distinguishes LegalBench-RAG profiles.
The guarded provider and sections-v2 use neutral filenames, with no real
contract names in the searchable input. The official neutral/no-filenames
reference is **87.2241%**, still **0.4989 percentage points above** the guarded
result; a separate filenames profile is 94.9662%. These are different input
conditions. Official MemOS repository and website tables also disagree on the
LongMemEval-S all-evidence reference (96.4% versus 97.8%). The
[organizer checkpoint](../benchmarks/reports/round5-20261211/official-results-checkpoint.json)
records both values and the inspected sources; no official rank is inferred.

The guarded result has 17 per-question improvements, 15 regressions and 744
ties relative to v2. All four complete 194-question group means are
nondecreasing, but the historical509 PrivacyQA subgroup declines by 0.0690
percentage points. Complete marked-character coverage increases from 534 to
538 questions; positive overlap remains 703. These are exposed historical
regression questions, not a hidden holdout or answer-generation accuracy.
The hosted mean retrieval time is 90.2 ms and includes provider receipt
logging. Its original environment differs from previous runs, so no speed
ratio against old v2 is established. The new shared-ranking implementation
passed a separate complete 776-query source replay with exactly the same
per-query scores, spans and guard receipts. Its 12 synthetic timing groups
have 1.2356%–13.1206% lower p50, while three small-source p95 observations are
slower; with 18 samples per arm those p95 values are the observed maxima.
It remains opt-in and does not replace the submitted guarded score or imply
end-to-end acceleration. See the [complete hosted result](../benchmarks/reports/round8-20261214/shared-ranking/hosted-run-49200232525/timing-analysis/RESULTS.md)
and [independent artifact audit](../benchmarks/reports/round8-20261214/shared-ranking/hosted-run-49200232525/audit/audit.json).

Round9 additionally batches request-local SQLite Porter normalization while
retaining each protected occurrence and its original offset. In the same-host
1,440-call experiment against shared-ranking, all 12 groups improve p50 and
p95. Cold-dictionary p50 reductions are 31.16%–73.48%; warm-dictionary reductions
are 4.58%–14.84%. All 144 paired round medians improve, but eight of 720
repetition pairs are slower and one group maximum is 0.7899% higher. Every
observation is retained. With 60 samples per arm/group, p95 is the 57th sorted
observation. These authored-workload timings cover prepared-index allocation
and the complete occurrence guard, not full-product or official CLI speedup.
The [raw arithmetic audit](../benchmarks/reports/round9-20261214/batched-guard/hosted-analysis.md)
contains every group and slow pair. The separate full official CLI run passes
65 zero-skip native contracts and actual-store/source audits; all recorded
scores and full guards match the previous guarded implementation. It establishes
no new quality gain or hidden-set performance. Current-source CI now requires
all 52 upstream, seven shared and 13 batched contracts; skipped optional tests
can no longer masquerade as coverage of these implementations.

The LegalBench-RAG v3 packing experiment improved development scores but
regressed relative to v2 on the full corpus and was rejected. Earlier legal
results and the separate identity-provider result remain in the
[10 December report](../benchmarks/reports/amb-20261210/README.md). Identity
results from the AMB port must not be relabeled as a native PrecisionMemBench
leaderboard score.

This work adds executable evaluation and submission adapters. **It does not
establish an AML or LongMemEval-V2 ranking.** Local source-evidence coverage,
answer quality, and a leaderboard's accepted score are separate measurements.

The first campaign's measured results, failed attempts, checksums, and limits
are in [the December 2026 report](../benchmarks/reports/memory-leaderboards-20261208/README.md).
The core's default retrieval policy and existing v0.13 claims remain unchanged.

## Targets and official requirements

Formal LongMemEval-V2 submission requirements, AML's current admission status,
and four submission PRs were checked on **2026-12-14**; see the
[current entry checkpoint](../benchmarks/reports/round9-20261214/submission-status.json).
The [preceding checkpoint](../benchmarks/reports/round8-20261214/entry-checkpoint.json)
retains the earlier three-submission state.
The [earlier entry audit](../benchmarks/reports/round4-20261211/entry-audit/README.md)
retains pinned official sources, timing and retrieval limits.

| Target | Available route | What is still required for an accepted score |
|---|---|---|
| [AML](https://github.com/AML-memory/agent-memory-leaderboard) | Participant-hosted Add/Search API; [adapter guide](aml.md) | An open admission window, public deployment, approved Eval Key, official Smoke/Full and review. Cycle 2 closed formal evaluations on 2026-11-04 and published results on 2026-11-19. |
| [LongMemEval-V2](https://github.com/xiaowu0162/LongMemEval-V2) | Official Memory adapter and runner shim; [guide](longmemeval-v2.md) | Complete web and enterprise runs at the same tier, the required reader/judge, official package validation, form submission and review. |
| [LongMemEval cleaned-S](https://github.com/xiaowu0162/LongMemEval) | Pinned 500-question retrieval diagnostic and reader export | Real reader answers and the author's official judge. An author-run v1 submission board was not confirmed. |
| [LoCoMo-10](https://github.com/snap-research/locomo) | Pinned 1,986-question retrieval diagnostic and reader export | Real reader answers and the author's category-specific scorer. Third-party LLM-judge accuracy is a different protocol from the author's token F1. |

AML controls answering and grading; the participant returns evidence only.
Its [API guide](https://agentmemoryleaderboard.ai/api-guide) requires exact user
isolation, synchronous durable Add, stable request identities, ranked Search,
and compliance with model restrictions. The Academic division prescribes
`text-embedding-v4` embeddings and `gpt-4o-mini` LLM components. The official
FAQ directs other open-weight models to Industry, which also permits
noncommercial/open-source projects. The existing adapter is lexical, while
the newer MiniLM hybrid does not meet the Academic embedding prescription.
Model-free Academic admission remains to be confirmed. No reopened cycle was
found in current official announcements; the adapter's source/API tests are
not AML Smoke.

LongMemEval-V2's [submission instructions](https://github.com/xiaowu0162/LongMemEval-V2/blob/main/leaderboard/README.md)
require a `qwen3.5-9b` reader and `gpt-5.2` judge, complete results from both
domains, and an official package. Ranking uses accuracy and query latency
through LAFS, so accuracy alone is insufficient. The adapter explicitly reports
its text-only limitation; screenshot memory has not been implemented.

## Reproduce the public retrieval diagnostics

Run commands from the repository root. The diagnostic requires no model keys.
Downloaded LoCoMo data is **CC BY-NC 4.0**; LongMemEval's repository/data card
uses **MIT**. See the upstream licenses; the project's MIT license does not
relicense third-party data. Downloads stay in the ignored `.artifacts` directory.

```bash
PYTHONPATH=src python -m benchmarks.public_memory_download --dataset all

# Frozen native baseline, development conversation split.
PYTHONPATH=src MEMORY_BOOK_TEXT_BACKEND=python python -m benchmarks.public_memory run \
  --dataset locomo --input .artifacts/public-memory/data/locomo10.json \
  --output .artifacts/reproduce-locomo-native --segmentation adaptive

# Same final 2,400-character budget and at most five returned pages.
PYTHONPATH=src MEMORY_BOOK_TEXT_BACKEND=python python -m benchmarks.public_memory run \
  --dataset locomo --input .artifacts/public-memory/data/locomo10.json \
  --output .artifacts/reproduce-locomo-complete-turn \
  --recall-function memory_book.evidence_pack:recall \
  --recall-options '{"candidate_limit":20,"page_prior":0.25}' \
  --label complete-turn-v2

# LongMemEval input is stored losslessly compressed; original bytes are hashed.
PYTHONPATH=src MEMORY_BOOK_TEXT_BACKEND=python python -m benchmarks.public_memory run \
  --dataset longmemeval \
  --input .artifacts/public-memory/data/longmemeval_s_cleaned.json.gz \
  --output .artifacts/reproduce-longmemeval-native
```

For an already frozen method, append `--split test --allow-test` and use a new
output directory. The flag only makes the operation explicit; it does not prove
independence. Preserve all runs used for method selection. Default cleanup
deletes reconstructible per-case databases after the traces have been scored;
`--keep-databases` is available for a local investigation.

The protocol fixes dataset revisions and original SHA-256, group IDs, query
IDs, original questions, three segmentation baselines, character budgets and
the evidence scorer. Gold answers never enter the index. Evidence annotations
are consulted only after retrieval. LongMemEval's physical session identifiers
are position-derived, and its project ID is neutral: `answer_` and `_abs`
labels must not appear in retrieval inputs or returned evidence headers.

The historical instance-based LongMemEval split has 11 answerable/abstention
families spanning development and test. [The pre-score strata](../benchmarks/longmemeval_family_strata.json)
separate the 389 test IDs with no development-family overlap from those 11
diagnostic IDs. All 500 remain part of the public benchmark; do not call all
400 original test IDs family-independent. LoCoMo's split uses entire
conversations: two development, eight test.

### Understand the metrics

- **Full source-unit recall:** all original characters of an annotated dialog
  or answer-bearing message survive in the actual returned context. This
  requires the whole source unit rather than only an answer-bearing phrase,
  and can be impossible for long messages under a small character budget.
- **Partial source-unit recall:** at least some non-whitespace original text
  from a required unit survives. A partial hit need not contain the answer.
- **All-full questions:** every required source unit is complete. Cases with
  no gold unit and unanswerable controls are reported separately.
- **Page-full recall:** the selected complete pages contain the source unit
  before excerpt packing. This diagnoses packing loss; it is not delivered
  evidence coverage.
- **Session recall:** a weak LongMemEval diagnostic; a hit elsewhere in an
  answer session is not sufficient answer evidence.

The scorer authenticates excerpts against the retained pages, maps absolute
page spans to original message coordinates, excludes speaker/role/caption
prefixes as gold evidence, and handles pages longer than one `read` call.
An unresolved annotation remains a miss. LoCoMo compound evidence strings
are parsed conservatively; scorer-v1 traces and scorer-v2 rescoring receipts
are retained separately.

## Experimental complete-turn packing

`memory_book.evidence_pack.recall` is an explicit relevance-mode alternative.
It over-retrieves through the existing MemoryBook index, checks source turns,
ranks them with candidate-local BM25 plus the native page-score prior, and
packs complete original spans. Citation headers and separators count toward
the same final character budget. It creates no generated facts or summaries.

If the highest-ranked page contains a split source turn, the implementation
keeps native recall. This prevents short but less relevant complete records
from erasing the strongest long-record evidence. It also falls back if no
complete turn fits. Source revisions are checked and re-read when a writer
changes the archive between candidate selection and source inspection.

This policy adds retrieval work and can reduce partial evidence recall. It
does not implement semantic embeddings, calibrated abstention, multi-hop
reasoning, or authoritative temporal resolution. A complete source turn need
not be the most useful answer evidence. Keep it opt-in until reader/judge
quality and latency have been validated in the intended workload.

## Run a real reader after provisioning the model

Configure the provider credential in an environment variable through your
normal secret manager. Do not place keys in commands, repository files or run
artifacts. Select a model and endpoint explicitly; this runner does not choose
or provision one. It uses the Chat Completions-compatible text interface.

```bash
PYTHONPATH=src python -m benchmarks.public_memory_qa \
  --dataset locomo \
  --retrieval .artifacts/reproduce-locomo-native/results.jsonl \
  --reference-data .artifacts/public-memory/data/locomo10.json \
  --output .artifacts/reproduce-locomo-reader \
  --model gpt-4o-mini-2024-07-18 \
  --max-api-calls 0 --allow-partial --dry-run
```

For an actual pilot, remove `--dry-run` and set a nonzero `--max-api-calls`.
The ceiling includes retries per invocation. `--base-url` accepts HTTPS or an
explicit local HTTP server; `--api-key-env` selects the configured credential.
Use the same model version, prompt, context budget and decoding settings for
both comparison arms. Inspect usage before allocating a full-run budget.

The example is a development-only diagnostic and therefore requires
`--allow-partial`. A final full-dataset file must contain every expected ID
exactly once. Concatenating development and test retrieval traces is permissible
only when they have identical frozen retrieval configurations; preserve the
two source hashes and validate the merged ID set. Without `--allow-partial`,
the reader checks against all official reference IDs and exact question dates.

The runner saves a configuration receipt, successful outputs, errors, usage,
and an in-flight marker before each potentially charged request. It refuses a
configuration change on resume and does not silently repeat uncertain calls.
Interrupted calls require provider reconciliation. Failed cases remain in the
denominator and block a complete prediction export; `--retry-errors` is explicit.

After all requested answers succeed:

- **LongMemEval:** `longmemeval-hypotheses.jsonl` contains the author's
  `question_id`/`hypothesis` format. Decompress the pinned reference input for
  the upstream evaluator, then call its `src/evaluation/evaluate_qa.py gpt-4o
  <hypotheses> <reference>`. The current official mapping uses
  `gpt-4o-2024-08-06`; record the upstream commit and keep every case.
- **LoCoMo:** `locomo-predictions.json` preserves the dataset structure with a
  `prediction` on each selected QA. Use the pinned author's
  `task_eval.evaluation.eval_question_answering(..., eval_key="prediction")`.
  Report its category-specific F1/abstention scores. Its fallback recall value
  when context is absent is not a measured retrieval score; use our separately
  authenticated evidence diagnostics instead.

These reader outputs are not AML responses, and the reader script is not the
LongMemEval-V2 evaluator. Use each leaderboard's own official pipeline.

## Remaining requirements

No model API credentials, paid inference allowance, public host, or AML Eval
Key were available in this execution environment. No official admission form
was submitted and no score was published to a leaderboard. The next official
step is to provision the fixed evaluation environment and budget, complete
reader/judge runs, audit the full records, and submit through the accepted
channel when that channel is open.
