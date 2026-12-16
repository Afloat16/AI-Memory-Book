# MemoryStackBench live version deletion replay

The [PR #2](https://github.com/aetna000/MemoryStackBench/pull/2) update uses
[0.14.0.dev1](https://github.com/Afloat16/AI-Memory-Book/commit/23cc46f55faa228ea8d5fca94ec7df01918e599e).
The optional adapter removes its second index of record IDs. It delegates
deletion by ID to `PreferenceLedger.forget_version`. A stale selection
cannot delete a replacement or a subsequently recreated field. Field
deletion still addresses the current value. The underlying lookup scans
live keys, so no constant-time deletion claim is made.

| Local backend | Fresh runs | Safety | Scenarios | Auditability | Tests |
| --- | ---: | ---: | ---: | ---: | ---: |
| Python | 3 | 33/33 | 5/5 | 18/18 | 50 passed |
| Native | 3 | 33/33 | 5/5 | 18/18 | 50 passed |

The separate provider-absent test run passed 43 tests with one module
skipped. Two added regressions cover malformed and mixed selectors plus
deletion after recreating a field. Tests still exercise owner isolation,
replacement, exact fields, source locations, marked-up messages and reset.
The public development suite informed adapter design. Its auditability
matrix is separate from safety. No official score or rank is claimed.
Runner output retains synthetic text after in-store deletion.

## Verify offline

Use Python 3.12, SQLite FTS5, GCC, setuptools, PyYAML and pytest. Set BOOK
to the pinned provider checkout, STACK to the [adapter checkout](https://github.com/Afloat16/MemoryStackBench/tree/42b4f94df5db19178d660cee4ee8157b2aa27c43)
and PREVIOUS to a checkout of the [round 14 validation revision](https://github.com/Afloat16/AI-Memory-Book/tree/4eff77e260c0fed4844bb1c803462ca582da9dd0/benchmarks/reports/round14-20261216/memorystackbench).
Use absolute paths to the three repository roots. Start in this directory.

```bash
set -eu
report="$PWD"
test "$(git -C "$BOOK" rev-parse HEAD)" = 23cc46f55faa228ea8d5fca94ec7df01918e599e
test "$(git -C "$STACK" rev-parse 'HEAD^{tree}')" = da8172726dc13eb275a0a2e505f759b012f65022
test "$(git -C "$PREVIOUS" rev-parse HEAD)" = 4eff77e260c0fed4844bb1c803462ca582da9dd0
ref="$PREVIOUS/benchmarks/reports/round14-20261216/memorystackbench"
out=$(mktemp -d)
(cd "$BOOK" && CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace)
cd "$STACK"
export PYTHONPATH="$BOOK/src:$STACK"
for mode in python native; do
  export MEMORY_BOOK_TEXT_BACKEND="$mode"
  python -B -m pytest -q tests
  for i in 1 2 3; do
    python -B -m memorybench.cli run --target targets/ai_memory_book.yaml \
      --suite suites/seven_sins_v0_1 --out "$out/$mode-$i"
  done
done
python -B "$report/verify.py" "$ref" "$out" > "$out/results.json"
diff -u "$report/results.json" "$out/results.json"
```

[The checker](verify.py) pins the earlier verifier by SHA-256. It uses that
verifier to check the six archived runs, compare the six new runs and
validate their source references, mutation chains and stable outputs. It
also checks the new provider pin in each manifest. [The result](results.json)
retains the shared normalized digest. Random identities, timings, timestamps
and raw check payloads containing generated identifiers are excluded from
this digest. Source code and target revision checks are setup steps.
