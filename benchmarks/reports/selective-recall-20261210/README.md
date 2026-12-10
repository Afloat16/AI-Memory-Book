# Selective recall evaluation, 10 December 2026

**Keep native recall as the default.** The guarded policy reduced total context
by 11.20% on the holdout, but lost the buffer capacity in a question that also
asked about a timeout. Native retrieval returned both facts. The candidate
also failed the development requirement to preserve every required source.

This is a local retrieval study using authored examples. It measures the
evidence passed to a reader. No answer model, external judge or leaderboard
participated.

## Decision and scope

The [frozen configuration](candidate-freeze.json) pins the selected
`guarded_aspect_frontier` policy from
[selective_recall.py](../../../src/memory_book/selective_recall.py).
The development driver used the native implementation from
[`856775d4`](https://github.com/Afloat16/AI-Memory-Book/tree/856775d4e0d7fde81fb7ccc922b9922dff2cdd7f)
plus the new experimental module. The exact files are identified by their
hashes inside each archive. The earlier
[lexical frontier](../../../src/memory_book/precision_recall.py) is called v1 below.

The aspect policy keeps snippets with maximal query word coverage for at
least one explicitly separated part of the question. Its guarded variant
also protects new numerical values and explicit negative or withdrawal
language. Both choose a subset of one native response in its original order.
They cannot add a missing source or determine which claim is authoritative.

The protocol selected between the two new policies on development cases.
It prioritized complete questions, then full source coverage, then macro
precision. Replacing native recall also required fewer irrelevant sources,
no new false positives on missing evidence and no loss of complete questions
or required sources. The guarded policy won the candidate comparison and
failed the replacement criteria. The separate holdout was fixed before
evaluation and kept out of candidate development. The candidate was frozen
before its holdout run. Prior exposure to public PrecisionMemBench reports
is documented in the freeze.

## Development

Each of the 22 questions used at most five results and 2,400 characters.
Eighteen questions required a total of 25 complete source documents. Four
tested empty or missing evidence. Precision is the mean of per-question
fractions of returned identities on the relevant list, across the 19
questions with nonempty output for each method.

| Method | Complete questions | Whole documents | Irrelevant sources | Macro precision | Correct empty outputs | Warm mean, ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Native | 18/18 | 25/25 | 34 | 0.4088 | 3/4 | 0.352 |
| v1 | 9/18 | 11/25 | 11 | 0.4474 | 3/4 | 0.426 |
| Aspect | 13/18 | 20/25 | 11 | 0.5921 | 3/4 | 0.445 |
| Guarded | 17/18 | 24/25 | 13 | 0.6447 | 3/4 | 0.460 |

In `known_plain_word_loss`, a guide mentioned every word in the question
but omitted the entrance location. Guarded recall kept that description
and removed the only source identifying the east courtyard. Numerical
and negative statements can also pass the guards when unrelated.

One process used in-memory SQLite. The driver logged 88 warmups and 528
timed calls with rotating method order, checking each payload against its
warmup after removing top-level latency. Repetition measures local timing
variation and does not increase the number of independent questions.

## Separate holdout

The [fixture](../../fixtures/selective-recall-holdout-20261210.json) contains
50 sessions and 54 annotated ranges. Reuse across questions yields 57
required range occurrences for 40 answerable questions. Eight questions
have no evidence. The limit stayed at five results. The preset character
budgets were 1,200 for 46 questions, 320 for one and 1,600 for one.

| Method | Complete questions | Full ranges | Citations outside allowed ranges / all | Correct empty outputs | Total context characters |
| --- | ---: | ---: | ---: | ---: | ---: |
| Native | 40/40 | 57/57 | 128/184 | 1/8 | 32,807 |
| v1 | 32/40 | 40/57 | 61/101 | 1/8 | 17,957 |
| Guarded | 39/40 | 56/57 | 114/169 | 1/8 | 29,134 |

The [scorer](../../selective_recall_validation.py) requires every original
character in each required range. It counts a cited message once per
question and flags it if no cited portion overlaps an allowed range. That
count depends on the annotations and differs from the development document
metric. Empty output requires both an empty context and zero results.
All 144 responses passed checks on project, source coordinates, text,
context assembly and budget. Those checks establish fidelity of the
returned material even when a required fact is absent.

In `holdout-43`, the scheduler timeout was 17 milliseconds and the buffer
capacity was 17 items. Guarded recall discarded the latter (`evidence-049`).
The same numeral can denote two independent quantities. The guarded policy
recovered 16 required ranges compared with v1 but still lost one compared
with native. All three methods returned context on seven of eight questions
without evidence. These small authored samples support neither a population
estimate nor a claim of reliable abstention.

## Inspect and reproduce

Use the repository root of a clean checkout with LF source files and
Python 3.12 with SQLite FTS5. The holdout run recorded Python 3.12.16 and
SQLite 3.53.1. The archives contain the original bytes under paths relative
to `.artifacts/`. Entries use sorted names, fixed timestamps and DEFLATE.

| Archive | Contents | SHA-256 |
| --- | --- | --- |
| [development.zip](development.zip) | 97 hashed files and their manifest, including the driver, cases, responses, timings and test log | `e1d6bb450168f2fa6c2bad514cb2a9d2b0dbfe01ec46f03ba3415e199668f67a` |
| [holdout.zip](holdout.zip) | Five hashed files including page snapshots and raw responses, plus the manifest and audit receipt | `54841dd7a0b66866e085c2e827e1763704ccfe0810d9146a2ba038a29148b5db` |

Restore both sets into unused directories, verify the original manifests
and recompute every holdout score without running retrieval.

```sh
python - <<'PY'
import hashlib, json, zipfile
from pathlib import Path

report = Path("benchmarks/reports/selective-recall-20261210")
root = Path(".artifacts")
for filename, directory, manifest, digest in [
    ("development.zip", "selective-development", "artifact-manifest.json",
     "e1d6bb450168f2fa6c2bad514cb2a9d2b0dbfe01ec46f03ba3415e199668f67a"),
    ("holdout.zip", "selective-holdout/run-001", "manifest.json",
     "54841dd7a0b66866e085c2e827e1763704ccfe0810d9146a2ba038a29148b5db"),
]:
    archive = report / filename
    target = root / directory
    if target.exists() or hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
        raise SystemExit(f"Existing target or changed archive for {filename}")
    with zipfile.ZipFile(archive) as bundle:
        bundle.extractall(root)
    entries = json.loads((target / manifest).read_bytes())
    entries = entries.get("files", entries)
    for name, expected in entries.items():
        if hashlib.sha256((target / name).read_bytes()).hexdigest() != expected:
            raise SystemExit(f"Digest mismatch for {name}")
    print(filename, len(entries), "verified")
PY
python benchmarks/selective_recall_validation.py --audit .artifacts/selective-holdout/run-001
```

For a fresh measurement, the development driver derives the source root
from its directory. Keep the copy directly under `.artifacts/` and give
each run an unused output path. Compare evidence counts across runs.
Timing, environment and run metadata will vary.

```sh
set -e
mkdir .artifacts/development-replay
for file in compare.py protocol.json development-cases.json
do
    cp ".artifacts/selective-development/$file" .artifacts/development-replay/
done
export PYTHONPATH=src:.
export MEMORY_BOOK_TEXT_BACKEND=python
export PYTHONDONTWRITEBYTECODE=1
python .artifacts/development-replay/compare.py
python benchmarks/selective_recall_validation.py \
    --candidate-freeze .artifacts/selective-development/candidate-freeze.json \
    --output-dir .artifacts/selective-holdout/replay
```
