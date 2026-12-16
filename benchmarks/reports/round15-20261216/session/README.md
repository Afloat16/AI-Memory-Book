# Distinct stems in session retrieval

This is an exposed public-set diagnostic for the optional session ranker.
The published [MemOS submission](https://github.com/Markgatcha/memos/pull/129)
and its frozen sources are unchanged. No score here represents an official
entry.

## Why change the input

The historical ranker deduplicates surface tokens, while both FTS5 indexes
apply `porter unicode61`. A query containing “friend friends parcels” can
therefore give the same friend-only document two votes and a parcel-only
document one. With the opt-in transform, both get one. The exact first spelling
is retained for each ordered stem sequence. Distinct stems in one document
remain distinct. The transform uses a separate in-memory FTS5 table and
rolls back every request. Batch callers can share its schema on one thread.

```python
from benchmarks.stem_session_retrieval import StemSessionMemory, query_stemmer

with query_stemmer() as normalize:
    memory = StemSessionMemory(sessions, dates, stemmer=normalize)
    try:
        features = memory.features(question)
    finally:
        memory.close()
```

The optional subclass forwards only normalized lexical queries to the
unchanged ranker. Ordinary retrieval and the native path are unchanged.
Repeated forms can reflect meaningful emphasis, and unrelated concepts can
share a stem. Use the paired results below when choosing a policy.

## Reproduction

From a clean checkout with Python 3.12, a C compiler, setuptools and SQLite
FTS5, set REPORT to this directory's absolute path. Download the [original
LongMemEval-S dataset](https://huggingface.co/datasets/xiaowu0162/longmemeval/blob/2ec2a557f339b6c0369619b1ed5793734cc87533/longmemeval_s)
and set DATA to its path. [replay.py](replay.py) accepts the original gzip
or its decoded contents. It checks the decompressed byte count and SHA-256.

```sh
CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace
export PYTHONPATH="$PWD:$PWD/src"
for mode in python native; do
  MEMORY_BOOK_TEXT_BACKEND=$mode python -B -m unittest discover -s tests -p test_stem_session_retrieval.py
done
export MEMORY_BOOK_TEXT_BACKEND=native
python -B "$REPORT/replay.py" "$DATA" > actual.json
```

For an accelerated check, download the [frozen original top-20
lists](https://github.com/Afloat16/memos/blob/d3912fd6196e42157b0f36a51a897d841d2c40ed/benchmarks/leaderboard/artifacts/ai-memory-book-longmemeval-s/full-1.jsonl.gz)
and run the same command with `--reference /path/to/full-1.jsonl.gz`.
The script checks the file hash and every question identifier and label set,
then uses the historical rankings on the 466 unchanged queries. On all 34
changed queries it runs both arms from scratch and requires every control
ranking to match its frozen counterpart.

Only messages, dates and the query enter retrieval. Both rankers use the
same fresh store per measured question and fixed weights 0.25 session, 0.35
message window, 0.20 user and 0.20 BM25. External session IDs are mapped
after ranking and deduplicated in order before truncation. The local
evaluator computes any-hit and complete-set query counts, mean per-query
evidence recall and mean reciprocal rank. Its ordered digest hashes one
compact JSON array per question, followed by a newline. Timings, transcripts
and per-question IDs are excluded from the report.

## Findings

[paired.json](paired.json) records the accelerated check on SQLite 3.55.0
with the native backend. We checked all 500 questions. Each of the 34
normalized queries changed its ordered top-20 list. All 34 freshly generated
control lists exactly matched the pinned historical rankings. The 466
untouched queries use the checked historical file. The source is the
[original protocol](https://github.com/Afloat16/memos/blob/d3912fd6196e42157b0f36a51a897d841d2c40ed/benchmarks/leaderboard/artifacts/ai-memory-book-longmemeval-s/freeze.json).
This local comparison does not run the official leaderboard validator.

A separate full replay recomputed **both arms on all 500 examples** without
the historical file. It used a fresh scratch schema per query. Its aggregate
JSON matched the accelerated run byte for byte, including both ordered
top-20 digests. We also checked that reusing the empty scratch schema
produced identical text for every query.

| Measure | Historical spelling weights | One vote per Porter stem |
| --- | ---: | ---: |
| Hit@1 | 448/500 | 447/500 |
| Hit@5 | 490/500 | 490/500 |
| Hit@10 | 495/500 | 495/500 |
| Hit@20 | 498/500 | 498/500 |
| Complete evidence@20 | 483/500 | 483/500 |
| Mean evidence recall@20 | 98.2667% | 98.2667% |
| MRR@20 | 93.1669% | 93.0669% |

The normalization removes duplicate votes as intended, but it moved one
first hit from rank one to rank two and improved no first-hit positions.
Retain the original submitted weights. The distinct-stem mode is an
experiment for applications that want inflection-invariant weighting.
This comparison uses known public data and cannot establish performance on
fresh hidden examples.
