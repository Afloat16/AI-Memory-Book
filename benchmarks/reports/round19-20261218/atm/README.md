# ATM-Bench retrieval with two-stage event selection

This experiment uses the **public questions for development**. It measured
source retrieval with the publisher's scoring code. There is no answer model,
Question Score, host verification or official placement for this run.

| Split | Retrieval | Recall@1 | Recall@5 | Recall@10 | Any@10 | All@10 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Main | Round 18 | 48.76% | 72.85% | 80.86% | 841 | 796 |
| Main | Round 19 | 53.36% | 76.06% | 82.84% | 861 | 815 |
| Hard | Round 18 | 7.40% | 23.61% | 37.22% | 20 | 6 |
| Hard | Round 19 | 9.89% | 36.37% | 50.01% | 24 | 8 |

Recall@10 rose 1.98 percentage points on Main and 12.79 points on Hard.
Of 1,013 Main questions, 58 improved, 929 tied and 26 regressed. Of 31
Hard questions, 10 improved, 19 tied and 2 regressed. Four Hard questions
have more than ten gold sources. Any and All count questions with at least
one and every source retrieved, respectively. [results.json](results.json)
contains the full aggregates and SHA-256 hashes of the ordered top 50.

A ranking assembled from cached text-only scores and embeddings and an
independent run from raw formatted text produced byte-identical top-50 ranks
for both methods. The combined ranking JSON SHA-256 was
`4f4a65d4ef4351592ced413355cd47ab6c5edb4f0f5940ad337622411993bf93`.
Both scoring passes produced the same results.json bytes.

## Development and limitations

Both splits informed development. We examined public query text and compared
aggregate metrics for 368 development settings including repeat settings,
then tested six within-ten ordering weights. Experiments varied the blend of
lexical, semantic, date and medium features, the number of event votes,
their decay and weight. We preferred strong Recall@10 on both splits, then
used Recall@1 and Recall@5 to select the ordering weight. No held-out
generalization estimate is available. In particular, Hard is small and
the settings may overfit.

After the first run (82.77 / 48.94), we screened another 72 combinations
including repeats. These tested broad activity classes, visual media,
time decay and city matches. We also tried a local MS MARCO MiniLM cross
encoder over the first 160 results on Hard. A standalone rerank reduced
Hard Recall@10 to 33.39%. Neither the cross encoder nor extra location
fields enter the selected run. The retained configuration improved both
Recall@10 values, but Hard Recall@1 fell from 10.54% to 9.89%.

A photo burst can crowd out other events and
English word cues can be misleading. The model truncates late details.

