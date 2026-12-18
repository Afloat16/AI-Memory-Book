# ATM-Bench retrieval with time and source context

These are local development results on 11,034 public records using
[AI-Memory-Book f610357c](https://github.com/Afloat16/AI-Memory-Book/tree/f610357cdb85e23dd1f33c30ddc582932ab03f58)
and the original retrieval evaluator. Both public splits informed development.
The scores cover retrieval. There was no hosted inference or full QA run.

| Split | Policy | Recall@1 | Recall@5 | Recall@10 | Any@10 | All@10 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Main | Round 21 | 53.03% | 75.67% | 83.3557% | 868 | 818 |
| Main | Round 22 | 53.03% | 75.67% | 83.3917% | 868 | 818 |
| Hard | Round 21 | 13.63% | 52.61% | 77.2703% | 30 | 16 |
| Hard | Round 22 | 14.04% | 53.69% | 80.8311% | 30 | 18 |

[Full scores](results.json) include checks of both control ranking digests
against [Round 21](../../round21-20261218/atm). We recomputed the lexical
index and BGE vectors offline. Rankings and reports from this replay were
byte-identical to the cached-score comparison. Recall@10 rose on two of
1,013 Main questions and seven of 31 Hard questions. It held on all others.
For context, the earlier leaderboard snapshot listed 94.05% on
[Main](https://github.com/ATMbench/atmbench.github.io/blob/33fa6738888ef855ffed97174b730ea6e92b2266/leaderboard.html)
and 80.76% on
[Hard](https://github.com/ATMbench/atmbench.github.io/blob/33fa6738888ef855ffed97174b730ea6e92b2266/static/js/atm_hard_rows.js).
The Hard difference of 0.071 percentage points is small compared with
the effect of a single question. Only the organizer can confirm a ranking.

## Method

The retrieval subprocess receives question text, formatted records and
city metadata. It receives no answer labels, source IDs, split or question
type fields. It applies the same policy separately to each question.
It first reconstructs the prior scores and three-neighbor time signal.
The new selection stage uses the following contextual cues.

- Requests covering both video and stills can recover companion frames
  recorded within a minute of a leading hit. Only original scores seed a burst.
- Collections of media or presentations favor a coherent session. Each
  leading hit contributes a vote that tapers linearly to zero over 90 minutes.
- When event credentials dominate a multi-event search, nearby records
  within five days of a stronger event receive less weight.
- Lodging schedules with mostly correspondence favor transactional records.
  For trips with strong visual evidence of lodging in one city, the policy
  favors early morning or evening lodging media.

After selection the prior direct-match rule orders the ten results.
Time zones, unrelated nearby captures, missed travel records and several
events in a week can all mislead these heuristics. The lodging time prior
assumes conventional schedules and consistent record clocks.

## Limitations and sensitivity

We reviewed aggregate failure patterns including source modality, relative
time and geography. We evaluated about 45 additional variants including
component checks and repeats with cached public scores. We selected on
Hard Recall@10 while requiring Main Recall@10 to hold or improve.
Selection on 31 public Hard questions carries substantial overfitting risk.
The policy uses no trained update or question-specific lookup. A fresh
holdout would be needed to assess generalization.

The [sensitivity check](sensitivity.json) drops each question in turn
from the aggregate while keeping the rankings fixed. Hard Recall@10 ranges
from 80.19% to 83.53% and gains over Round 21 range from 2.85 to 3.68
percentage points. This measures influence, without retraining or holding
out data during policy selection. The candidate reaches the per-question
ceiling on 21 of 31 Hard questions. The overall ceiling is 96.47% because
four questions have more than ten relevant records.

On the optional [ID-list subset](list-results.json), the unchanged adaptive
answer policy raised mean Jaccard from 40.70% to 40.82% on 139 Main questions
and from 44.99% to 48.83% on 12 Hard questions. Other answer types remain
unscored.

## Reproduction

Use the report branch with reports for rounds 13, 18, 19, 20 and 21 intact.
Use Python 3.12 on Linux in a clean environment without API keys. Keep
the provider checkout separate from the report branch. Its source tree
must be `79be686f1f5c85d1c50137792017e8ee2f06a45b`. Provision these
public dependencies first.

```sh
provider=f610357cdb85e23dd1f33c30ddc582932ab03f58
git fetch origin "$provider"
git worktree add --detach ../atm22-source "$provider"
git clone https://github.com/JingbiaoMei/ATM-Bench.git ../ATM-Bench
git -C ../ATM-Bench checkout ef4e5dff1a47ec71213a06e359f02753defa8fb1
python -m pip install setuptools numpy==2.5.5 tokenizers==0.22.2 onnxruntime==1.32.0 requests==2.34.2 tqdm==4.70.2
(cd ../atm22-source && CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace)
mkdir -p ../bge
url=https://huggingface.co/Xenova/bge-small-en-v1.5/resolve/ea104dacec62c0de699686887e3f920caeb4f3e3
curl -fsSL "$url/tokenizer.json" -o ../bge/tokenizer.json
curl -fsSL "$url/onnx/model_quantized.onnx" -o ../bge/model.onnx
```

From the report repository root use the five pinned files named
`image`, `video`, `email`, `main` and `hard` in a local cache as described
by the [loader](../../round13-20261216/atm/load.py). The evaluation
commands can also fetch these public inputs if the cache option is
omitted. The measured replay used local copies under network isolation.
Keep all input and ranking files local. Only aggregates are included here.

```sh
umask 077
export PYTHONPATH="$PWD/../atm22-source/src:$PWD" MEMORY_BOOK_TEXT_BACKEND=native
export OPENBLAS_NUM_THREADS=1 RAYON_NUM_THREADS=2
p=benchmarks/reports/round22-20261218/atm
python -B "$p/../../round21-20261218/atm/check_source.py" ../atm22-source
python -B "$p/test_retrieve22.py"
python -B "$p/evaluate22.py" ../ATM-Bench ../bge --cache ../cache --local-ranks ranks22.json > score22.json
cmp score22.json "$p/results.json"
python -B "$p/check_lists.py" ../ATM-Bench ranks22.json subset22.json --cache ../cache
cmp subset22.json "$p/list-results.json"
python -B "$p/sensitivity.py" ranks22.json --cache ../cache > sensitivity22.json
cmp sensitivity22.json "$p/sensitivity.json"
```

[ATM-Bench](https://huggingface.co/datasets/Jingbiao/ATM-Bench/tree/78e826dc07e97466b2f54443831ef9a83ab8b27c)
by Jingbiao Mei et al., *According to Me* (2026), CC BY-NC 4.0.
[Quantized BGE-small-en-v1.5](https://huggingface.co/Xenova/bge-small-en-v1.5/tree/ea104dacec62c0de699686887e3f920caeb4f3e3)
uses unchanged assets and checksum validation from the previous runs.
