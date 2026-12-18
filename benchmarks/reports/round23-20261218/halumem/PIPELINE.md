# HaluMem-Medium with dated updates

## What changes

The original dialogue, questions and references come from HaluMem.
The generation and evaluation templates come from [OmniMemEval](https://github.com/MemTensor/OmniMemEval/tree/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7).
The [adapter checkout](https://github.com/Afloat16/OmniMemEval/tree/b8385a72132317c63a0a51c0b8c59fb0bfa6805c)
has an existing HaluMem mode. The input for each question consists of the
upstream user message and separate, fixed [reader instructions](https://github.com/Afloat16/AI-Memory-Book/blob/6e7f84e2312eee83b6b3e501125c788daba38668/benchmarks/omni_halu/reader.txt)
via Responses. The alternative model and the extra instructions differ
from the recommended setup. No instructions are hidden in retrieved memory.

The [previous run](https://github.com/Afloat16/AI-Memory-Book/tree/445a7f0ea13d4648b69684acfe0a73ab688d1f43/benchmarks/reports/round22-20261218/halumem)
scored 2,840/3,467 with a 14,600-byte retrieval cap. Weak results on
dynamic changes prompted an additional public-data retrieval experiment.
This round keeps that work separate and evaluates a new selector, reader
and prompt. Comparisons do not isolate one of these variables. The public
corpus informed development and was also used for scoring.

1. A private SQLite archive contains one user's messages and session dates.
   Search receives the question and that user's history. No evidence fields,
   memory points, categories, reference answers or model judgments enter
   retrieval. The [first pass](https://github.com/Afloat16/AI-Memory-Book/blob/6e7f84e2312eee83b6b3e501125c788daba38668/benchmarks/omni_halu/selector.py) budgets 14,600 UTF-8 bytes in
   the previous representation and keeps original turn coordinates.
2. The [additional pass](https://github.com/Afloat16/AI-Memory-Book/blob/6e7f84e2312eee83b6b3e501125c788daba38668/benchmarks/omni_halu/continuation.py) prioritizes matching user reports
   with correction language, links infrequent terms across reports and
   distributes its first additions over distinct sessions. It retains the
   full first selection before adding intact user turns. No previous
   prediction is reused.
3. Sessions are sorted by date, with original message order inside each
   session. Each line is a compact JSON array containing the date followed
   by pairs of speaker code and unchanged body. U means user and A means
   assistant. The new cap is 24,600 UTF-8 bytes, including separators,
   before the question and instructions. The harness requests 200 session
   groups. Session gaps remain possible.
4. A temporary local callback captures the standard user message from
   hm_responses.process_qa. Its placeholder text is discarded. A second
   implementation rebuilds the messages directly from the original archive,
   using the same selector and independently rendering the pinned templates.
   Both must agree before the inference stage.

## Data and coverage

Use the original [HaluMem-Medium release by IAAR-Shanghai](https://huggingface.co/datasets/IAAR-Shanghai/HaluMem/tree/cb04336aa1b732d4b24f5186c552456b4099806e)
under [CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/)
for noncommercial evaluation. The source file SHA-256 is
`486fbc130a5c8781a2af27ffa508a1d7855245137aa449c193ac4d29c45634e7`.
Keep the archive, derived excerpts, predictions, model credentials and
references private. The original split has 20 users, 1,387 sessions,
60,146 messages and 3,467 questions. Each repeated prompt occurrence
retains a separate index, answer and judgment. No answer-key corrections.

A separate post-freeze check compares retrieved text to the source and
measures session presence for 2,596 questions with unambiguous source
sessions. A hit requires at least one user turn from each of the annotated
sessions. A retained session may lack the decisive fact. This diagnostic
does not predict the QA score. The remaining questions stay in QA.

## Prepare and verify locally

Use a fresh Linux environment with CPython 3.12, SQLite FTS5, GCC and
OpenSSL. Set BOOK and OMNI to the absolute checkout paths. Use the
[product revision](https://github.com/Afloat16/AI-Memory-Book/tree/6e7f84e2312eee83b6b3e501125c788daba38668/benchmarks/omni_halu/) documented in the [run report](README.md) and the adapter revision
linked above. Prepare retrieval without credentials.

```bash
set -eu
umask 077
unset OPENAI_API_KEY OPENROUTER_API_KEY
python -m pip install setuptools==80.9.0 pandas==2.3.3 pydantic==2.14.4 \
  numpy==2.3.5 openpyxl==3.1.5 rich==15.0.0 python-dotenv==1.2.4 \
  tiktoken==0.14.0 openai==3.73.0 requests==2.34.2 pyyaml==6.0.5 \
  tqdm==4.70.2 pytest==9.2.0
export TASK="$BOOK/benchmarks/omni_halu"
export WORK="$(mktemp -d)"
cd "$WORK"
(cd "$BOOK" && CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python -B setup.py build_ext --inplace)
export PYTHONPATH="$BOOK:$BOOK/src:$OMNI/scripts"
export PYTHONHASHSEED=0 LC_ALL=C.UTF-8 OPENBLAS_NUM_THREADS=1
export MEMORY_BOOK_TEXT_BACKEND=native HALU_WORKERS=3
(cd "$OMNI/scripts" && sha256sum -c "$TASK/upstream.sha256")
python -B -m unittest benchmarks.omni_halu.test_selector benchmarks.omni_halu.test_pipeline
python -B -m benchmarks.omni_halu.prepare input halu
python -B -m benchmarks.omni_halu.regenerate input replica "$OMNI/scripts/utils/prompts.py"
diff -qr halu replica
python -B -m benchmarks.omni_halu.coverage input halu "$OMNI/scripts/utils/prompts.py"
python -B -m benchmarks.omni_halu.profile_queue halu
```

The prepare script sets AIMEMORYBOOK_HALU to 1 and the direct reader,
paired, dialogue and BEAM 10M switches to 0. Downloading the checksum-bound
corpus and the tokenizer files may require network access. The token
profile estimates o200k_base counts before API framing. Use provider
usage for the measured input count.

To reproduce the [error breakdown](outcomes.json) after rebuilding the
queue, set REPORT to the absolute path of this report directory in the
checkout containing the published audit. The following command uses
only the rebuilt queue, public inputs and audit.

```bash
cd "$WORK"
python -B "$REPORT/outcomes.py" input halu "$OMNI/scripts/utils/prompts.py" "$REPORT/audit.json"
```

## Replay

Inference is a separate, potentially billable step. The [run report](README.md) gives
the task revision, model settings, request limits, transport and result
digests. From the private work directory with the original halu directory
and a decrypted result array named `results.json`, run the following offline.
Use a fresh output path for `audit.json`. The public report omits the
private array, which is required for replaying individual verdicts.

```bash
unset OPENAI_API_KEY OPENROUTER_API_KEY
cd "$WORK"
python -B "$TASK/verify_requests.py" results.json
python -B -m benchmarks.omni_halu.replay halu results.json audit.json
python -B "$TASK/verify.py" audit.json
```

The request check rebuilds each request hash including the fixed reader
instructions. Replay uses the original hm_grader and JSON label parser
from verified source files without optional NLP model downloads. It
runs the upstream metric and independently checks correct counts by
category and overall. A single judgment per question contributes to the
mean of all 3,467 binary decisions. The last command accepts a public
audit without raw predictions or third-party packages. These checks
establish consistency. Independent verification of model quality would
require a separate evaluation.