The [public Main table](https://github.com/ATMbench/atmbench.github.io/blob/33fa6738888ef855ffed97174b730ea6e92b2266/leaderboard.html)
and [Hard table](https://github.com/ATMbench/atmbench.github.io/blob/33fa6738888ef855ffed97174b730ea6e92b2266/static/js/atm_hard_rows.js)
include Recall@10 values of 94.05% for RE-call and 80.76% for duorou-memory,
respectively. These runs have different inputs and development procedures.
The gaps are 11.21 and 30.75 points. The organizer has yet to confirm that
results without QS are eligible for a public row.

## Method

The frozen [round 18](../../round18-20261217/atm) client supplies
DocumentIndex scores, time and medium priors, normalized local BGE-small
embeddings and the exponential time kernel. We reuse one corpus of 11,034
email, image and video records. Only formatted record text and question
strings enter the retrieval subprocess. Neither answer text, source IDs,
question IDs, gold evidence, nor split labels enter the ranking logic.
One scoring rule handles all 1,044 questions.

1. Give weight 0.25 to the DocumentIndex client score, 1 to the original
   priors, 15 to cosine similarity, 0.75 to additional visual and transaction
   cues, and 0.35 to lexical coverage. Compute coverage over all sources.
   Each distinct content term contributes log((N+1)/(df+1)) times
   2tf/(1+tf). Divide by the square root of the number of distinct query
   content terms, with a minimum denominator of 1. Add 1.25 per shared
   activity class (lodging, meals, air travel, conferences, rides and
   payments). Generic collection or visual cues add one to media records.
   These rules apply equally to all requests and never exclude a source.
2. Each of the three best hits votes for other records with weight
   exp(-absolute time difference in minutes / 30). Missing clocks cast and
   receive no votes. Add 1.75 times the sum of votes to select the top 50.
3. Within the top 10, reduce the vote multiplier to 0.30 to favor direct
   matches. Keep the selected ten and the remaining 40 positions intact.
4. Map record positions to IDs only in the controller. Recompute the
   [pinned upstream metrics](https://github.com/JingbiaoMei/ATM-Bench/blob/ef4e5dff1a47ec71213a06e359f02753defa8fb1/memqa/utils/evaluator/evaluate_retrieval/comprehensive_eval.py)
   and independently cross-check macro source recall at depths 1, 5 and 10.
   Require both round 18 ranking hashes to match the archived control.

## Reproduce

Run from the project root in the report branch. The final run used the
[13526a61 source](https://github.com/Afloat16/AI-Memory-Book/tree/13526a6133e46925b5d4dc304d21f1da533916de/src).
Its DocumentIndex, native backend and text scoring are identical to
the earlier report branch. Ranking with cached features and a fresh
offline run both produced byte-identical top 50 lists and score JSON. Use Python 3.12 on Linux. This needs the
round 13 and round 18 report directories. No API credentials are needed.

```sh
git fetch origin 13526a6133e46925b5d4dc304d21f1da533916de
mkdir -p ../bge-source
git archive 13526a6133e46925b5d4dc304d21f1da533916de src setup.py pyproject.toml README.md | tar -x -C ../bge-source
git clone https://github.com/JingbiaoMei/ATM-Bench.git ../ATM-Bench
git -C ../ATM-Bench checkout ef4e5dff1a47ec71213a06e359f02753defa8fb1
python -m pip install setuptools numpy==2.5.5 tokenizers==0.22.2 onnxruntime==1.32.0
(cd ../bge-source && CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace)
export PYTHONPATH="$PWD/../bge-source/src:$PWD" MEMORY_BOOK_TEXT_BACKEND=native
export OPENBLAS_NUM_THREADS=1 RAYON_NUM_THREADS=2
p=benchmarks/reports/round19-20261218/atm
mkdir -p ../bge
url=https://huggingface.co/Xenova/bge-small-en-v1.5/resolve/ea104dacec62c0de699686887e3f920caeb4f3e3
curl -fsSL "$url/tokenizer.json" -o ../bge/tokenizer.json
curl -fsSL "$url/onnx/model_quantized.onnx" -o ../bge/model.onnx
python -B "$p/test_retrieve19.py"
python -B "$p/evaluate19.py" ../ATM-Bench ../bge > fresh.json
cmp fresh.json "$p/results.json"
```

For offline replay, pass `--cache DIRECTORY` with the five original files
named image, video, email, main and hard as described in the
[loader](../../round13-20261216/atm/load.py). Model and dataset digests are
checked on load. The controller runs the retrieval subprocess twice and
requires byte-identical rankings. Different CPU architectures, package
versions or thread settings may affect floating-point results. Optional
`--export top10.jsonl` writes candidate source IDs locally, without answers.

[ATM-Bench](https://huggingface.co/datasets/Jingbiao/ATM-Bench/tree/78e826dc07e97466b2f54443831ef9a83ab8b27c)
by Jingbiao Mei et al., *According to Me* (2026), CC BY-NC 4.0.
[BGE-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5)
via [Xenova's ONNX conversion](https://huggingface.co/Xenova/bge-small-en-v1.5/tree/ea104dacec62c0de699686887e3f920caeb4f3e3).
The report contains no raw records, source IDs, answers or model assets.
