# Bench'd local adapter replay

The [patch](adapter.patch) adds an optional adapter, registry entry, documentation
and tests. It leaves the upstream runner, fixtures, scoring and signing intact.
Both text backends reproduced all 60 public checks from the
[original receipts](https://github.com/Afloat16/AI-Memory-Book/tree/8c3d4ea624ae8f1200cdfcda9416713450d9bbbd/benchmarks/reports/round13-20261216/benchd).
These are author-run development results. No official rank or overall score is claimed.

| Public task | Python | Native | Distinct queries |
| --- | ---: | ---: | ---: |
| Knowledge Retrieval | 20/20 | 20/20 | 20 |
| Knowledge Scale | 15/15 | 15/15 | 5 |
| Reliability | 21/25 | 21/25 | 25 |

Both runs passed adapter validation and 36 tests. Each had zero pending checks
and zero adapter errors. Scale repeats five prompts at 10, 50 and 100 pages.
The CLI displays per-task pass rates. Both aggregate fields remain null because
the aggregator covers different dimensions. The package reports 0.3.0 and
the receipts record runner 0.1.0. Local signatures establish manifest integrity
relative to the supplied keys. They confer no organizer approval.

Public examples informed development. Substring matches can pass incomplete
answers. Reliability checks positive indicators and can miss contradictions.
Two stale-state questions led to abstentions (`stale_001`, `stale_007`), one
to an unrelated excerpt (`stale_002`) and one to a superseded value (`stale_005`).
The adapter reads user turns in order and ignores timestamps and metadata.
Recognized erasure requests clear **all** notes for the item. The harness
retains its input traces. Only use disposable synthetic data.

## Reproduce offline

Start in this report directory. Set `BOOK` and `HARNESS` to the absolute paths
of clean, disposable [provider](https://github.com/Afloat16/AI-Memory-Book/tree/8c3d4ea624ae8f1200cdfcda9416713450d9bbbd)
and [harness](https://github.com/benchdai/harness/tree/bd4824fe5efc095151115c45219c1ef0baa88132)
checkouts. The run used CPython 3.12.16, SQLite 3.55.0 with FTS5, GCC,
Click 8.5.1, PyNaCl 1.6.2, Requests 2.34.2, pytest 9.2.0, setuptools 84.2.1
and wheel 0.48.0. Use a prepared environment. No API key or model is needed.

```bash
set -eu
report="$PWD"
ref="$BOOK/benchmarks/reports/round13-20261216/benchd"
out=$(mktemp -d)
test "$(git -C "$BOOK" rev-parse HEAD)" = 8c3d4ea624ae8f1200cdfcda9416713450d9bbbd
test "$(git -C "$HARNESS" rev-parse HEAD)" = bd4824fe5efc095151115c45219c1ef0baa88132
git -C "$HARNESS" apply --index "$report/adapter.patch"
test "$(git -C "$HARNESS" write-tree)" = 76b2aaa55eb8957dd48d641266505f384f470581
(cd "$BOOK" && CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace)
cd "$HARNESS"
export PYTHONPATH="$BOOK:$BOOK/src:$HARNESS"
for backend in python native; do
    export MEMORY_BOOK_TEXT_BACKEND="$backend"
    python -m benchd_harness.cli adapter validate ai-memory-book
    python -m pytest -q
    for task in knowledge-retrieval-v1 knowledge-scale-v1 reliability-v1; do
        python -m benchd_harness.cli run -a ai-memory-book -b "$task" --no-judge --out "$out/$backend/$task"
    done
done
python "$report/verify.py" "$ref" "$out/python" "$out/native" > "$out/results.json"
diff -u "$report/results.json" "$out/results.json"
```

For a receipt-only check use `python verify.py "$ref"` in this directory and
compare stdout with [results.json](results.json). [The checker](verify.py)
validates the SHA-256 digest, local Ed25519 signature on its hex string and
summary counts. It compares system, benchmark, runner, scores, summary and all
ordered trace fields except `trace_id` and `latency_ms`. Each fresh run has
its own key, timestamps and run ID. The checker never rewrites receipts.

<details>
<summary>Bench'd harness license for upstream material in the patch and receipts</summary>

```text
MIT License

Copyright (c) 2026 benchdai

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

```

</details>
