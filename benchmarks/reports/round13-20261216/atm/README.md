# ATM-Bench public retrieval development

This local experiment covers all 1,013 Main and 31 Hard questions and
11,034 released memory records. It measures evidence retrieval alone. We did
not generate answers, compute the primary QS score, send results, or obtain
a rank. Both runs use the released text representation, including existing
model-generated captions and OCR. We downloaded no image or video files
and made no new model or paid API calls.

| Split and measure | Literal + Porter fusion | Calendar rerank |
| --- | ---: | ---: |
| Main mean Recall@1 | 44.0064% | 44.5246% |
| Main mean Recall@5 | 67.7404% | 67.5282% |
| Main mean Recall@10 | 74.0320% | 74.5996% |
| Main any evidence in top 10 | 786/1,013 | 792/1,013 |
| Main all evidence in top 10 | 712/1,013 | 718/1,013 |
| Hard mean Recall@10 | 23.5815% | 23.5815% |
| Hard any evidence in top 10 | 16/31 | 16/31 |
| Hard all evidence in top 10 | 2/31 | 2/31 |

The [upstream comprehensive scorer](https://github.com/JingbiaoMei/ATM-Bench/blob/ef4e5dff1a47ec71213a06e359f02753defa8fb1/memqa/utils/evaluator/evaluate_retrieval/comprehensive_eval.py)
averages the fraction of distinct required evidence IDs retrieved per question.
The [short metrics guide](https://github.com/JingbiaoMei/ATM-Bench/blob/ef4e5dff1a47ec71213a06e359f02753defa8fb1/docs/metrics.md)
describes any-hit recall. We show both plus full coverage. All questions
have gold evidence, all gold IDs resolve, and all rankings contain at least
ten distinct documents. Four Hard questions require more than ten sources.
[Paired results](paired.json) record every aggregate, the number of gains and
losses, and a SHA-256 digest of each ordered array of integer rankings.
The scorer and a separate calculation agree within 1e-12. At depth ten,
Main improved on 14 questions and regressed on eight, with 991 ties. All
31 Hard questions tied. Two fresh in-memory index builds reproduced each
arm’s ranking digest. See the [execution log](run.log).

## Protocol

The loader verifies the size and Git blob or LFS digest of each public JSON.
It formats 6,742 email records and 3,759 image plus 533 video records following
the upstream text fields with IDs disabled. The retrieval subprocess sees
two arrays of strings, source text and questions, without any provided
identifiers, annotations, answers or gold evidence. It returns positional
indices. The parent joins them to released source IDs after retrieval. No
public data records, source IDs, questions, answers, labels, or raw rankings
are redistributed.

The control uses the existing BookSearch adapter at
`528261f2ddbc70b7e4e542d683852fd41fb11223`. Its in-memory MemoryBook
ranks pages with SQLite FTS5 and fuses literal and Porter search via reciprocal
rank, then selects up to 50 distinct documents. The calendar variant
stably promotes matches to a single explicit year and, when present,
a single English month name within these candidates. The choice of 50
supports the secondary Recall@gt measure, whose maximum required depth is 17.

The calendar variant was developed after initial public aggregate scores
were available. It is a candidate for further testing. Event dates and
source timestamps may differ, numeric dates are ambiguous, and words such
as “May” can have other meanings. Main Recall@5 decreases. This experiment
does not establish generalization or a new default.

## Reproduce

From the AI-Memory-Book repository with Python 3.12, setuptools, GCC and
SQLite FTS5, set the report variable to the directory containing this README.

```sh
git clone https://github.com/JingbiaoMei/ATM-Bench.git ../ATM-Bench
git -C ../ATM-Bench checkout ef4e5dff1a47ec71213a06e359f02753defa8fb1
CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace
export PYTHONPATH="$PWD/src:$PWD" MEMORY_BOOK_TEXT_BACKEND=native
report=benchmarks/reports/round13-20261216/atm
python -B -m unittest discover -s "$report" -p 'test_calendar*.py'
python -B "$report/evaluate.py" ../ATM-Bench > fresh-paired.json
cmp fresh-paired.json "$report/paired.json"
```

The controller fetches the five pinned public JSON inputs in memory.
Review the [ATM-Bench dataset](https://huggingface.co/datasets/Jingbiao/ATM-Bench/tree/78e826dc07e97466b2f54443831ef9a83ab8b27c)
and [CC BY-NC 4.0 noncommercial license](https://creativecommons.org/licenses/by-nc/4.0/)
before running. Attribution goes to Jingbiao Mei, Jinghong Chen, Guangyu Yang,
Xinyu Hou, Margaret Li and Bill Byrne, [According to Me: Long-Term Personalized
Referential Memory QA](https://arxiv.org/abs/2603.01990), 2026. Upstream
benchmark code is provided under its [MIT license](https://github.com/JingbiaoMei/ATM-Bench/blob/ef4e5dff1a47ec71213a06e359f02753defa8fb1/LICENSE).
