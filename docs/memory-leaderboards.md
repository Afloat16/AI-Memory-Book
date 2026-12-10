# External memory evaluations and leaderboard preparation

The [10 December 2026 retrieval report](../benchmarks/reports/amb-20261210/README.md)
contains the two complete runs submitted to [Agent Memory Benchmark #112](https://github.com/hindsightai/agent-memory-benchmark/pull/112),
all three comparisons and instructions for reproducing the scores.
The submission awaits upstream review.

This work adds executable evaluation and submission adapters. **It does not
establish an AML or LongMemEval-V2 ranking.** Local source-evidence coverage,
answer quality, and a leaderboard's accepted score are separate measurements.

The first campaign's measured results, failed attempts, checksums, and limits
are in [the December 2026 report](../benchmarks/reports/memory-leaderboards-20261208/README.md).
The core's default retrieval policy and existing v0.13 claims remain unchanged.

## Targets and official requirements

Verified on 2026-12-08; recheck the official links before submission.

| Target | Available route | What is still required for an accepted score |
|---|---|---|
| [AML](https://github.com/AML-memory/agent-memory-leaderboard) | Participant-hosted Add/Search API; [adapter guide](aml.md) | An open admission window, public deployment, approved Eval Key, official Smoke/Full and review. Cycle 2 closed formal evaluations on 2026-11-04 and published results on 2026-11-19. |
| [LongMemEval-V2](https://github.com/xiaowu0162/LongMemEval-V2) | Official Memory adapter and runner shim; [guide](longmemeval-v2.md) | Complete web and enterprise runs at the same tier, the required reader/judge, official package validation, form submission and review. |
| [LongMemEval cleaned-S](https://github.com/xiaowu0162/LongMemEval) | Pinned 500-question retrieval diagnostic and reader export | Real reader answers and the author's official judge. An author-run v1 submission board was not confirmed. |
| [LoCoMo-10](https://github.com/snap-research/locomo) | Pinned 1,986-question retrieval diagnostic and reader export | Real reader answers and the author's category-specific scorer. Third-party LLM-judge accuracy is a different protocol from the author's token F1. |

AML controls answering and grading; the participant returns evidence only.
Its [API guide](https://agentmemoryleaderboard.ai/api-guide) requires exact user
isolation, synchronous durable Add, stable request identities, ranked Search,
and compliance with model restrictions. Open-source embeddings must use
`text-embedding-v4`, and LLM components `gpt-4o-mini`; the current adapter is
lexical and does not call either. Model-free eligibility must be checked against
the current admission rules. The adapter's source/API tests are not AML Smoke.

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
