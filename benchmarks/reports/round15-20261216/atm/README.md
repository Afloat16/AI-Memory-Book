# ATM-Bench public evidence retrieval

DocumentIndex improved mean Recall@10 over the calendar reranker by
1.0670 percentage points on Main and 3.4456 points on Hard. These are
local development results on the released questions. We generated no
answers, computed no primary QS, and obtained no leaderboard rank.

| Split | Method | Recall@1 | Recall@5 | Recall@10 | Any@10 | All@10 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Main (1,013) | BookSearch | 44.0064% | 67.7404% | 74.0320% | 786 | 712 |
| Main | Calendar | 44.5246% | 67.5282% | 74.5996% | 792 | 718 |
| Main | DocumentIndex | 46.0778% | 69.1472% | 75.6666% | 799 | 731 |
| Hard (31) | BookSearch | 4.0630% | 18.0568% | 23.5815% | 16 | 2 |
| Hard | Calendar | 4.0630% | 18.0568% | 23.5815% | 16 | 2 |
| Hard | DocumentIndex | 5.0307% | 19.1130% | 27.0271% | 17 | 3 |

The [upstream scorer](https://github.com/JingbiaoMei/ATM-Bench/blob/ef4e5dff1a47ec71213a06e359f02753defa8fb1/memqa/utils/evaluator/evaluate_retrieval/comprehensive_eval.py)
averages the fraction of required evidence recovered per query. Any and
All count queries with at least one or every required item, respectively.
Four Hard questions require more than ten sources. Against Calendar,
DocumentIndex improved Recall@10 on 29 Main questions, lost on 14 and
tied on 970. On Hard those counts were 4, 2 and 25. The small Hard split
makes its aggregate sensitive to individual questions.

## Protocol and limitations

The [round 13 protocol](../../round13-20261216/atm/README.md) supplies
both controls, the verified loader, text formatting and scoring. All
three methods receive the same 11,034 formatted sources and 1,044 queries.
No supplied identifiers, labels or answers enter retrieval. The controller
maps 50 distinct offsets per query back to evidence IDs for scoring.
Both controls reproduced every prior aggregate and ordered ranking hash.
Two fresh DocumentIndex runs returned byte-identical outputs.
[results.json](results.json) includes SHA-256 digests of each split's
ordered JSON lists of offsets. No source records or per-query data are included.

The [candidate](candidate.py) reads record dates from formatted timestamps.
[DocumentIndex](../../../../src/memory_book/document_index.py) combines
literal and Porter BM25, then uses lexical rank, term and possible name
coverage, and a soft calendar bonus. During development we repeatedly
scored alternatives on this public set. Local exploratory scripts
`trial.py` and `feature.py` compared fusion, date weights, rarity,
name and term coverage and date clustering. The reported configuration
was chosen with access to public results. These gains need independent
testing. A record date can differ from the event date.

## Reproduce

From this repository with Python 3.12, GCC, setuptools and SQLite FTS5,
run the following. The script downloads five verified public JSON files.
It uses released text including captions and OCR. No media files or paid
model calls are required.

```sh
git clone https://github.com/JingbiaoMei/ATM-Bench.git ../ATM-Bench
git -C ../ATM-Bench checkout ef4e5dff1a47ec71213a06e359f02753defa8fb1
CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace
export PYTHONPATH="$PWD/src:$PWD" MEMORY_BOOK_TEXT_BACKEND=native
report=benchmarks/reports/round15-20261216/atm
python -B "$report/replay.py" ../ATM-Bench > fresh.json
cmp fresh.json "$report/results.json"
```

[ATM-Bench data](https://huggingface.co/datasets/Jingbiao/ATM-Bench/tree/78e826dc07e97466b2f54443831ef9a83ab8b27c)
by Jingbiao Mei, Jinghong Chen, Guangyu Yang, Xinyu Hou, Margaret Li and
Bill Byrne, [According to Me](https://arxiv.org/abs/2603.01990), 2026.
Review the [CC BY-NC 4.0 license](https://creativecommons.org/licenses/by-nc/4.0/)
before running. Upstream code uses the [MIT license](https://github.com/JingbiaoMei/ATM-Bench/blob/ef4e5dff1a47ec71213a06e359f02753defa8fb1/LICENSE).

## Offline checks and optional local receipts

The [provider snapshot](https://github.com/Afloat16/AI-Memory-Book/commit/23cc46f55faa228ea8d5fca94ec7df01918e599e)
is 0.14.0.dev1. Use `--cache DIRECTORY` to read the five unmodified files
listed in [load.py](../../round13-20261216/atm/load.py) under their keys
`image`, `video`, `email`, `main` and `hard` without extensions.
The reader checks byte length and the Git blob or LFS hash before scoring.
Use `--export PATH` with a new local filename to save the ordered ten
distinct source IDs per question for independent rescoring. The program
opens that file only after all comparisons pass. Keep the original data
and reconstructed lists local and follow the source terms.

No new inference was used for indexing, retrieval, reranking or evaluation.
The existing image and video descriptions came from the released data.
No answer model, token cost or question score is reported. Two-decimal
Recall@10 values for the public table are **75.67** and **27.03**. The
[site verifier](https://github.com/atmbench/atmbench.github.io/blob/33fa6738888ef855ffed97174b730ea6e92b2266/tools/verify_leaderboard.mjs)
passed unmodified on the original checkout and on a local preview with
one retrieval-only Memory row per split and null QS. This checks table
compatibility. The benchmark maintainers decide whether to include such rows.

## Submission

[Issue #18](https://github.com/atmbench/atmbench.github.io/issues/18) requests
only Recall@10 inclusion. The on-site default is QS. The table can be
sorted by retrieval separately. No answer-quality score was submitted.
A full local replay from the five verified inputs matched results.json byte
for byte. Independently joining the 1,044 exported top-ten records by ID
with the two released splits gave 0.7566657265 and 0.2702707634.
