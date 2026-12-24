# ATM-Bench · retrieval with nearby events

Afloat16 · December 23, 2026 · [Previous submission #18](https://github.com/ATMbench/atmbench.github.io/issues/18) · [Full scores and rank digests](results.json)

**Retrieval only.** Both public splits informed tuning. No answer model
or judge ran, so answer quality (QS) is unmeasured. The organizer has
not assigned a rank to AI-Memory-Book.

| Split | Version | Recall@1 | Recall@5 | Recall@10 | Any@10 | All@10 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Main (1,013) | Round 22 | 53.0302% | 75.6682% | 83.3917% | 868 | 818 |
| Main (1,013) | Round 24 | 53.2770% | 76.2342% | **83.7405%** | 870 | 823 |
| Hard (31) | Round 22 | 14.0362% | 53.6901% | 80.8311% | 30 | 18 |
| Hard (31) | Round 24 | 14.0362% | 54.0127% | **81.1537%** | 30 | 18 |

Recall is the mean of each question's fraction of gold records retrieved.
Any and All count questions. At ten hits, Main improved on 10 questions,
regressed on 3 and held on 1,000. Hard improved on one and held on 30.
At five hits, Hard gained on one and lost on one. Four Hard questions have
more than ten relevant records.

The [public snapshot](../boards.md) has a highest listed Hard Recall@10 of
80.76%. The 0.39 point margin is fragile. Removing each question in turn
from the fixed Hard run gives a range of 80.53% to 83.86%. This calculation
uses the mean and the presence of both zero and full recalls. It does not
correct for the selection of the method on these same questions.

## Method and limitations

We rebuilt [Round 22](https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round22-20261218/atm)
on all 11,034 records using the v1.0.0 codebase, native DocumentIndex and
quantized BGE on CPU. We saved lexical scores and embeddings between stages.
The original scorer, raw ranking checksum and per-split rank digests matched
the historical report exactly. We used these local ranks for repeated, identical
[replays](../../../round24/atm.py) with the original retrieval evaluator
and an independent recall check.

The [second stage](../../../round24/episodes.py) gets only text, questions
and ordered candidate positions. It retains the same 50 records and reorders
up to 32, with the same policy on both splits. An explicit year increases
the weight of matching records. For individual events, rare words and
higher-ranked captures within three hours can lend support. For collections,
a small length penalty affects membership of the top ten. Inside that set
the direct relevance score determines the order.

We compared over 800 settings on the public labels, including time windows,
sparse text features, a small cross-encoder and their combinations.
The selected policy improved both splits at ten and five while preserving
or improving mean recall at one. The earlier development history also
applies. An independent test would be needed to estimate generalization.

## Reproduction

Run in a clean Python 3.12 environment on Linux with SQLite FTS5 and GCC
from the Round 24 checkout. Keep the cache, model and ranking files private.
The pinned loader can read five verified input files named `image`, `video`,
`email`, `main` and `hard` via `--cache PATH`, or download them when omitted.

```bash
set -eu
umask 077
BOOK="$PWD"
WORK="$(mktemp -d)"
PREV="$WORK/previous"
ATM="$WORK/ATM-Bench"
BGE="$WORK/bge"
git fetch origin bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10
git worktree add --detach "$PREV" bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10
git clone https://github.com/JingbiaoMei/ATM-Bench.git "$ATM"
git -C "$ATM" checkout --detach ef4e5dff1a47ec71213a06e359f02753defa8fb1
python -m pip install setuptools==84.2.1 numpy==2.5.5 tokenizers==0.22.2 onnxruntime==1.32.0 requests==2.34.2 tqdm==4.70.2
mkdir "$BGE"
url=https://huggingface.co/Xenova/bge-small-en-v1.5/resolve/ea104dacec62c0de699686887e3f920caeb4f3e3
curl -fsSL "$url/tokenizer.json" -o "$BGE/tokenizer.json"
curl -fsSL "$url/onnx/model_quantized.onnx" -o "$BGE/model.onnx"
export PYTHONPATH="$BOOK:$BOOK/src:$PREV/benchmarks/reports/round22-20261218/atm"
export MEMORY_BOOK_TEXT_BACKEND=native OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 RAYON_NUM_THREADS=2
CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace
python -B -m benchmarks.round24.atm "$ATM" "$BGE" --export "$WORK/top10.jsonl" > "$WORK/score.json"
cmp "$WORK/score.json" benchmarks/reports/round24-20261223/atm/results.json
```

For cached replays, pass `--control PATH` pointing to the private file from
Round 22's `evaluate22.py --local-ranks PATH`. The driver checks the entire
old result including the raw checksum before accepting the cache.

[ATM-Bench](https://huggingface.co/datasets/Jingbiao/ATM-Bench/tree/78e826dc07e97466b2f54443831ef9a83ab8b27c)
by Jingbiao Mei et al., *According to Me* (2026), CC BY-NC 4.0.
[Quantized BGE-small-en-v1.5](https://huggingface.co/Xenova/bge-small-en-v1.5/tree/ea104dacec62c0de699686887e3f920caeb4f3e3).
