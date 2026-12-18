# BEAM 10M with OmniMemEval

[BEAM-10M by Tavakoli et al.](https://huggingface.co/datasets/Mohammadta/BEAM-10M/tree/9b2096193fe74e2837e4713e483351e19817773c)
is licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
Use both original Parquet shards in split order. Keep the private queue,
dialogue, rubrics, predictions and credentials outside the repository.
The verification report contains counts, scores and hashes.
[OmniMemEval](https://github.com/MemTensor/OmniMemEval/tree/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7)
is by MemTensor, distributed under Apache 2.0.

## Settings and scope

The offline driver projects only the conversation ID, chat and probes from
the two checksum-pinned files. It processes ten conversations in turn,
with a new SQLite store per conversation. An initial, unscored check used
the default session boundaries. The measured queue uses the date boundaries
below. No model outputs or scores were used to choose these boundaries.

- The standard backend receives the first nonempty time anchor of a session.
  Some large sessions contain many distinct dates. Before calling the
  unmodified ingestion function, this driver flattens each large session in
  upstream order and splits it whenever a nonempty date changes. Undated
  turns follow the current date. An undated prefix stays with the first
  anchored block in its original session. This applies to the 244 leading
  turns documented by the harness for conversation 7. Their exact dates
  are unknown. No segments cross an original session boundary.
- The resulting 921 blocks contain all 208,696 messages once in source order.
  For each question the selector sees roles, text, session dates and the
  question. It receives no reference, rubric, category, turn labeling or
  future questions. The adapter reuses a local index only while the user and
  stored snapshot match. The cap is 200 blocks and 38,000 UTF-8 bytes of
  history. See the [selector notes](./SELECTOR.md).
- The upstream ingestion, search dispatch, question metadata and response
  formatter generate the private queue. A temporary local callback captures
  the standard answer prompt. It discards the placeholder response. Replay
  rejects placeholders and does not score partial coverage. There are 200
  prompts, 7,757,603 UTF-8 bytes in total, at most 38,982 each. Tokenizing
  only those text strings with o200k_base gives 1,967,540 tokens. This is a
  local estimate. Use actual provider usage when reporting context tokens.

## Offline preparation and independent check

Use a fresh Linux environment with Python 3.12, GCC, SQLite FTS5 and
absolute paths `BOOK` and `OMNI` for the product and adapter checkouts.
The latter needs the AI-Memory-Book client with `AIMEMORYBOOK_TEN` on top
of the pinned upstream revision. Use one writer per store.

```bash
set -eu
umask 077
unset OPENAI_API_KEY OPENROUTER_API_KEY
export LC_ALL=C.UTF-8 OPENBLAS_NUM_THREADS=1 MEMORY_BOOK_TEXT_BACKEND=native
export PYTHONPATH="$BOOK:$BOOK/src:$OMNI/scripts"
python -m pip install -r "$OMNI/requirements-dev.txt" duckdb==1.4.2 setuptools
(cd "$BOOK" && CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace)
python -m unittest benchmarks.omni_beam10.test_selector benchmarks.omni_beam10.test_dates
work="$(mktemp -d)"
cd "$work"
python -m benchmarks.omni_beam10.fetch input
python -m benchmarks.omni_beam10.prepare input wide
python -m benchmarks.omni_beam10.regenerate input check "$OMNI/scripts/utils/prompts.py"
diff -qr wide check
```

The second path reuses the source files and date splitter. It reconstructs
the histories, selector outputs and template rendering without
the upstream client. In an empty working directory the standalone
`python -m benchmarks.omni_beam10.regenerate` downloads the pinned public
inputs and extracts the template literals after verifying their hash.
The concatenated binary digests of the 200 retrieved histories hash to
`6e060acc891457e0cdea0226fb2b737c030a4a684cb9d2a1ae8b4ab043290cc2`.
The SHA-256 of the canonical jobs and judge template is
`bcb4c1795ff5c1266b39ee37f7b5836a95739ed56b5e3ecf92124fbe68621e03`.

## Grading saved responses

Model execution is separate. One complete run needs 200 answers and 419
judgments, including a single ordering judgment per event-ordering question.
The other questions use one judgment per rubric item. Given the complete
private response array at an absolute path `RESULTS`, run

```bash
python -m benchmarks.omni_beam10.replay wide "$RESULTS" audit.json
python -m benchmarks.omni_beam10.verify audit.json
```

Replay verifies the queue, prompts and upstream grader and metric sources.
The upstream functions receive the recorded judge outputs. The verifier
independently checks each question, the ordering scores, all ten dimensions
and the question-weighted aggregate. Arithmetic alone cannot establish the
provenance or correctness of provider judgments. An official listing
requires independent review.
