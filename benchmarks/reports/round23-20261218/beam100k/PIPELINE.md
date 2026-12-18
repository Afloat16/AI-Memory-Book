# BEAM 100K with the AI-Memory-Book archive reader

This is an evaluation on the public [BEAM split](https://huggingface.co/datasets/Mohammadta/BEAM/tree/3205395e897e7318c7b094ef4e6047b9b82dbb03/data).
[BEAM by Tavakoli et al.](https://github.com/mohammadtavakoli78/BEAM) uses
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
The system makes a private adaptation of the conversations by selecting,
grouping and occasionally excerpting messages. [OmniMemEval](https://github.com/MemTensor/OmniMemEval/tree/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7)
is copyright MemTensor, Apache-2.0. Keep conversations, prompts, references,
answers, verdict text, credentials and private keys out of public artifacts.

## Run history

The first two jobs used the [frozen retrieval and reader code](https://github.com/Afloat16/AI-Memory-Book/tree/330c5012c8a697ad5aefdd704cc77dd5c419deeb/benchmarks/omni_beam).
The [OmniMemEval client](https://github.com/Afloat16/OmniMemEval/tree/1fb8b20fe5815d84dd733657d189924d354cd155)
includes the archive option. The developer chose a custom answer model and
additional reader instructions. The judge, judge prompts and metric are
the original OmniMemEval versions.

- The [initial job](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50248415785/job/154977600335)
  started with 15 concurrent readers. Each pending request reserved a
  conservative upper bound until the service reported usage. The guard
  stopped dispatch before the next reservation would exceed its limit.
  The job retained 377 valid answers and the usage ledger. Grading had
  not started.
- The [continuation job](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50249699562/job/154981809421)
  used [the resume transport](https://github.com/Afloat16/AI-Memory-Book/tree/57993dde6a2638de604377ce4d30a477716ac585/benchmarks/omni_beam).
  It verified the saved array by SHA-256, checked every index and input
  key, and reconstructed each existing reader request to check its hash.
  It carried forward the entire ledger, kept all 377 answers and requested
  only the 23 missing answers with three workers. Once all 400 answers
  were fixed, the judge used eight workers. Rate limiting interrupted
  this stage after 819 responses. It saved complete lists for 374
  questions (807 judgments). Twelve partial judgments were metered
  but lost before their respective lists had been completed.
- The [last job](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50251841758/job/154988844080)
  used the [single-worker judge](https://github.com/Afloat16/AI-Memory-Book/blob/dae1a186a5cbb55117abca9077cbe79e6d29448d/benchmarks/omni_beam/remaining.py)
  was configured to process the 71 requests for the 26 incomplete lists. Its input
  is bound to the complete set of missing requests, including those
  12 lost judgments. No completed question was regraded and no reader
  request was sent in this step. The service returned HTTP 429 throughout this recovery job. It produced no new judgment. Neither the retention criterion nor
  the evaluation depends on the interim scores.

To reconstruct the combined receipt from the two private grading
checkpoints, run the following from the directory containing the rebuilt
wide/ queue, using the first checkout on PYTHONPATH. The standard library
[merge script](complete.py) checks all 400 answer digests, every retained
judgment request and the exact order of the missing requests. It also
checks the SHA-256 of the complete reader array and the partially
graded checkpoint before filling any missing list.

```bash
PYTHONPATH="$BOOK/benchmarks/omni_beam" python -B "$REPORT/complete.py" \
  "$PRIVATE/graded.json" "$PRIVATE/adjudications.json" "$PRIVATE/combined.json"
```

Here BOOK is the first frozen checkout, REPORT is this report directory
and PRIVATE contains the two private checkpoints. These steps apply only after all missing judgments are available.
For this interim checkpoint run `python -B verify_partial.py` in the report directory.

## What changed

The previous public result informed the design. The selector, reader
instructions and tests are listed in `freeze.sha256`. See `protocol.md`
for the plan. This is development on a known public split.

1. Ingest all 90 sessions from 20 conversations, using a separate temporary store per conversation.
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
   [instructions](https://github.com/Afloat16/AI-Memory-Book/blob/330c5012c8a697ad5aefdd704cc77dd5c419deeb/benchmarks/omni_beam/reader.txt) in the Responses API `instructions` field. The reader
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

For the public score checks alone see [verification](README.md#verification).
For input reconstruction start in this report directory. Use Bash on Linux,
CPython 3.12, GCC, SQLite FTS5 and a clean virtual environment. Set
`BOOK` and `OMNI` to absolute paths of the two clean source checkouts
pinned below. The client already includes `AIMEMORYBOOK_ARCHIVE`.
The commands need no API key.

```bash
set -eu
umask 077
REPORT=$(pwd -P)
test "$(git -C "$BOOK" rev-parse HEAD)" = 330c5012c8a697ad5aefdd704cc77dd5c419deeb
test "$(git -C "$OMNI" rev-parse HEAD)" = 1fb8b20fe5815d84dd733657d189924d354cd155
unset OPENAI_API_KEY OPENROUTER_API_KEY
export LC_ALL=C.UTF-8 OPENBLAS_NUM_THREADS=1 MEMORY_BOOK_TEXT_BACKEND=native
export PYTHONPATH="$BOOK:$BOOK/src:$OMNI/scripts"
CORE="$BOOK/benchmarks/omni_beam"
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
cmp coverage.json "$REPORT/coverage.json"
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

## Source retention on the public split

`coverage.py` compares the new inputs with the previous paired selector,
verifying both history streams by digest. It checks multiplicity and exact
date, role and text. Excerpts receive no credit. Source IDs are deduplicated
within a question and used only in this diagnostic after retrieval.
Forty-five questions lack usable source annotations. They still count in
the 400-question evaluation.

| Measure | Paired | Archive |
| --- | ---: | ---: |
| Complete turns across 400 reader histories | 55,453 | 56,703 |
| Additional assistant excerpts | 0 | 4,888 |
| History bytes as emitted, excluding outer JSON array brackets | 23,079,756 | 27,869,383 |
| Complete annotated sources out of 1,094 | 858 | 863 |
| Questions with any complete source out of 355 | 345 | 345 |
| Questions with all sources complete out of 355 | 289 | 292 |

All previously selected complete turns survive. Full coverage improves by
one question each for contradiction resolution, ordering and knowledge
updates. Summarization remains a weakness with only 3 of 36 questions
retaining all annotated messages. The context grew by 20.75%. Retrieval
counts alone cannot establish the reader's score or an official rank.

## Independent full model run

Start a fresh 400-question run with the original transport at
`330c5012c8a697ad5aefdd704cc77dd5c419deeb`. The continuation code expects
a specific private checkpoint and cannot start an independent evaluation.
Use a local copy and limit the worker pool to three readers and eight
judges. This reduces outstanding reservations and leaves the requests,
scoring and limits unchanged. A fresh model run can produce different
answers and scores. The public audit supports arithmetic checks without
repeating inference.

Review the stage ceilings in `paid.py` before a separately authorized
model run. Only the isolated transport needs an OpenAI key. In the private work directory above, make a fresh certificate for
this run. Never reuse a public checkout's certificate for your results.

```bash
cp "$CORE/paid.py" "$CORE/reader.txt" .
python -B - <<'PYTHON'
from hashlib import sha256
from pathlib import Path
path = Path("paid.py")
if sha256(path.read_bytes()).hexdigest() != "051f75c120cfb3347f9f417b8b780a34901d7d27d0e8d80d3f6b37aca180d95f":
    raise ValueError("use the pinned full-run transport")
text = path.read_text()
old = "max_workers=concurrency"
if text.count(old) != 1:
    raise ValueError("unexpected worker configuration")
path.write_text(text.replace(old, "max_workers=min(concurrency, 3 if function is read else 8)"))
PYTHON
openssl req -x509 -newkey rsa:3072 -nodes -days 1 -subj /CN=local-beam \
  -keyout private.key -out receipt.crt
(
  set +x
  read -rs -p 'OpenAI key for the authorized run ' key
  OPENAI_API_KEY="$key" python -ISB paid.py
)
```

## Replay saved responses after full recovery

Run these checks after the transport finishes. The request verifier
reconstructs every reader and judge payload from the private files and
checks its digest. The replay verifies upstream file hashes and matches
the actual question, answer and judge messages in order. It runs
`process_response`, `grade_complete` and `calculate_scores`, retaining any
upstream parse failures in the reported aggregate.

```bash
openssl cms -decrypt -binary -inform DER -inkey private.key -in results.cms -out results.json
python -B "$CORE/verify_requests.py" results.json
python -B -m benchmarks.omni_beam.replay wide results.json audit.json
python -B "$CORE/verify.py" audit.json
```

The final command alone can also check a published anonymous audit with
the Python standard library. It recomputes the individual question scores,
dimension means, overall mean, population standard deviations, token sums
and call counts. It cannot authenticate model provenance or determine
whether each judgment was correct.
