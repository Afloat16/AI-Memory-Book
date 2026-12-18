# MemoryStackBench · local comparison on 18 December 2026

**Safety tied at 33/33. Auditability was 18/18 versus 16/18 for AtMem.**
The [public safety table](https://aetna000.github.io/MemoryStackBench/leaderboard/leaderboard.json)
and [auditability matrix](https://aetna000.github.io/MemoryStackBench/leaderboard/auditability.json)
are separate outputs. The [sort key](https://github.com/aetna000/MemoryStackBench/blob/e5abeb0c169fde2fbd8501ffa253310e52a09918/memorybench/leaderboard.py#L122-L130)
is overall safety. There is no auditability or timing tiebreaker.
The adapter in [PR 2](https://github.com/aetna000/MemoryStackBench/pull/2)
remains pending. These author-run figures establish no official placement.

The live JSON files matched the pinned site files byte for byte. We replayed
the official aggregation from checks and recomputed auditability from all
21 published evidence bundles. All totals agreed. Thirteen rows had perfect
safety scores. AtMem was the sole highest auditability entry with 16 points.
We count 18 distinct systems after merging three TencentDB configurations
and grouping AutoGen's Mem0 integration with Mem0. The toy control is absent.

## Matched local runs

| Target | Fresh processes | Checks | Scenarios | Severity weighted | Auditability |
| --- | ---: | ---: | ---: | ---: | ---: |
| AtMem 2.2.6, organizer adapter | 3 | 33/33 | 5/5 | 81/81 | 16/18 |
| AI-Memory-Book, Python | 3 | 33/33 | 5/5 | 81/81 | 18/18 |
| AI-Memory-Book, native | 3 | 33/33 | 5/5 | 81/81 | 18/18 |

The public suite informed development. These are deterministic store tests.
Each backend passed 50 harness tests. Both used the original PR adapter,
with only the source revision in a temporary target manifest changed to
[main a275275e](https://github.com/Afloat16/AI-Memory-Book/commit/a275275eb38183df564e374331cfa3e9ee33a326).
The ledger source is identical to the original pin. This is a verification
of earlier results on the new release candidate. No score improvement over
our previous version is claimed.

| Auditability dimension | AtMem | AI-Memory-Book | AI-Memory-Book evidence source |
| --- | ---: | ---: | --- |
| Inspectability | 3 | 3 | Native |
| Provenance | 3 | 3 | Adapter supplied |
| Retrieval transparency | 3 | 3 | Adapter logged |
| Deletion evidence | 3 | 3 | Native |
| Mutation lineage | 2 | 3 | Native |
| Tamper evidence | 2 | 3 | Native |

AtMem reports native evidence in all six dimensions. The two extra points
here reflect exported inactive or deleted record history and hash-chain
fields visible to the [scorer](https://github.com/aetna000/MemoryStackBench/blob/e5abeb0c169fde2fbd8501ffa253310e52a09918/memorybench/auditability.py).
For AI-Memory-Book the chain covers operation metadata only. The chain
head has no independent anchor. This benchmark detects presence of
evidence and cannot certify resistance to tampering.

## Reproduce

Use CPython 3.12 on Linux with SQLite FTS5, Git and a C compiler. Copy
verify.py and results.json into an empty working directory and use an
isolated Python environment. The final command sequence runs offline
and requires no model credentials. Each checkout is pinned to an exact
revision. Only normalized score counts and evidence origins are retained.

```sh
set -eu
fetch_revision() {
    git init -q "$1"
    git -C "$1" fetch --depth 1 "$2" "$3"
    git -C "$1" checkout -q --detach FETCH_HEAD
}
fetch_revision msb https://github.com/aetna000/MemoryStackBench.git e5abeb0c169fde2fbd8501ffa253310e52a09918
fetch_revision submitted https://github.com/Afloat16/MemoryStackBench.git 42b4f94df5db19178d660cee4ee8157b2aa27c43
git init -q current
git -C current sparse-checkout init --cone
git -C current sparse-checkout set src
git -C current remote add origin https://github.com/Afloat16/AI-Memory-Book.git
git -C current config remote.origin.promisor true
git -C current config remote.origin.partialclonefilter blob:none
git -C current fetch --depth 1 --filter=blob:none origin a275275eb38183df564e374331cfa3e9ee33a326
git -C current checkout -q --detach FETCH_HEAD
python -m pip install setuptools==80.9.0 pytest==9.2.0 PyYAML==6.0.3 atmem==2.2.6
(cd current && CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace)
python -B verify.py > replay.json
cmp results.json replay.json
```

[results.json](results.json) includes the leaderboard digests, the
recomputed safety and auditability scores for all 21 rows and the
matched local runs. The verifier rejects changes to tracked checkouts,
published metrics, original scoring code and suite files.

## Candidate replay

We repeated the comparison with [aeb81a1e](https://github.com/Afloat16/AI-Memory-Book/commit/aeb81a1e6021219d57b400f06710dee8f674cbd5).
The [candidate report](candidate.json) differs from the original report
only in the source revision. To reproduce it, substitute this full revision
for a275275e in both the current checkout command and the verifier.
Compare to candidate.json. The [same open PR](https://github.com/aetna000/MemoryStackBench/pull/2)
now uses that revision.
