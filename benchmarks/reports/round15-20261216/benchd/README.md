# Bench'd paired public replay

| Task | Distinct queries | 0.13.0+notes.1 | 0.14.0.dev1+notes.2 |
| --- | ---: | ---: | ---: |
| Knowledge Retrieval | 20 | 20/20 | 20/20 |
| Knowledge Scale | 5 | 15/15 | 15/15 |
| Reliability | 25 | 21/25 | 25/25 |

These are author-run public development measurements. Five Knowledge Scale
queries appear at three sizes. The harness produced no verified or nuance
overall on these tasks. No judge, paid service, official score or ranking
was involved.

All four changed answers came from stale-state cases. They now quote the
speaker's stated relocation, a confirmed employment start, a new title after
a named completion and an adoption statement. The other 56 raw responses
were unchanged. Each response was a direct user substring or an abstention.
The benchmark uses lexical indicators, so a pass cannot establish complete
understanding, absence of contradictions or robust privacy guarantees.
The public cases informed policy development. Independent authored controls
include negation, hypothetical changes, unmatched organizations, first-person
versus third-party declarations, different media, incomplete candidate
pools, reset and quoted deletion instructions.

The [provider](../../../../src/memory_book/ordered_notes.py) uses a bounded
native lexical search with a small English grammar in the order notes
arrive. Unsupported phrasing or incomplete retrieval can hide updates.
The adapter interprets a recognized deletion command as a reset of the
**entire** in-memory item, even unrelated notes. The harness keeps user
text in traces. Use only disposable synthetic inputs. The underlying SDK
treats command text as data. See [usage and limits](../../../../docs/ordered-notes.md).

## Reproduce

Set HARNESS to the absolute path of [the adapter in PR #7](https://github.com/Afloat16/harness/tree/65371188123d04fd06ec62040730a8a997485f75).
Set CONTROL to a clean checkout of [the original provider](https://github.com/Afloat16/AI-Memory-Book/tree/8c3d4ea624ae8f1200cdfcda9416713450d9bbbd).
Set CANDIDATE to the release candidate checkout containing this report and
the new adapter. Use a prepared Python 3.12 environment with SQLite FTS5,
GCC, setuptools, pytest and the harness dependencies, including PyNaCl.
Start in this report directory. These commands run locally after setup.

```bash
set -eu
report="$PWD"
out=$(mktemp -d)
test "$(git -C "$HARNESS" rev-parse HEAD)" = 65371188123d04fd06ec62040730a8a997485f75
test "$(git -C "$CONTROL" rev-parse HEAD)" = 8c3d4ea624ae8f1200cdfcda9416713450d9bbbd
cd "$HARNESS"
for version in CONTROL CANDIDATE; do
    provider=${!version}
    (cd "$provider" && MEMORY_BOOK_BUILD_NATIVE=1 CC=gcc python setup.py build_ext --inplace)
    for mode in python native; do
        export PYTHONPATH="$provider/src:$provider:$HARNESS" MEMORY_BOOK_TEXT_BACKEND="$mode"
        python -B -m benchd_harness.cli adapter validate ai-memory-book
        python -B -m pytest -q
        for task in knowledge-retrieval-v1 knowledge-scale-v1 reliability-v1; do
            dest="$out/$version-$mode/$task"
            python -B -m benchd_harness.cli run -a ai-memory-book -b "$task" --no-judge --out "$dest"
            python -B -m benchd_harness.cli verify "$dest"/*/manifest.signed.json
        done
    done
done
for mode in python native; do
    python -B "$report/verify.py" "$out/CONTROL-$mode" "$out/CANDIDATE-python" "$out/CANDIDATE-native" > "$out/$mode.json"
    diff -u "$report/results.json" "$out/$mode.json"
done
```

Each backend passed 36 harness tests per provider. The candidate also passed
33 note tests per backend. [verify.py](verify.py) checks the signed manifest
digest, local Ed25519 signature over its hexadecimal string, complete scoring,
matching inputs, source containment and paired trace changes. Local signatures
attest consistency with the included keys. They carry no organizer approval.
[The comparison](results.json) retains a digest over the system, benchmark,
harness, task scores, summary and all ordered traces excluding generated
trace IDs and latency. Public fixture contents, local signing keys and
machine-specific timings are excluded from the published report.
