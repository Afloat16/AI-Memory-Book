# LMEB local retrieval experiments

Two of the 22 [LMEB tasks](https://github.com/embeddings-benchmark/mteb/blob/c640b8e47611144d6b37baf9024cc65f720ec179/mteb/benchmarks/benchmarks/benchmarks.py)
ran through the pinned upstream MTEB 2.28.6 evaluator, both on public data.
No learned model, API, judge, result submission or official ranking is
involved. The two configurations represent one project. Other tasks and the
aggregate benchmark remain unevaluated.

| Test | Queries | Literal NDCG@10 | Fused NDCG@10 | Literal recall@10 | Fused recall@10 |
| --- | ---: | ---: | ---: | ---: | ---: |
| LMEB_SciFact | 188 | 0.659010 | 0.683020 | 0.821650 | 0.830960 |
| LoCoMo | 1,976 | 0.418430 | 0.433008 | 0.526700 | 0.539782 |

LoCoMo numbers are arithmetic means of its five published-format subset scores.
They include adversarial and open-domain prompts. The official task provides
per-query candidate lists, which both arms enforce. This differs from other
LoCoMo protocols and from end-to-end question answering. The table uses
ordinary recall, with capped recall recorded separately in the raw files.

| LoCoMo subset | Queries | Literal NDCG@10 | Fused NDCG@10 |
| --- | ---: | ---: | ---: |
| single_hop | 840 | 0.54601 | 0.55752 |
| multi_hop | 280 | 0.23243 | 0.25236 |
| temporal_reasoning | 321 | 0.57465 | 0.59459 |
| open_domain | 89 | 0.23508 | 0.24365 |
| adversarial | 446 | 0.50398 | 0.51692 |

## What changed

[BookSearch](../../../lmeb_search.py) provides the MTEB SearchProtocol for
retrieval and reranking. It indexes each nonempty title and body in a separate
MemoryBook session. Corpus and query IDs stay opaque. The ordinary recall API
caps returned pages at 50 and renders evidence under a budget. This adapter
instead reads the engine's two SQLite FTS5 body indexes to support the
evaluator's document depths up to 1,000. It uses the engine's query parser
(up to 64 unique terms), skips unmatched documents, restricts candidates
before rank assignment, and counts each document only once per index at
its best page rank. Fusion sums reciprocal ranks with a fixed offset of 60.
The literal control drops the Porter-stemmed route. Neither route consumes
relevance judgments or custom task hints.

The comparator isolates adding the stemmed route. It provides no comparison
against a previous release, neural encoders, hidden data, or other submissions.
The index lives in RAM and scans all lexical hits. Large corpora may exceed
available memory. The tested tasks have 1,748 and 5,882 documents respectively.
The full suite could also require additional modality or data handling.

## Evidence and reproduction

[Literal results](literal/) and [fused results](fused/) contain MTEB's unedited
result cache, metadata, run settings, and hashes of the local dataset files.
Use [compare.py](compare.py) to check coverage and the pair of revisions
before aggregating. The initial adapter needed a positional model name and
support for conversation lists. After these fixes all 10 applicable upstream
[text mocks](mock.md) and all 11 independent local tests passed. Local tests
ran on the native and Python backends. Scores above use the native backend.

From this checkout with Python 3.12, GCC and SQLite FTS5, install the CPU
dependencies into an isolated environment. The measured provider is
`49d37db58b62ff2ef0e165b1b4e89fa4419a7ddb` plus this adapter. Its store and
text implementation match the mainline base `d9e7fc61`.

```sh
git clone https://github.com/embeddings-benchmark/mteb.git ../mteb
git -C ../mteb checkout c640b8e47611144d6b37baf9024cc65f720ec179
uv venv --python 3.12 ../mteb-env
. ../mteb-env/bin/activate
uv pip install --torch-backend cpu setuptools ../mteb
CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace
export PYTHONPATH="$PWD/src:$PWD"
export MEMORY_BOOK_TEXT_BACKEND=native
python -m unittest discover -s tests -p 'test_lmeb*.py'
python -c 'import mteb; from benchmarks.lmeb_search import metadata; print(mteb.mock_run(metadata().load_model()).to_markdown())'
python -m benchmarks.lmeb_run ../literal --literal
python -m benchmarks.lmeb_run ../fused
python benchmarks/reports/round13-20261216/lmeb/compare.py ../literal ../fused
```

By default the [runner](../../../lmeb_run.py) uses the standard Hugging Face
loader. To use offline copies as in these runs, add `--snapshots /path/to/root`
to each run. The root must contain `LMEB_SciFact` and `LoCoMo` directories
from [these exact revisions](fused/inputs.json) with their README files and
all Parquet files intact. Only the dataset location changes. The official
loader, splits, candidate lists, metrics and scorer remain unchanged. These
public research datasets are not redistributed here.

## Registration status

The [model guide](https://github.com/embeddings-benchmark/mteb/blob/c640b8e47611144d6b37baf9024cc65f720ec179/docs/contributing/adding_a_model.md)
permits custom search implementations and requires PyPI-installable dependencies
for upstream models. No distribution was available for `ai-memory-book` in
the public PyPI index at this check. The local descriptor works directly with
MTEB. It has no upstream registry entry and does not satisfy the upstream
packaging checklist yet. No release or upstream submission was made.
