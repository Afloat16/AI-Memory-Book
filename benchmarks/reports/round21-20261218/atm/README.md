# ATM-Bench retrieval with visit boundaries and active days

This public development experiment uses [AI-Memory-Book f610357c](https://github.com/Afloat16/AI-Memory-Book/tree/f610357cdb85e23dd1f33c30ddc582932ab03f58),
the unchanged upstream evaluator and all 11,034 records. The score is
retrieval recall. No answer model, hosted inference or full QA score was
involved. Both splits informed development.

| Split | Policy | Recall@1 | Recall@5 | Recall@10 | Any@10 | All@10 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Main | Round 20 | 53.29% | 75.59% | 83.26% | 867 | 817 |
| Main | Round 21 | 53.03% | 75.67% | 83.36% | 868 | 818 |
| Hard | Round 20 | 12.81% | 41.96% | 63.80% | 30 | 12 |
| Hard | Round 21 | 13.63% | 52.61% | 77.27% | 30 | 16 |

[All retrieval scores](results.json) include digest checks with the
[previous policy](../../round20-20261218/atm). Two of 1,013 Main questions
improved at ten, one regressed and 1,010 were unchanged. Ten of 31 Hard
questions improved at ten and 21 were unchanged. Main Recall@1 declined.
Both sets trail the previously published retrieval maxima of 94.05% for
RE-call on [Main](https://github.com/ATMbench/atmbench.github.io/blob/33fa6738888ef855ffed97174b730ea6e92b2266/leaderboard.html)
and 80.76% for duorou-memory on [Hard](https://github.com/ATMbench/atmbench.github.io/blob/33fa6738888ef855ffed97174b730ea6e92b2266/static/js/atm_hard_rows.js).
Four Hard questions have more than ten relevant sources. Averaging
min(10, n) / n over their 31 reference set sizes gives a 96.4680%
ceiling. We reached the per-question ceiling on 18 of the 31.

## Method and limits

The retrieval subprocess receives questions, formatted source records
and city metadata. It does not receive labels, IDs, split flags or question types.
The same policy runs on every query. It starts from the prior pre-neighborhood
scores. It estimates visit boundaries from city observations, prefers travel
evidence around arrivals and departures, and uses nearby correspondence
as context for media. For ordinal requests it identifies active days around
a strong initial candidate. These are heuristics. Sparse days, unrelated
messages, mistaken home-city inference and ambiguous place names can
all produce misleading matches. City is only a coarse proxy for location.

We reviewed public retrieval failures, including timing and source
patterns. We screened roughly 250 additional settings before selecting this policy,
including repeats and partial runs, some only on Hard. We then examined
182 additional variants on Hard for neighborhood voting and diversity.
The exploratory maximum of 77.52% moved only one additional source into
the top ten for one question. A full cached comparison of that five-neighbor
embedding average lowered Main to 82.89% (10 improved and 15 regressed
relative to the candidate). We kept the policy that improved both
splits. Other follow-ups were screened only on Hard. We selected on Hard
Recall@10 while checking Main. This is benchmark-tuned, with substantial overfitting risk.
The 31 questions are too few for claims about generalization.

The optional [list subset](list-results.json) used the same adaptive policy
as before. Mean Jaccard fell from 41.42% to 40.70% on 139 Main list questions
and rose from 40.83% to 44.99% on 12 Hard list questions. The other question
types remain unscored. Keep the records, queries, ranking files and source
identifiers local.

## Reproduction

Use the report branch with reports for rounds 13, 18, 19 and 20 intact.
Use Python 3.12 on Linux in a clean environment without API keys. Keep
the provider checkout separate from the report branch. Its source tree
must be `79be686f1f5c85d1c50137792017e8ee2f06a45b`. Provision these
public dependencies first.

```sh
provider=f610357cdb85e23dd1f33c30ddc582932ab03f58
git fetch origin "$provider"
git worktree add --detach ../atm21-source "$provider"
git clone https://github.com/JingbiaoMei/ATM-Bench.git ../ATM-Bench
git -C ../ATM-Bench checkout ef4e5dff1a47ec71213a06e359f02753defa8fb1
python -m pip install setuptools numpy==2.5.5 tokenizers==0.22.2 onnxruntime==1.32.0 requests==2.34.2 tqdm==4.70.2
(cd ../atm21-source && CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace)
mkdir -p ../bge
url=https://huggingface.co/Xenova/bge-small-en-v1.5/resolve/ea104dacec62c0de699686887e3f920caeb4f3e3
curl -fsSL "$url/tokenizer.json" -o ../bge/tokenizer.json
curl -fsSL "$url/onnx/model_quantized.onnx" -o ../bge/model.onnx
```

From the report repository root use the five pinned files named
`image`, `video`, `email`, `main` and `hard` in a local cache as described
by the [loader](../../round13-20261216/atm/load.py). The two evaluation
commands can also fetch these public inputs if the cache option is
omitted. The measured replay used local copies under network isolation.
Keep all input and ranking files local. Only aggregates are included here.

```sh
umask 077
export PYTHONPATH="$PWD/../atm21-source/src:$PWD" MEMORY_BOOK_TEXT_BACKEND=native
export OPENBLAS_NUM_THREADS=1 RAYON_NUM_THREADS=2
p=benchmarks/reports/round21-20261218/atm
python -B "$p/check_source.py" ../atm21-source
python -B "$p/test_retrieve21.py"
python -B "$p/evaluate21.py" ../ATM-Bench ../bge --cache ../cache --local-ranks ranks21.json > score21.json
cmp score21.json "$p/results.json"
python -B "$p/check_lists.py" ../ATM-Bench ranks21.json subset21.json --cache ../cache
cmp subset21.json "$p/list-results.json"
```

[ATM-Bench](https://huggingface.co/datasets/Jingbiao/ATM-Bench/tree/78e826dc07e97466b2f54443831ef9a83ab8b27c)
by Jingbiao Mei et al., *According to Me* (2026), CC BY-NC 4.0.
[Quantized BGE-small-en-v1.5](https://huggingface.co/Xenova/bge-small-en-v1.5/tree/ea104dacec62c0de699686887e3f920caeb4f3e3)
uses unchanged assets and checksum validation from the previous runs.

## Independent rebuild

Four synthetic tests passed. Two cached runs and a full offline rebuild
including ONNX encoding agreed on all top-50 rankings. The recomputed
score JSON also matched byte for byte.

| Local output | SHA-256 |
| --- | --- |
| Top-50 lists | 64838077a2ba01685a7089d50c91851ca2e1ba502f4f36eeed9a5d92e490bac1 |
| Aggregate scores | f6ca097b69f4e418efe786b66962e8eb8f108b598187f5a4504d660c279c0895 |
