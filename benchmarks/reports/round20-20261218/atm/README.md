# ATM-Bench retrieval with multi-day event context

Public development evaluation using AI-Memory-Book [aeb81a1e](https://github.com/Afloat16/AI-Memory-Book/tree/aeb81a1e6021219d57b400f06710dee8f674cbd5).
The figures below use all 11,034 records and the upstream evaluator. No
hosted model, complete QA score or organizer verification is involved.

| Split | Policy | Recall@1 | Recall@5 | Recall@10 | Any@10 | All@10 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Main | Round 19 | 53.36% | 76.06% | 82.84% | 861 | 815 |
| Main | Round 20 | 53.29% | 75.59% | 83.26% | 867 | 817 |
| Hard | Round 19 | 9.89% | 36.37% | 50.01% | 24 | 8 |
| Hard | Round 20 | 12.81% | 41.96% | 63.80% | 30 | 12 |

The change in mean Recall@10 was +0.42 percentage points on Main and
+13.79 on Hard. Any and All count questions with at least one and all
relevant sources in the first ten. Of 1,013 Main questions, 21 improved,
971 tied and 21 regressed. Of 31 Hard questions, 14 improved, 16 tied
and one regressed. Main Recall@1 and Recall@5 declined slightly.
[All scores](results.json) include upstream metrics and control hashes.
The [official evaluation code](https://github.com/JingbiaoMei/ATM-Bench/blob/ef4e5dff1a47ec71213a06e359f02753defa8fb1/memqa/utils/evaluator/evaluate_retrieval/comprehensive_eval.py)
and the independent macro recall calculation agreed. A cached feature
run and an independent rebuild from the source text reproduced identical
top 50 lists, score JSON and list metrics. The ranking SHA-256 was
`71ad669763a4a1e56d984623e845a5772108bc2d8ace04e4eeae9248a79f92b5`.
Five synthetic tests passed.

The client was developed against 13526a61, then replayed from the
original records on aeb81a1e. The only provider changes were in
named_recall.py and topic_catalog.py. Neither module participates in this
ranker. Both provider versions produced identical ordered top 50 lists,
retrieval metrics and list-answer aggregates. The [source verifier](check_source.py)
checks HEAD, the Git source tree, tracked source changes, and the actual
import locations for the package, DocumentIndex and the native extension.

The [Main table](https://github.com/ATMbench/atmbench.github.io/blob/33fa6738888ef855ffed97174b730ea6e92b2266/leaderboard.html)
shows 92.32% Recall@10 for Memexa v2 (Memory) and 94.05% for RE-call
(RAG). The [Hard table](https://github.com/ATMbench/atmbench.github.io/blob/33fa6738888ef855ffed97174b730ea6e92b2266/static/js/atm_hard_rows.js)
shows 80.76% for duorou-memory. Both retrieval scores still trail the
leaders. Graphon V1 leads the Memory QS column at 81.71% and 65.61%.

## Development and limitations

Both public splits informed the method. We examined public questions,
source frequencies, per-question recall and the types of missed sources.
We screened 592 settings including repeats using cached scores and
embeddings. Some screens used only Hard. We favored Hard Recall@10
among settings that also improved Main Recall@10. The final code omits
the exploratory place-name fallback and uses coarse city only to infer
travel away from the most frequent recorded city. The small Hard set is
especially susceptible to overfitting. Unseen performance may differ.

The same function runs for all 1,044 queries. Its only inputs are the
questions, formatted records and city metadata on media records. No
question IDs, answer fields, evidence IDs, question types or split flags
are sent to the ranking subprocess. The controller maps positions to IDs
and checks that the original round 19 control hashes are reproduced.

1. Reuse the [previous policy](../../round19-20261218/atm) through the
   pre-neighborhood score. Infer possible named anchors from capitalized
   words. Use nearby matching events, explicit years, uncommon terms and
   frequently co-occurring activity classes to expand the evidence.
2. For acronym-like names, find the densest five-day span of related media.
   Prioritize the surrounding four days on each side for related activity
   and up to two weeks on each side for travel clues. Use the top city
   as a home proxy only. No precise coordinates or external map are needed.
3. Account for mixed-media requests, visual activity terms and recurring
   associations with a named companion. The definitions and weights are in
   [retrieve20.py](retrieve20.py). These English heuristics can conflate
   names, activities and independent trips. An inferred association is
   only a ranking signal and is never presented as a verified fact.
4. Use a 15-minute exponential decay with three neighboring votes. Rerank
   within the selected ten using the earlier, smaller time multiplier.

## ID-list answers only

The unchanged [adaptive list policy](../../round19-20261218/atm/list_probe.py)
produced the following mean Jaccard scores with the upstream list metric.
These two subsets exclude number and open-ended questions and cannot be
reported as a complete QS run. See [list-results.json](list-results.json).

| Split | List questions | Round 19 | Round 20 |
| --- | ---: | ---: | ---: |
| Main | 139 | 40.64% | 41.42% |
| Hard | 12 | 32.29% | 40.83% |

## Reproduction

Use the report branch with the round 13, 18 and 19 directories intact.
Use Python 3.12 on Linux in a clean environment without API keys. Keep
the provider checkout separate from the report branch. Its source tree
must be `abca2255f4471ec5f5d541cc0a47e60abd685b85`. Provision these
public dependencies first.

```sh
provider=aeb81a1e6021219d57b400f06710dee8f674cbd5
git fetch origin "$provider"
git worktree add --detach ../atm20-source "$provider"
git clone https://github.com/JingbiaoMei/ATM-Bench.git ../ATM-Bench
git -C ../ATM-Bench checkout ef4e5dff1a47ec71213a06e359f02753defa8fb1
python -m pip install setuptools numpy==2.5.5 tokenizers==0.22.2 onnxruntime==1.32.0 requests==2.34.2 tqdm==4.70.2
(cd ../atm20-source && CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace)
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
export PYTHONPATH="$PWD/../atm20-source/src:$PWD" MEMORY_BOOK_TEXT_BACKEND=native
export OPENBLAS_NUM_THREADS=1 RAYON_NUM_THREADS=2
p=benchmarks/reports/round20-20261218/atm
python -B "$p/check_source.py" ../atm20-source
python -B "$p/test_retrieve20.py"
python -B "$p/evaluate20.py" ../ATM-Bench ../bge --cache ../cache --local-ranks ranks20.json > score20.json
cmp score20.json "$p/results.json"
python -B "$p/check_lists.py" ../ATM-Bench ranks20.json subset20.json --cache ../cache
cmp subset20.json "$p/list-results.json"
```

[ATM-Bench](https://huggingface.co/datasets/Jingbiao/ATM-Bench/tree/78e826dc07e97466b2f54443831ef9a83ab8b27c)
by Jingbiao Mei et al., *According to Me* (2026), CC BY-NC 4.0.
[Quantized BGE-small-en-v1.5](https://huggingface.co/Xenova/bge-small-en-v1.5/tree/ea104dacec62c0de699686887e3f920caeb4f3e3)
uses unchanged assets and checksum validation from the previous runs.
