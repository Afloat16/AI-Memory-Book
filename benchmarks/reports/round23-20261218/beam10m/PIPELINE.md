# BEAM 10M through OmniMemEval

## Scope

The [BEAM-10M dataset by Tavakoli et al.](https://huggingface.co/datasets/Mohammadta/BEAM-10M/tree/9b2096193fe74e2837e4713e483351e19817773c)
is licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
Use both Parquet shards in physical split order and verify their size and
SHA-256. The [OmniMemEval harness](https://github.com/MemTensor/OmniMemEval/tree/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7)
is distributed by MemTensor under Apache 2.0. This experiment uses its
[AI-Memory-Book adapter](https://github.com/Afloat16/OmniMemEval/tree/b8385a72132317c63a0a51c0b8c59fb0bfa6805c).
Keep dialogue, question prompts, coordinates, rubrics, model outputs and
credentials outside the source tree.

The measured split has ten conversations and 200 questions. Each conversation
gets a fresh store. Before upstream ingestion, split each original session at
changes in the nonempty time anchor. Subsequent undated turns stay with the
current block. Any undated prefix inherits that session's first date. This
includes 244 leading messages in conversation 7 whose dates are uncertain.
The resulting 921 blocks preserve all 208,696 messages once in source order.
Dates describe conversations and can differ from the dates of events.

Only roles, text, session dates and the current question reach the [selector](https://github.com/Afloat16/AI-Memory-Book/blob/b022caefe6962454b7d752210537256a7212168d/benchmarks/omni_beam10/SELECTOR.md).
It can return up to 200 blocks and 104,000 UTF-8 history bytes. The upstream
client, search dispatcher, question builder and answer formatter run with a
capture callback in place of the answer service. The callback's placeholder
is discarded. The question and formatted user prompt are unchanged. Grading
metadata stays in a separate private job table. The reader uses the
additional [instructions](https://github.com/Afloat16/AI-Memory-Book/blob/b022caefe6962454b7d752210537256a7212168d/benchmarks/omni_beam10/reader.txt) verbatim, including the final newline,
as the Responses API `instructions` field. This is a custom reader configuration.
The instructions and model settings are outside the queue hash.

## Reconstruct the inputs

Start with a fresh environment and two source checkouts. Set `BOOK` to
the absolute path of [AI-Memory-Book](https://github.com/Afloat16/AI-Memory-Book/tree/b022caefe6962454b7d752210537256a7212168d)
and `OMNI` to the absolute path of the adapter linked above. The report
tree is separate. Download packages and the public shards during setup.
The checks after fetching the data run locally without model credentials.
Use Linux with SQLite FTS5. The local build used Python 3.12.16 and SQLite
3.55.0. Use the checksums below to detect differences on another platform.

```bash
set -eu
test "$(git -C "$BOOK" rev-parse HEAD)" = b022caefe6962454b7d752210537256a7212168d
test "$(git -C "$OMNI" rev-parse HEAD)" = b8385a72132317c63a0a51c0b8c59fb0bfa6805c
umask 077
unset OPENAI_API_KEY OPENROUTER_API_KEY
export LC_ALL=C.UTF-8 OPENBLAS_NUM_THREADS=1 MEMORY_BOOK_TEXT_BACKEND=native
export PYTHONPATH="$BOOK:$BOOK/src:$OMNI/scripts"
export AIMEMORYBOOK_TEN=1 AIMEMORYBOOK_READER=0 AIMEMORYBOOK_PAIRED=0
export AIMEMORYBOOK_HALU=0 AIMEMORYBOOK_DIALOGUE=0
python -m pip install -r "$OMNI/requirements-dev.txt" duckdb==1.4.2 setuptools==80.9.0
(cd "$BOOK" && CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python -B setup.py build_ext --inplace)
(cd "$BOOK/benchmarks/omni_beam10" && sha256sum -c freeze.sha256)
work="$(mktemp -d)"
cd "$work"
python -B -m unittest benchmarks.omni_beam10.test_selector \
  benchmarks.omni_beam10.test_dates benchmarks.omni_beam10.test_compact
python -B -m benchmarks.omni_beam10.fetch input
python -B -m benchmarks.omni_beam10.prepare input wide
python -B -m benchmarks.omni_beam10.regenerate input check "$OMNI/scripts/utils/prompts.py"
diff -qr wide check
```

The second path shares the dataset reader, date splitter and selector. It
reconstructs messages and renders the upstream templates independently of
the adapter. With no arguments, `regenerate` in a new directory fetches
the pinned inputs and the hash-checked template source directly. The
queue digest covers canonical JSON of the ordered job array and judge
template. Each job includes its exact user prompt SHA-256.

| Input | SHA-256 |
| --- | --- |
| Concatenated binary digests of 200 histories | `131908bc4ef2531746882454242d409387d2b96f80554a588ddbdea7507ffbd8` |
| Job array and judge template | `105b41b7940129a39857f21b78b6cc287027b4b3a130c5d7f1d4637d90d2f7f0` |
| Custom reader instructions | `d74a37659eb92f7f4f9c19dafb0bdcb6d77197be2d217f42e8c6bc47931d29fb` |

## Retrieval diagnostics

The [manifest](https://github.com/Afloat16/AI-Memory-Book/blob/b022caefe6962454b7d752210537256a7212168d/benchmarks/omni_beam10/freeze.sha256) fixes the selector and reader before collecting
public-source retention. A single pass records three stages of that selector,
including the 38k and 98k history digests for historical comparison. Every
earlier row must retain its text window, speaker and original position. A
separate process looks up the public source annotations after retrieval.

```bash
python -B -m benchmarks.omni_beam10.measure input > measured.json
cmp measured.json "$BOOK/benchmarks/omni_beam10/measured.json"
python -B -m benchmarks.omni_beam10.evaluate_sources \
  input baseline.jsonl extended.jsonl > comparison.json
cmp comparison.json "$BOOK/benchmarks/omni_beam10/comparison.json"
```

[Position coverage](comparison.json) counts each referenced message ID once
per question. Of 200 questions, 175 have usable annotations. The 20 abstention
questions, four missing labels and one placeholder remain in the QA evaluation.
Excerpts can miss the relevant span even when a position is present. These
counts measure retrieval coverage only. They cannot establish a QA score or
an organizer-confirmed rank.

## Grading saved outputs

For a public arithmetic check, use the [report commands](README.md#verification).
The replay below requires a complete response array from a model run. The
published audit omits raw answers and verdicts. Independent evaluators can
inspect the [request builders](https://github.com/Afloat16/AI-Memory-Book/blob/b022caefe6962454b7d752210537256a7212168d/benchmarks/omni_beam10/paid.py) to reproduce the reader and judge
settings. A fresh model run may yield different text and scores. Use local
output storage under the evaluator’s control and keep credentials separate
from reconstruction and replay.

One full run requires 200 answers and 419 judgments. The answer configuration
uses `gpt-6.2-sol`, high reasoning and a 12,288-token output cap. The
`gpt-4o-mini-2024-07-18` judge runs at temperature zero. It receives the
upstream prompts, one per ordering question and one per individual rubric
item otherwise. Given a complete private response array at `RESULTS` and the
matching transport code, run these offline checks from the parent of `wide`.

```bash
python -B "$BOOK/benchmarks/omni_beam10/verify_requests.py" "$RESULTS"
python -B -m benchmarks.omni_beam10.replay wide "$RESULTS" audit.json
python -B -m benchmarks.omni_beam10.verify audit.json
```

The first check recomputes request hashes. Replay requires a complete split,
rejects placeholder answers, checks pinned upstream code and sends the saved
verdicts to the original evaluator and metric. The final script independently
recomputes item means, coverage-weighted Kendall scores, dimension means
and the overall question-weighted score. Arithmetic alone cannot authenticate
the provider responses. A public result needs organizer review.
