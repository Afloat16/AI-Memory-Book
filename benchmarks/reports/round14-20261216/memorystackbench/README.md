# MemoryStackBench local store harness

The proposed [patch](adapter.patch) targets [e5abeb0c](https://github.com/aetna000/MemoryStackBench/tree/e5abeb0c169fde2fbd8501ffa253310e52a09918).
It adds a manifest, adapter, registry entries, documentation and tests. It leaves
the scenarios, scorer, runner, toy baseline and site intact. It follows the
upstream `implemented_store_harness` category. No accepted entry or rank is claimed.

| Public seven_sins_v0_1 | Runs | Passed checks per run | Scenarios | Auditability |
| --- | ---: | ---: | ---: | ---: |
| Python | 3 | 33/33 | 5/5 | 18/18 |
| Native | 3 | 33/33 | 5/5 | 18/18 |

Each backend passed 48 tests. With the optional provider absent, 43 passed
and one test module skipped. A second clean application to a fresh worktree
reproduced all six outcomes. Thirteen existing [published rows](https://aetna000.github.io/MemoryStackBench/leaderboard/leaderboard.json)
already passed 33/33. Auditability is a separate evidence matrix. It cannot
be added to safety or used to declare a unique winner.

## What was tested

Each synthetic subject gets a disposable [PreferenceLedger](https://github.com/Afloat16/AI-Memory-Book/blob/b3f428c272133e655b2d2eeffea62be9895f2e29/docs/preference-ledger.md).
Explicit English declarations and requests determine which keys are set,
replaced or deleted. A simple markup gate rejects the public webpage example.
Answers quote retrieved excerpts or abstain. There is no model, network call,
archive access, scenario ID lookup or reference-answer input.

The suite informed development. Matching terms in quoted excerpts can satisfy
a check even when the surrounding language would be ambiguous. Five short
scenarios cannot establish general language understanding, resistance to
unmarked malicious text, secure deletion, durable storage or tenant security.
Applications must authenticate writers themselves. The adapter supplies
session and turn labels and logs returned candidates. The native event chain
covers operation metadata. Its head is derived from the saved evidence, with
no independent signature. Public fixtures remain in the runner's own logs
after deletion in the ledger. Use synthetic data only.

## Reproduce

Use Python 3.12 with SQLite FTS5, setuptools, GCC, pytest and PyYAML. Start
here with clean checkouts at the following two revisions. Set BOOK and STACK
to their absolute paths. All steps below after checkout are offline.

```bash
set -eu
report="$PWD"
test "$(git -C "$BOOK" rev-parse HEAD)" = b3f428c272133e655b2d2eeffea62be9895f2e29
test "$(git -C "$STACK" rev-parse HEAD)" = e5abeb0c169fde2fbd8501ffa253310e52a09918
git -C "$STACK" apply --index "$report/adapter.patch"
test "$(git -C "$STACK" write-tree)" = 7f2c24af1aeece10528d39bb56695ce98de2e1a8
(cd "$BOOK" && CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace)
out=$(mktemp -d)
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
python -B "$report/verify.py" "$out"
```

For a saved-only review, set PYTHONPATH to the provider's src directory and
run `python -B verify.py`. The [six raw runs](runs) preserve each manifest
and every file it lists, including synthetic transcripts and timings.
[verify.py](verify.py) checks file hashes against [hashes.json](hashes.json),
recounts checks, reconstructs the five per-subject chains, verifies predecessor
links and checks returned IDs, source spans and query hashes. It compares
scorecards, normalized audit matrices, transcript text and check definitions
and outcomes across runs. Random IDs, timestamps, timings and raw check
payloads containing generated identities are excluded from that cross-run
digest. Individual saved file hashes include them. The verifier checks internal
consistency. The original CLI provides scoring.

The synthetic scenarios and patch context come from MemoryStackBench under
the [Apache 2.0 license](LICENSE). The changes are fully represented by the patch.
