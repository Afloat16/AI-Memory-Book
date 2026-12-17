# PrecisionMemBench public development runs

These are local tests of the public fixtures. The [submission rules](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/SUBMITTING.md) reserve official evaluation and publication for the maintainers. [PR 22](https://github.com/tenurehq/precisionMemBench/pull/22) supplies a wrapper. Nothing here establishes a rank.

| Revision | Single turns | Active / structural / empty passes | Session turns | Session active / structural / empty passes |
| --- | --- | --- | --- | --- |
| [Previous wrapper](https://github.com/Afloat16/precisionMemBench/tree/7978822648a3074883db9d306a36d086603acbe0/wrappers/ai-memory-book) | 52/77 | 30 / 15 / 7 | 3/12 | 2 / 0 / 1 |
| [Updated wrapper](https://github.com/Afloat16/precisionMemBench/tree/02b2716b3d3c95275d293bce63e6e8e76906dcdb/wrappers/ai-memory-book), each of three fresh runs | 77/77 | 43 / 25 / 9 | 12/12 | 11 / 0 / 1 |

The session suite has two AVA tests and twelve scored turns. Mean precision and recall were both 1 on each final suite. Mean turn drift was zero. The prior control was run again after the candidate under the same protocol and dependency pins. The host was shared, so latency varies. [results.json](results.json) records the inputs, aggregate scores and raw report and TAP digests. Raw cases are omitted.

The [provider](https://github.com/Afloat16/AI-Memory-Book/blob/ec51cade7a953f55f40c7a528c7c5184dcf6d9bf/docs/named-recall.md) searches a small authorized project export using leading names, symbols and labels attested in the notes. Public examples informed the spelling and English status rules. The results measure exposed development data. They do not establish performance on unseen queries, other languages or large archives. The service queues operations before dispatching work to threads. The upstream session runner starts an alias update without awaiting completion. During development before queuing, one run scored 11/12 and another 12/12. Concurrent requests can still arrive in either order.

## Reproduction

Use a fresh checkout of tenurehq/precisionMemBench at 61a712a1754e7d27b6dee42da32a2c214b003ece and a separate checkout of either wrapper revision. Use Node 24.22.3 and run `npm ci` in the clean benchmark checkout. In a Python 3.12.16 environment, install the wrapper's 13 locked wheels. Set `WRAP` to the absolute wrapper directory, `SOURCE` to a new provider download directory, `UP` to the clean checkout, and `OUT` to a new output directory. Each invocation uses a fresh archive. These runs used verified source files exported from Git. The wrapper can also fetch the pinned bytes. Docker was unavailable and the image build remains untested.

```bash
python -m pip install --no-deps --require-hashes --only-binary=:all: -r "$WRAP/requirements.lock"
python -m pip check
python "$WRAP/fetch_source.py" "$SOURCE"
export PYTHONPATH="$SOURCE/src:$WRAP" MEMORY_BOOK_TEXT_BACKEND=python PYTHONDONTWRITEBYTECODE=1
python -m unittest discover -s "$WRAP/tests"
python "$WRAP/run_official.py" prepare --upstream "$UP" --output "$OUT"
python -m uvicorn ai_memory_book_service:create_app --factory --host 127.0.0.1 --port 8080 >"$OUT/server.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
sleep 2
status=0
python "$WRAP/run_official.py" run --upstream "$UP" --output "$OUT" || status=$?
kill "$pid"
wait "$pid" || true
trap - EXIT
python "$WRAP/run_official.py" verify --upstream "$UP" --output "$OUT" --service-log "$OUT/server.log" || exit 1
exit "$status"
```

The controller invokes both upstream AVA suites with reseeding. A failing assertion remains a measured failure even when the verification of completeness succeeds. For repeats on the same prepared checkout, copy the protocol snapshot, coverage and bundle verification JSON files to a new output directory and restart from the service launch.

## Additional regression check

On [MemoryStackBench](https://github.com/Afloat16/MemoryStackBench/tree/42b4f94df5db19178d660cee4ee8157b2aa27c43), only the target manifest revision changed locally to ec51cade7a953f55f40c7a528c7c5184dcf6d9bf. With the same provider source on PYTHONPATH, the existing preference ledger passed 33/33 checks on seven_sins_v0_1 including 5/5 deletion checks. The separate evidence matrix scored 18/18. This test exercises the ledger independently of the new named lookup.
