# LongMemEval-V2 adapter

This adapter feeds **AI-Memory-Book retrieval** into the benchmark authors'
reader, scorer, and submission tools. It does not generate answers, implement a
replacement judge, or claim a leaderboard score. No full model evaluation or
leaderboard submission has been completed by adding this adapter.

The implementation was checked against the official repository at commit
`2cc8c540bdb87fe6761629b585e727e1c4704520` on 2026-12-08:

- [Official code and setup](https://github.com/xiaowu0162/LongMemEval-V2/tree/2cc8c540bdb87fe6761629b585e727e1c4704520)
- [Memory API](https://github.com/xiaowu0162/LongMemEval-V2/blob/2cc8c540bdb87fe6761629b585e727e1c4704520/memory_modules/memory.py)
- [Trajectory schemas](https://github.com/xiaowu0162/LongMemEval-V2/blob/2cc8c540bdb87fe6761629b585e727e1c4704520/memory_modules/trajectory_store.py)
- [Official runner](https://github.com/xiaowu0162/LongMemEval-V2/blob/2cc8c540bdb87fe6761629b585e727e1c4704520/evaluation/run_eval.py)
- [Submission protocol](https://github.com/xiaowu0162/LongMemEval-V2/blob/2cc8c540bdb87fe6761629b585e727e1c4704520/leaderboard/README.md)
- [Public leaderboard](https://xiaowu0162.github.io/longmemeval-v2/)

## What is indexed

The released format is `id`, `goal`, `start_url`, optional `outcome`, and an
ordered `states` list. Each state has `url`, `action`, `thought` (or `thoughts`),
`accessibility_tree` (or `text`), `screenshot`, and optional `step` or
`state_index`. The upstream legacy `content` / `metadata.original_goal` /
`observation.text` format is also supported. Synthetic text-only fixtures may
omit screenshots.

One source session stores the trajectory overview; each state becomes another
session in the same trajectory chapter. This keeps very long trajectories
within the core's per-session limit while preserving the original state index,
step, URL, observation, action, and agent thoughts. The core's own page
segmentation and lexical retrieval are used. Invalid types, unsupported source
sizes, duplicate trajectory IDs, and partial writes fail visibly.

An allowlist excludes QA gold answers, evidence IDs, `has_answer`, question
types, arbitrary top-level fields, and arbitrary nested metadata. A trajectory's
own `outcome` is retained as original history, as it is in upstream baselines.
The adapter never reads the benchmark questions/answers file: the official
runner alone handles that file. `query()` receives only the question text and
optional image path. The official random query invocation ID is not used for
retrieval.

Each backend instance receives a fresh temporary SQLite database. There is no
cross-haystack cache, default user archive, shared index path, or answer cache.
Each operation opens its own SQLite connection and closes it, including when
the official shared-haystack evaluator calls from different threads. This
connection cost is included in memory-query latency. Source session timestamps
use a neutral storage value of 1970-01-01 because the public trajectory schema
does not provide dates; retrieval uses `temporal="relevance"`, so those storage
timestamps do not fabricate a chronological ranking. Actual steps remain in
the original state order and text.

## Retrieval packing

The `memory_params` field `packing` defaults to `"native"`, which preserves the
ordinary `MemoryBook.recall` path. Existing configurations without that field
also resolve to `native`.

Set `"packing": "complete_turn"` explicitly to use the experimental
`memory_book.evidence_pack.recall` implementation (`complete-turn-v2`). It uses
the same project, final character budget, result-page limit, disabled cache,
and `temporal="relevance"` setting. The frozen implementation's candidate-page
limit defaults to 20 and is raised to the configured result limit when that
limit exceeds 20. It packs complete original source turns and can fall back to
native recall when the highest-ranked source turn is split across pages or no
complete turn fits. The adapter does not change that implementation or expose
additional ranking parameters.

`memory_post_query_metadata` records the selected `packing` and the returned
`packing_diagnostics`, including fallback details when present. The official
save/load path preserves this setting and rejects a requested packing mode
that differs from the saved configuration; rebuild into a new output directory
to change it. Older saved configurations without the field mean `native`.

This is an **experimental option, not a LongMemEval-V2 measured improvement**.
The offline tests establish source fidelity and integration behavior only.
No packing mode has a completed official reader/judge run or an accepted
leaderboard result from this work. Freeze and disclose the chosen mode before
evaluation, and use separate configuration files and output directories for
comparisons under the same evaluator settings.

## Images: explicit limitation

The default `image_policy="reject"` fails if an inserted trajectory contains a
screenshot or a query contains an image. To evaluate the text retrieval
baseline on the complete benchmark, explicitly select
`image_policy="text_only"`:

- Accessibility-tree text is indexed without OCR or vision embeddings.
- Screenshot paths are counted; screenshots are not opened, indexed, or returned.
- A query image is not used to retrieve evidence. The **official harness still
  gives the original query image to its reader**, unchanged.
- The adapter emits a warning, and `memory_post_query_metadata` records the
  policy, omitted screenshot count, image-query presence, and source references.

This is a **text-only memory method with the official multimodal reader**. It is
not a multimodal memory implementation. State that limitation in the system
description and do not remove image-bearing questions to inflate the headline
score. Run upstream data validation: this adapter does not verify screenshot
files that its explicit text-only policy does not consume.

## Setup

Use an isolated environment following upstream's setup instructions (Python
3.11 and an appropriate PyTorch build for the chosen machine). The official
memory registry imports other baseline modules, so its full Python dependencies
are needed even when this lexical adapter itself only uses the standard library.
Do not install the optional GPU stack merely to run this project's offline unit
tests.

From the AI-Memory-Book repository root, pin the evaluator and install this
project into that evaluation environment:

```bash
export AIME_ROOT="$(pwd)"
export LME_ROOT="$AIME_ROOT/../LongMemEval-V2"
git clone https://github.com/xiaowu0162/LongMemEval-V2.git "$LME_ROOT"
git -C "$LME_ROOT" checkout 2cc8c540bdb87fe6761629b585e727e1c4704520
python -m pip install -e "$AIME_ROOT"
export PYTHONPATH="$AIME_ROOT:$AIME_ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
export LME_DATA_ROOT="$LME_ROOT/data/longmemeval-v2"
python "$LME_ROOT/data/download_data.py" --data-root "$LME_DATA_ROOT"
python "$LME_ROOT/data/prepare_data.py" --data-root "$LME_DATA_ROOT" --mode symlink
python "$LME_ROOT/data/validate_data.py" --data-root "$LME_DATA_ROOT" --tier small
```

The data download can be large; use a machine with capacity for the chosen
tier and screenshot archives. The adapter does not download models or datasets
on import. A running OpenAI-compatible Qwen3.5-9B reader endpoint and a valid
`OPENAI_API_KEY` for the official judge are required for actual scoring. Set
credentials in the execution environment rather than committing them or
passing them as command-line arguments. The shim defaults the reader to
`READER_API_KEY` so a separate reader host never receives the judge key by
default. Leave it unset for a local server that accepts an empty credential.
Keep the judge on its own endpoint and avoid global `OPENAI_BASE_URL` overrides.

Create the retrieval configuration:

```bash
python - <<'PY'
import json, os
from pathlib import Path
path = Path(os.environ["AIME_ROOT"]) / "runs/lme-v2-text-only.json"
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps({
    "budget_chars": 24000,
    "limit": 20,
    "segmentation": "adaptive",
    "max_page_chars": 1600,
    "min_page_chars": 400,
    "packing": "native",
    "image_policy": "text_only"
}, indent=2) + "\n", encoding="utf-8")
PY
export READER_BASE_URL="http://localhost:8023/v1"
```

Replace that local endpoint with the actual reader server. The character budget
is the adapter's retrieved-text bound; the official reader applies its own token
bound. Neither number is an observed cost or quality result.

For the experimental option, create a separate configuration with
`"packing": "complete_turn"`, pass that file to `--memory-params`, and choose
new output directories. Do not reuse the native run's snapshots or results.

The separate opt-in value `"packing": "complete_turn_fast"` uses
`memory_book.evidence_pack_fast.recall` (`complete-turn-v2-equivalent-v3`). It
keeps the frozen v2 retrieval policy and context, with an optimized execution
path. It does not add multimodal support or establish a new accuracy result.
The chosen mode is recorded in memory parameters and query metadata; snapshots
from a different packing mode must not be reused. Measure its latency in a new
run under the official protocol before making a frontier claim.

## Run both domains with the official evaluator

```bash
for LME_DOMAIN in web enterprise; do
  python -m benchmarks.longmemeval_v2 \
    --upstream "$LME_ROOT" \
    --memory-params "$AIME_ROOT/runs/lme-v2-text-only.json" -- \
    --data-root "$LME_DATA_ROOT" \
    --domain "$LME_DOMAIN" \
    --tier small \
    --output-dir "$AIME_ROOT/runs/ai_memory_book_${LME_DOMAIN}_small" \
    --reader-model Qwen/Qwen3.5-9B \
    --reader-base-url "$READER_BASE_URL" \
    --reader-api-key-env READER_API_KEY \
    --evaluator-model gpt-5.2 \
    --evaluator-reasoning-effort medium \
    --prompt-build-max-workers 1
done
```

Everything after `--` is parsed by upstream `evaluation.run_eval`. Omit
`--method`. The shim registers `ai_memory_book`, isolates the default reader
credential and calls the official runner. It neither edits upstream files nor
changes reader prompts, model defaults, scoring, token limits, latency timing,
or output schemas. The official defaults include reader temperature 0.6,
top-p 0.95, top-k 20, thinking enabled, 20,000 completion tokens, a 200,000-token
memory context ceiling, and reader concurrency 16. Preserve and disclose these
values for comparisons. The shim rejects non-empty output directories to avoid
mixing previous and current runs.

For a plumbing pilot, use a separate output directory and append `--limit 2`.
That is a pilot only and must not be packaged as a full leaderboard result.
Do not tune on final evaluation answers. Develop retrieval changes on independent
synthetic/development data, freeze the revision and configuration, then evaluate.
Archive the AI-Memory-Book commit, upstream commit, dataset checksums, parameters,
complete question IDs, failures, per-question logs, and actual model/token costs.

## Build the official submission package

Only after both **full**, successfully scored runs exist, use the official tools.
The package validator checks against runtime inputs; independently confirm that
those inputs are the entire selected tier/domain, not a `--limit` pilot.

```bash
cd "$LME_ROOT"
python leaderboard/build_submission_step_1_single_operating_point.py \
  "$AIME_ROOT/runs/ai_memory_book_web_small" \
  "$AIME_ROOT/runs/ai_memory_book_enterprise_small" \
  ai_memory_book_small text small --method ai_memory_book
```

Write `SYSTEM_DESCRIPTION.md` describing the exact runtime commit, these text-only
limitations, parameters, compute environment, costs, and measured result. To
include this adapter and its actual engine in the single allowed code artifact,
create a Git archive from the **committed revision that was evaluated**:

```bash
git -C "$AIME_ROOT" archive --format=tar.gz \
  --output="$AIME_ROOT/runs/ai-memory-book-source.tar.gz" HEAD
python leaderboard/build_submission_step_2_build_package.py \
  ai_memory_book_small \
  "$AIME_ROOT/runs/SYSTEM_DESCRIPTION.md" \
  "$AIME_ROOT/runs/ai-memory-book-source.tar.gz" \
  leaderboard/submissions/ai_memory_book_small/operating_points/text
```

The source archive must include the committed adapter and engine; an archive
created before committing the evaluated changes is not a reproducible artifact.
Additional retrieval budgets can become operating points only after complete
matching runs with the same question IDs, haystack, tier, models, and method.
The official score is **LAFS gain**, an accuracy/latency frontier measure. Highest
answer accuracy alone does not imply first place. Submit the completed package
through the [authors' form](https://forms.gle/rxUpiuRKDERqpqSi9), as specified by
the submission guide. A local score or a generated package does not mean the
authors have accepted an entry. Do not submit leaderboard entries as issues.

## Offline and upstream contract checks

```bash
python -m unittest tests.test_longmemeval_v2 -v
LONGMEMEVAL_V2_ROOT="$LME_ROOT" \
  python -m unittest tests.test_longmemeval_v2 -v
```

The default tests use actual `MemoryBook` operations and synthetic data to check
cross-haystack isolation, label exclusion, source fidelity, character budgets,
concurrent queries, modality errors, failed-write isolation, and snapshot
integrity. A real complete-turn query also checks the final character budget
and matches returned source spans to complete original turns. Configuration
checks reject packing-mode changes when loading a snapshot. The optional test
executes the pinned upstream `Memory`, registry,
trajectory parser, and `run_eval` code. In an isolated subprocess it stubs unused
baseline imports and captures the final harness call to avoid API/model work.
This verifies registry inheritance and argument forwarding, **not** a full
official model run, reader tokenization, judge behavior, or an achieved score.

## Offline checks on the December 18 release snapshot

The opt-in `"packing": "state_trace"` keeps native ranking, page text, and
source spans. It replaces opaque session headers with the original trajectory
ID, state index and step. For each state it can show the recorded action once,
on the first selected page for that state. This action belongs to the state
in the release. Its position does not imply a recommended next action.
Actions come from the validated state field in a separate table inside the
private SQLite snapshot. Text on a web page cannot set this field. If the
remaining budget cannot hold a complete action it is omitted. If the new
headers would displace any excerpt, the original context is retained.
`packing_diagnostics` records the fallback and which states received actions.
Rebuild snapshots when changing packing. The default remains `native`.

### Public trajectory probe

The [release](https://huggingface.co/datasets/xiaowu0162/longmemeval-v2/tree/f152293e235517d504809563c833d7190b8c713b)
contains a 1,195,604,539-byte trajectory file. The probe uses all complete Small
records in its first and last 12,000,000 bytes, four trajectories in total.
For each state with a recorded action, the probe removes leading UI node IDs,
finds lines of at least three words absent from the preceding observation,
and queries the first 24 words of these changes. It skips empty and duplicate
cues within each domain. It never reads benchmark questions or answers.

With the same 24,000-character cap and limit of 20 pages, both modes returned
identical ordered page IDs and source spans on every probe.

| Domain | States | Probes | Target state retrieved | Target retrieved and action visible, native | Same test, state_trace |
| --- | ---: | ---: | ---: | ---: | ---: |
| Web | 10 | 6 | 6 | 4 | 6 |
| Enterprise | 151 | 56 | 53 | 10 | 53 |
| Total | 161 | 62 | 59 | 14 | 59 |

Visibility means the exact recorded action string appeared anywhere in the
context. A repeated action can count even if it appears with another state.
The cues reuse source language, the sample is small and positional, and the
three missed states remain missed. These are development probes. They establish
neither reader accuracy nor a leaderboard result. No reader, judge, screenshots,
or paid APIs were used. [Aggregate output](longmemeval-v2-pilot.json) includes
the source digests.

From the project root, fetch only the two bounded byte ranges and manifest
into a fresh directory.

```bash
base=https://huggingface.co/datasets/xiaowu0162/longmemeval-v2/resolve/f152293e235517d504809563c833d7190b8c713b
mkdir -p runs/v2-check/haystacks
curl -fsSL --range 0-11999999 --max-filesize 12000000 \
  "$base/trajectories.jsonl" -o runs/v2-check/head.bin
curl -fsSL --range 1183604539-1195604538 --max-filesize 12000000 \
  "$base/trajectories.jsonl" -o runs/v2-check/tail.bin
curl -fsSL "$base/haystacks/lme_v2_small.json" -o runs/v2-check/haystacks/lme_v2_small.json
python -m benchmarks.longmemeval_v2_pilot runs/v2-check/head.bin \
  runs/v2-check/tail.bin runs/v2-check/haystacks/lme_v2_small.json
```

### Full coverage and the published target

The release has 240 Web and 211 Enterprise questions, including 29 query
images. Across the 451 questions, 128 abstention and 28 gotcha specs use
the LLM evaluator. Small has one shared ordered set of 100 trajectories per
domain. Medium has 236 distinct Web orders of 387–500 trajectories and 211
Enterprise orders of 500. The following checks pin SHA-256 values for the
questions and manifests and require only the standard library and upstream
source.

```bash
curl -fsSL "$base/questions.jsonl" -o runs/v2-check/questions.jsonl
curl -fsSL "$base/haystacks/lme_v2_medium.json" -o runs/v2-check/haystacks/lme_v2_medium.json
python -m benchmarks.longmemeval_v2_check --upstream "$LME_ROOT" \
  --data-root runs/v2-check --tier small --target-gain 2.8231
python -m benchmarks.longmemeval_v2_check --upstream "$LME_ROOT" \
  --data-root runs/v2-check --tier medium
```

The [public feed](https://xiaowu0162.github.io/longmemeval-v2/static/data/leaderboard.json)
on 2026-12-18 lists three Small submissions, including the organizers' entry,
and zero Medium submissions. This excludes four references and two baselines.
The displayed Small leader is AgentRunbook-C v2 Online at +2.8231. Using
the official `compute_lafs.py` and a **hypothetical single point**, strictly
beating this gain requires 251 correct answers out of 451 at one second of
average memory-query latency, 256 at two seconds or 268 at five seconds.
These are conditional thresholds. No result for this method has been scored.

Before Step 1, run the following from this project's root, on the machine with
the original data paths and both scored runs.

```bash
python -m benchmarks.longmemeval_v2_check --upstream "$LME_ROOT" \
  --data-root "$LME_DATA_ROOT" --tier small \
  --web "$AIME_ROOT/runs/ai_memory_book_web_small" \
  --enterprise "$AIME_ROOT/runs/ai_memory_book_enterprise_small"
```

This additionally checks the trajectory file digest, complete runtime questions
and resolved image paths, ordered haystacks including per-question logs, and
matching adapter settings. It calls upstream run validation and computes
the local single-point gain. This check supplements upstream data validation
and both official packaging steps. The paired-run path still needs a real
scored pair to verify end to end.
