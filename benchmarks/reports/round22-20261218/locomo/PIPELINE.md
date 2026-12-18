# Shared-dialogue reproduction for OmniMemEval

## Scope and use

This path is for non-commercial research on [LoCoMo](https://github.com/snap-research/locomo)
by Adyasha Maharana, Dong-Ho Lee, Sergey Tulyakov, Mohit Bansal, Francesco
Barbieri and Yuwei Fang. The authors provide the data under
[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).
The source file is unmodified. The adapter selects and reformats dated
speaker excerpts with the supplied image captions. The evaluation excludes
adversarial questions as specified by [OmniMemEval](https://github.com/MemTensor/OmniMemEval/blob/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7/docs/user_memory/benchmark_results/locomo.md).
OmniMemEval is copyright 2026 MemTensor, distributed under Apache-2.0.

Keep the dataset, working directory, prompts, private judge manifest, raw
answers, raw grades and private keys out of source control and public logs.
Use a new private directory for each reproduction. Only the model stage
would send selected text to a provider. The commands below rebuild and
verify the queue and support offline scoring. They never call a model API.

## Run the upstream pipeline locally

Use Linux, CPython 3.12, GCC, SQLite FTS5 and a new virtual environment.
Set BOOK to the absolute path of this project checkout. Set OMNI to an
OmniMemEval checkout based on ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7
including the AI-Memory-Book adapter with AIMEMORYBOOK_DIALOGUE support.
The required code digests are in the accompanying retrieval audit.

```bash
set -eu
umask 077
unset OPENAI_API_KEY OPENROUTER_API_KEY
export LC_ALL=C.UTF-8 OPENBLAS_NUM_THREADS=1 MEMORY_BOOK_TEXT_BACKEND=native
export PYTHONPATH="$BOOK:$BOOK/src:$OMNI/scripts"
python -m pip install setuptools==80.9.0 pandas==2.2.3 numpy==2.3.5 \
  python-dotenv==1.2.2 rich==15.0.0 pydantic==2.13.4 tiktoken==0.14.0 \
  openai==3.73.0 requests==2.34.2 pyyaml==6.0.3 tqdm==4.70.2
cd "$BOOK"
CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python -B setup.py build_ext --inplace
python -B -m unittest benchmarks.omni_locomo.test_dialogue
work=$(mktemp -d)
cd "$work"
curl -fsSL https://raw.githubusercontent.com/snap-research/locomo/3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376/data/locomo10.json -o locomo10.json
python -B -m benchmarks.omni_locomo.prepare locomo10.json wide
python -B -m benchmarks.omni_locomo.prepare_transport locomo10.json wide
python -B -m benchmarks.omni_locomo.audit locomo10.json wide > coverage.json
```

The driver calls the upstream ingestion function once per session, uses the
registered local client through shared-conversation search and routes each
question through the upstream response function. A local capture transport
stores the exact single user message. Its placeholder is discarded.
AIMEMORYBOOK_READER is 0 and AIMEMORYBOOK_DIALOGUE is 1. The writer has no
model. Each conversation has its own store identifier. Each question gets
an in-memory session index of that conversation. The retrieval call uses
top_k 2000. Session count is limited by the source data.

Only speaker, text, optional source image caption and time enter memory.
Category 5 is excluded by the upstream helper. Only the question is passed
to search. The first 20,000 bytes prioritize whole turns by stemmed term
rarity and neighboring relevance. Remaining space up to 45,000 bytes favors
nearby speaker exchanges and recurring topical vocabulary. Dated excerpts
preserve speaker prefixes and whole messages. An ellipsis indicates omitted
intervening turns. The shared-context routine trims edge whitespace and
deduplicates identical speaker blocks. The complete reader input, including
the official template, may use at most 48,000 UTF-8 bytes.

All 1,540 rows are preserved in conversation order. The 1,529 distinct
message digests include repeated questions with identical histories.
No row is deduplicated or selected by quality. The separate judge manifest
contains reference answers and must remain private. Its compact sorted
JSON digest together with the judge template is
`4a4b417031094a761b5181656bae6af18bd4acfc65b37dc2608d09dfc855f1d0`.

## Independent queue verification

The isolated runner avoids extra Python packages after building the native
extension. It reads only SHA-pinned source data and literal template strings.
The compact path was verified against the local upstream pipeline with
byte-identical comparison of all 1,540 prompts and both manifest files.

```bash
mkdir "$work/check"
cd "$work/check"
PYTHONPATH="$BOOK:$BOOK/src" python -B -m benchmarks.omni_locomo.regenerate
cmp wide/private_jobs.json ../wide/private_jobs.json
cmp wide/template.json ../wide/template.json
diff -qr wide/prompts ../wide/prompts
```

## Offline scoring

Use the private decrypted response archive from the model run. The answer
transport sends each captured text as the input to the Responses API.
The chosen reader, reasoning setting, token limits and actual usage belong
in the model-run report. The reader differs from the recommended
gpt-4.1-mini-2025-04-14 deployment. The judge uses one gpt-4o-mini-2024-07-18
verdict per question at temperature zero. The judge checks receive each
original question, reference and generated answer. The archived verdicts
are replayed through the checksum-pinned locomo_grader, extract_label_json
and LLMGrade definitions. The original locomo_metric.calculate_scores
aggregates them. The driver checks all four categories and the overall
score against the original counts. Denominators are 282 multi-hop, 321
temporal, 96 open-domain and 841 single-hop. The output audit contains
hashes, positions, categories, usage counts and correctness flags.

```bash
cd "$work"
python -B -m benchmarks.omni_locomo.replay wide "$PRIVATE_RESULTS" audit.json
```

The evidence audit compares the dated speaker line including any caption
to each original cited turn, after the reader queue has been sealed.
Question-level all/any coverage uses the full 1,540-item denominator.
Unknown references count as misses. Same-date identical lines are ambiguous.
This diagnostic cannot establish a QA score, model cost or leaderboard rank.
