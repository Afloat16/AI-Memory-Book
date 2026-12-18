# BEAM 100K with the AI-Memory-Book archive reader

This is an evaluation on the public [BEAM split](https://huggingface.co/datasets/Mohammadta/BEAM/tree/3205395e897e7318c7b094ef4e6047b9b82dbb03/data).
[BEAM by Tavakoli et al.](https://github.com/mohammadtavakoli78/BEAM) uses
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
The system makes a private adaptation of the conversations by selecting,
grouping and occasionally excerpting messages. [OmniMemEval](https://github.com/MemTensor/OmniMemEval/tree/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7)
is copyright MemTensor, Apache-2.0. Keep conversations, prompts, references,
answers, verdict text, credentials and private keys out of public artifacts.

## What changed

The previous public result informed the design. The selector, reader
instructions and tests are listed in `freeze.sha256`. See `protocol.md`
for the plan. This is development on a known public split.

1. Ingest all sessions, using a separate temporary store per conversation.
   The adapter enables `AIMEMORYBOOK_ARCHIVE=1` and disables the other
   optional readers. Search returns at most 200 dated blocks for one user.
   The selector receives the question, speaker roles, messages and dates.
2. Keep the prior paired selector's complete messages from its 58,000-byte
   budget. Encode each message as a local one-based turn number, speaker
   and text so readers can distinguish omissions from adjacent events.
3. Spend up to three fifths of the remaining space on full user statements,
   boosting neighbors of highly ranked statements. Retrieve additional
   replies across sessions, retaining their prompting user when available.
   Longer additional replies can appear as contiguous assistant excerpts.
   Fill remaining gaps with complete user turns, then sort chronologically.
   The compact JSON array has a 70,000 UTF-8 byte limit.
4. Send the original OmniMemEval user message unchanged plus the uniform
   instructions in `reader.txt` through the Responses API. The reader
   uses `gpt-6.2-sol` with high reasoning effort and a 12,288-token
   output limit. Only the reader uses these instructions. The selector
   and reader have no access to task labels, gold answers, source
   annotations, source IDs, rubrics or earlier predictions.
5. Grade one answer per question with `gpt-4o-mini-2024-07-18`,
   temperature zero, one repetition. Preserve the upstream system and
   user prompts, 838 atomic verdicts and 40 event-ordering verdicts.
   The metric averages the atomic scores per question and uses event
   coverage and Kendall's tau-b for ordering. Each question contributes
   equally to the overall mean.

## Free checks

Use Bash on Linux, CPython 3.12, GCC, SQLite FTS5 and an active clean
virtual environment. Set `BOOK` to an absolute checkout path containing
this directory at `benchmarks/omni_beam`. Set `OMNI` to a disposable
checkout of [the client fork](https://github.com/Afloat16/OmniMemEval/tree/b8385a72132317c63a0a51c0b8c59fb0bfa6805c).
Apply the patch only to that base. Skip the patch command if the client
already supports `AIMEMORYBOOK_ARCHIVE`. These checks require no API key.

```bash
set -eu
umask 077
unset OPENAI_API_KEY OPENROUTER_API_KEY
export LC_ALL=C.UTF-8 OPENBLAS_NUM_THREADS=1 MEMORY_BOOK_TEXT_BACKEND=native
export PYTHONPATH="$BOOK:$BOOK/src:$OMNI/scripts"
CORE="$BOOK/benchmarks/omni_beam"
git -C "$OMNI" apply "$CORE/client.patch"
python -m pip install -r "$OMNI/requirements-dev.txt" duckdb==1.4.2 setuptools
(cd "$BOOK" && CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python -B setup.py build_ext --inplace)
(cd "$CORE" && sha256sum -c freeze.sha256)
python -B -m unittest benchmarks.omni_beam.test_paired benchmarks.omni_beam.test_archive
python -B -m pytest -q "$OMNI/scripts/tests/unit/test_aimemorybook_client.py"
work=$(mktemp -d)
cd "$work"
curl -fsSL https://huggingface.co/datasets/Mohammadta/BEAM/resolve/3205395e897e7318c7b094ef4e6047b9b82dbb03/data/100K-00000-of-00001.parquet -o raw.parquet
python -B -m benchmarks.omni_beam.prepare raw.parquet wide
mkdir alternate
(cd alternate && python -B -m benchmarks.omni_beam.regenerate ../raw.parquet "$OMNI/scripts/utils/prompts.py")
diff -qr wide alternate/wide
python -B -m benchmarks.omni_beam.coverage raw.parquet wide > coverage.json
cmp coverage.json "$CORE/coverage.json"
```

The first route runs upstream ingestion, question parsing, search dispatch,
entry construction and answer formatting, intercepting calls before inference.
The second route reconstructs the queue using just the dataset, the selector
and the upstream prompt literals. Both produced the same 402 files. The
400 reader messages occupy 28,193,704 UTF-8 bytes before instructions,
at most 70,902 bytes each. Input plus instructions totals an estimated
6,727,807 tokens with tiktoken 0.14.0 and `o200k_base`, excluding API
framing. Provider-reported usage may differ.

| SHA-256 input | Expected digest |
| --- | --- |
| Parquet file | `c0519be25907005ba873c927c50877471d550873039d96c041554d0075a78ace` |
| Concatenated binary history digests | `6d72cb3d6b890ef4c02b27c93d587f8e34bab2fe8a5cd5195435021ab1959786` |
| Ordered jobs and templates as compact, sorted-key JSON | `e94fa065efc9472d5793f68c61326178a8bc04eb28eff6fdb0c82525ac9ccb88` |
| Uniform instructions including final newline | `ff55d4cd73a4ae7a760896dda836417600d03f4b0770570b64b08bc11246df20` |
