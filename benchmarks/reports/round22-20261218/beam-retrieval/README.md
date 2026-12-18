# BEAM 100K source coverage • 18 December 2026

This local comparison uses [BEAM](https://github.com/mohammadtavakoli78/BEAM)
by Tavakoli et al. and the [OmniMemEval adapter](https://github.com/Afloat16/OmniMemEval/tree/5b63b06416232e50b93c07e34193681d1ea90945).
The scored unit here is exact source-turn retention. OmniMemEval's
[public table](https://github.com/MemTensor/OmniMemEval/blob/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7/docs/user_memory/benchmark_results/beam.md)
measures generated answers using a nugget rubric. No reader, judge or
paid service ran in this audit.

## Results

All 400 questions from 20 conversations and 90 sessions completed on both
paths. Of these, 40 abstention questions lacked a source field and five
other questions had empty source lists. The remaining 355 questions
support a direct comparison. See the [full breakdown](audit.json).

| Public retrieval diagnostic | Thread | Paired |
| --- | ---: | ---: |
| All marked turns retained | 245/355 (69.01%) | 289/355 (81.41%) |
| At least one marked turn retained | 336/355 (94.65%) | 345/355 (97.18%) |
| Individual marked turns retained | 743/1,094 (67.92%) | 858/1,094 (78.43%) |
| Total compact JSON bytes | 23,108,931 | 23,080,556 |

The paired selector gained full coverage on 50 questions and lost it on
six. The net change was 44/355, or 12.39 percentage points. On event
ordering the count rose from 7/40 to 37/40. Contradiction resolution
and information extraction lost one each. Summarization remains weak at
3/36 after 0/36. Ten of 5,732 source records duplicate a date, role
and text tuple. The audit compares multiplicities and cannot distinguish
two identical occurrences with different IDs.

A full model run at one repetition would require 400 answer calls and
878 nominal judge calls before retries, including one per event-ordering
question and one per rubric item on other questions. No such calls
were made. This candidate has no evaluated nugget score.

## Method

We inspected the public release schema, conversation sizes, role counts
and source annotations, including their shape and coverage, before fixing
the two implementations and audit in [freeze.sha256](freeze.sha256).
The candidate is a development experiment on public data. Both methods
use the same SQLite engine, 58,000-byte compact JSON limit and top_k 200.
The thread method indexes full sessions. The paired method indexes
individual user-led exchanges and gives prior user statements priority
regardless of question wording. Replies retain their preceding prompt.

The [script](audit.py) reads the HF Parquet rows with DuckDB, calls the
OmniMemEval BEAM ingestion routine and runs the registered search dispatch
twice per question. Only the second call substitutes the paired context
builder for the thread builder. Each method receives only the question,
ordered role and text records and session dates. The local evaluator
compares returned date, role, text and multiplicity against the source
IDs after both retrievals. Empty or missing source lists are excluded
from source coverage, while all 400 questions count toward bytes.

## Reproduction

Prepare clean checkouts named `book` at
[405299b9](https://github.com/Afloat16/AI-Memory-Book/tree/405299b978c5a01f7e6eb62ad494e5d9472fb59c)
and `omni` at the adapter commit above.
Download [the 100K Parquet file](https://huggingface.co/datasets/Mohammadta/BEAM/resolve/3205395e897e7318c7b094ef4e6047b9b82dbb03/data/100K-00000-of-00001.parquet)
as `raw.parquet`. The dataset uses [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
Copy this report directory as `beam` beside both checkouts. Use Linux
with CPython 3.12, SQLite FTS5 and GCC.

```bash
set -eu
sha256sum -c beam/sources.sha256
(cd beam && sha256sum -c freeze.sha256)
python -m pip install -r omni/requirements-dev.txt duckdb==1.4.2 setuptools
(cd book && CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace)
export PYTHONPATH="$PWD/book:$PWD/book/src:$PWD/omni/scripts"
export MEMORY_BOOK_TEXT_BACKEND=native LC_ALL=C.UTF-8
python -B -m unittest discover -s beam -p test_paired.py
python -B beam/audit.py raw.parquet > reproduced.json
cmp beam/audit.json reproduced.json
```
