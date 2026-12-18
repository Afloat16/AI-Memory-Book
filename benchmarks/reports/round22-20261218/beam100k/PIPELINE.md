# BEAM 100K through OmniMemEval

[BEAM by Tavakoli et al.](https://github.com/mohammadtavakoli78/BEAM) is
available under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
The private run reads the unmodified [100K Parquet split](https://huggingface.co/datasets/Mohammadta/BEAM/tree/3205395e897e7318c7b094ef4e6047b9b82dbb03/data)
and reformats selected prior messages as dated JSON. The public audit
contains scores, counters and digests. Keep prompts, raw dialogue,
rubrics, model responses and credentials out of the public record.
[OmniMemEval](https://github.com/MemTensor/OmniMemEval/tree/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7)
is copyright MemTensor and distributed under Apache-2.0.

## Free verification

If you have the anonymous per-question evaluation report, check the
arithmetic with Python 3.12 from this evidence directory. This needs no model,
private predictions, dataset or third-party packages.

```bash
python -B verify.py audit.json
```

The verifier recalculates the per-question scores, ordering correlations,
question-weighted mean, population standard deviation, ten dimension
means and call counts. It cannot establish whether model verdicts are
correct or authenticate the provider.

## Generate the offline inputs

Use Linux, CPython 3.12, GCC, SQLite FTS5 and a clean virtual environment.
BOOK points to this tree. OMNI points to an OmniMemEval checkout with the
AI-Memory-Book client supporting AIMEMORYBOOK_PAIRED. The adapter patch
is included in the linked checkout.
Set EVIDENCE to this absolute beam100k report path. Use a new private work directory. These commands make no model calls.

```bash
set -eu
umask 077
unset OPENAI_API_KEY OPENROUTER_API_KEY
export LC_ALL=C.UTF-8 OPENBLAS_NUM_THREADS=1 MEMORY_BOOK_TEXT_BACKEND=native
export PYTHONPATH="$BOOK:$BOOK/src:$OMNI/scripts"
python -m pip install -r "$OMNI/requirements-dev.txt" duckdb==1.4.2 setuptools
(cd "$BOOK" && CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace)
python -B "$EVIDENCE/test_paired.py"
work=$(mktemp -d)
cd "$work"
curl -fsSL https://huggingface.co/datasets/Mohammadta/BEAM/resolve/3205395e897e7318c7b094ef4e6047b9b82dbb03/data/100K-00000-of-00001.parquet -o raw.parquet
python -B -m benchmarks.omni_beam.prepare raw.parquet wide
mkdir alternate
(cd alternate && python -B -m benchmarks.omni_beam.regenerate)
diff -qr wide alternate/wide
```

Dataset SHA-256 is
`c0519be25907005ba873c927c50877471d550873039d96c041554d0075a78ace`.
The first path uses OmniMemEval's ingestion, question metadata, search
dispatch, entry builder and response formatter. It intercepts the
answer-stage call to save the exact message. The other path reads the
published template literals and reconstructs the inputs separately.
Both produced identical 400 reader messages, private job manifest and
judge template files. Together the messages use 23,404,077 UTF-8 bytes
with a maximum of 58,990 for one input. The SHA-256 of compact sorted
JSON containing the ordered jobs and judge templates is
`53748c194f7127a9a0ffe431d7ff6cf6b263a553b261c63f9ece74617e18fe4a`.

## Configuration and scoring

The client uses AIMEMORYBOOK_READER=0, AIMEMORYBOOK_DIALOGUE=0 and
AIMEMORYBOOK_PAIRED=1. Each of 20 conversations gets its own temporary
store. All 90 sessions are ingested. Each retrieval uses top_k 200 and
up to 58,000 compact JSON bytes from the user's archive. The selector
indexes exchanges, prioritizes user statements, and admits replies with
their antecedent user turn when present. Retrieval receives only the
question, speaker roles, source text and dates. It receives no ID,
difficulty, dimension, reference answers, source annotations or rubrics.
The paired variant was selected after a public source-coverage comparison.
This is a development result on a known public split.

The answer prompt is BEAM_ANSWER_PROMPT with the unchanged
CONTEXT_TEMPLATE. The private model stage should record exact answer
settings and costs separately. A single grading repetition calls
gpt-4o-mini-2024-07-18 at temperature zero. There are 838 rubric item
requests and 40 ordering requests. Requests keep the original system
message and either BEAM_RUBRIC_ITEM_JUDGE_PROMPT or
BEAM_EVENT_ORDERING_JUDGE_PROMPT. The official event-ordering score
includes both event coverage and Kendall's tau-b. Other questions use
the mean of their atomic scores. All 400 questions count equally.

To replay a completed run from the private work directory, supply a
decrypted JSON list ordered by question. Each element needs key,
answer, verdict (an array in judge call order), input, output,
judge_input and judge_output. The latter two counters sum all judge
calls for that question. The replay uses the upstream process_response,
grade_complete and calculate_scores and checks the expected judge
messages against the private manifest.

```bash
python -B -m benchmarks.omni_beam.replay wide /private/path/results.json audit.json
python -B "$EVIDENCE/verify.py" audit.json
PYTHONPATH="$BOOK/benchmarks/omni_beam" python -B "$EVIDENCE/verify_requests.py" /private/path/results.json
```
