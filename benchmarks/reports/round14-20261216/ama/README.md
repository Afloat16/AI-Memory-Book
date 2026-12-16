# AMA-Bench public test set · local retrieval diagnostics

This run checks whether a fresh AI-Memory-Book can ingest each trajectory, execute each query and return traceable text within a fixed budget. The release supplies reference answers but no labelled evidence spans. These counts cannot establish relevance, recall@k or QA accuracy. No answers were generated or judged, and no score or leaderboard submission was produced.

## Findings

All 208 episodes and 14,944 turns were indexed into 57,066 pages. Of 2,496 queries, 2,453 returned context and 43 returned none. The empty results were concentrated in the following three domains.

| Domain | Empty | Queries |
|---|---:|---:|
| EMBODIED_AI | 27 | 360 |
| TEXT2SQL | 9 | 612 |
| WEB | 7 | 372 |

The other three domains had no empty results. An empty result only means that this retrieval policy returned no context. It says nothing about whether the trajectory contains the answer. All 12,222 returned page hits had source references. All 15,117 reference spans matched the corresponding page and rendered turn. Counts include repeated hits or spans across queries.

[summary.json](summary.json) contains the first run, including per-domain totals. A second complete run reproduced every non-timing field, including the ordered output digest. Query latencies (p50 / p95) were 8.56 / 105.81 ms in the first run and 11.95 / 136.62 ms in the second. Timings use the nearest rank over wall-clock durations of the individual ingest and recall calls with three concurrent worker processes on a shared CPU host. They exclude download, database construction, interprocess transfer and source checks. These are observations from this environment, with no controlled comparison.

## Reproduction

Run from the repository root on standard CPython with a compiler, setuptools and SQLite FTS5. The measured engine was based on commit `8c3d4ea624ae8f1200cdfcda9416713450d9bbbd`. The native extension must be available. The synthetic tests are offline. The full run downloads a public file into memory and requires no credentials, inference endpoint or model weights.

```sh
MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace
export PYTHONPATH="$PWD/src:$PWD"
export MEMORY_BOOK_TEXT_BACKEND=native
report=benchmarks/reports/round14-20261216/ama
python -B -m unittest discover -s "$report" -p 'test_*.py'
python -B "$report/run.py" > fresh-summary.json
python - "$report/summary.json" fresh-summary.json <<'PY'
import json, sys
from pathlib import Path
expected, observed = (json.loads(Path(p).read_text()) for p in sys.argv[1:])
for key in ("dataset", "provider", "total", "by_domain", "ordered_output_sha256"):
    if expected[key] != observed[key]:
        raise SystemExit(f"Different result for {key}")
print("Counts and ordered output digest match")
PY
```

## Data boundary and checks

- [AMA-Bench public test release](https://huggingface.co/datasets/AMA-bench/AMA-bench/tree/a5777378066f53229a94557a7b192435cd027909) from the [benchmark authors](https://github.com/AMA-Bench/AMA-Bench). The loader checks the revision, byte count and SHA-256 of `test/open_end_qa_set.jsonl` before parsing. The coordinator checks episode and question ID uniqueness, 12 questions per episode and the declared turn counts. It uses the domain for reporting only.
- Each spawned worker receives only ordered action/observation pairs and question strings. It gets no task descriptions, original identifiers, turn indices, answer fields, question categories or success labels. Each episode gets a new SQLite in-memory database with in-memory temporary storage, the same neutral project/session names and a fixed synthetic timestamp. No trajectory instructions are executed. Only actions and observations enter the index. The questions are used as queries.
- Each action is a user message and its observation a tool message. The adapter marks text and null separately, doubles literal backslashes and escapes NUL as backslash-zero. It preserves line breaks and empty strings. The provider uses adaptive segmentation and the default book strategy with a 2,400-character context budget, at most five hits per query and the result cache disabled.
- For every hit, the driver validates project, session, local turn and message positions, bounds in the turn and stored page, containment in an excerpt span, exact source text in the excerpt and excerpt presence in the response. Any failure stops the run. No question, answer, source excerpt, individual ID or per-query output is written to a report.
- The ordered digest is SHA-256 over the concatenated binary SHA-256 digests of episodes in release order. Each episode hashes one unescaped-Unicode, key-sorted JSON line per query containing the returned context and ordered reference lists. Timings are excluded.
