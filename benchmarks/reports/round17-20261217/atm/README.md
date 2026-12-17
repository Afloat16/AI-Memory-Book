# ATM-Bench retrieval development, 2026-12-17

| Split | Queries | Ranker | Recall@1 | Recall@5 | Recall@10 | Any@10 | All@10 |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| Main | 1,013 | DocumentIndex | 46.08% | 69.15% | 75.67% | 799 | 731 |
| Main | 1,013 | Reranked | 47.48% | 70.12% | 76.52% | 805 | 744 |
| Hard | 31 | DocumentIndex | 5.03% | 19.11% | 27.03% | 17 | 3 |
| Hard | 31 | Reranked | 6.75% | 19.76% | 28.64% | 18 | 3 |

These are author-run public development results. No answers, QA score,
official placement or index timing. Hard gained one any-evidence hit.
Hard Recall@gt fell from 21.60% to 20.09%. Only three Hard questions had all their sources in the top ten.

## Method and limits

AI-Memory-Book 0.14.0.dev1 at e9ca57e487b7ecc48259d8c47ab9a44c9a00e1a8,
CPython 3.12, native text backend, in-memory SQLite. The package ranker
is unchanged. The added client reranks 100 candidates using adjacent
ASCII word pairs, distinct query terms among the first 55 words and
the frequency of a document's date in the initial ten. The weights
are 0.08, 0.08 and 0.03. Repeated dates can promote unrelated sources.
These features favor English and the input field order.

**Benchmark-tuned.** Both public splits informed selection. Fourteen
configurations including the control were compared over rarity, pairs,
lead and date frequency. We preferred improved Main Recall@10 while
keeping Hard All@10 at least at its prior count and improving Hard
Recall@10. Results may be optimistic. Hard has very few examples.

Only formatted text and questions enter the retrieval process. Neither
labels nor source IDs enter the index. Both builds must agree byte for
byte. The baseline ordered digests reproduce round 15. The [official
scorer](https://github.com/JingbiaoMei/ATM-Bench/blob/ef4e5dff1a47ec71213a06e359f02753defa8fb1/memqa/utils/evaluator/evaluate_retrieval/comprehensive_eval.py)
and per-question recomputation agree. No model or paid inference is used.

## Reproduce from this checkout

Use Python 3.12 with SQLite FTS5, setuptools, Git and GCC. Review the
[ATM-Bench release](https://huggingface.co/datasets/Jingbiao/ATM-Bench/tree/78e826dc07e97466b2f54443831ef9a83ab8b27c)
and its CC BY-NC 4.0 terms. Credit to Jingbiao Mei et al., According to Me,
2026. The prior round 13 loader verifies all five original files, including
the publisher's image and video descriptions, OCR, and emails.

```sh
git clone https://github.com/JingbiaoMei/ATM-Bench.git ../ATM-Bench
git -C ../ATM-Bench checkout ef4e5dff1a47ec71213a06e359f02753defa8fb1
CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace
export PYTHONPATH="$PWD/src:$PWD" MEMORY_BOOK_TEXT_BACKEND=native
p=benchmarks/reports/round17-20261217/atm
python -B "$p/replay.py" ../ATM-Bench --export top10.jsonl > fresh.json
cmp fresh.json "$p/results.json"
```

For offline replay add `--cache DIRECTORY` holding the five unmodified
files named image, video, email, main and hard. Omit --export to avoid
creating a local source-ID file. Only aggregates are published.
