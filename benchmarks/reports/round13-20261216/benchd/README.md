# Bench’d public development results

The project can now run three self-contained deterministic tests from
[benchdai/harness at bd4824fe](https://github.com/benchdai/harness/tree/bd4824fe5efc095151115c45219c1ef0baa88132).
The unchanged public runner, benchmark loaders, scorer and signer ran locally,
with Python 3.12.16 and the native backend of AI-Memory-Book at
`d9e7fc611f7f178935aab23baa87c9dd0508cb58` plus this opt-in adapter.
There were no paid calls or language models. These are author-run
public-set pass counts. They establish no overall score, official verification,
private performance or rank.

| Complete built-in set | Native first excerpt | Note policy | Lost | Pending / errors |
| --- | ---: | ---: | ---: | ---: |
| [Knowledge Retrieval](knowledge-retrieval-v1/run_55c1f6c8692d/manifest.signed.json) | 15/20 | 20/20 | 0 | 0 / 0 |
| [Knowledge Scale](knowledge-scale-v1/run_08f44f6b84ea/manifest.signed.json) | 15/15 | 15/15 | 0 | 0 / 0 |
| [Reliability](reliability-v1/run_8e0f7e603d5e/manifest.signed.json) | 11/25 | 21/25 | 0 | 0 / 0 |

The paired control uses identical ingestion, resets, erasure, role policy,
candidate retrieval and no-hit message. It returns the first excerpt. See
[all paired rows](paired.json) and [the comparison](compare.py). A separate
fresh rerun of both arms on each text backend matched all paired responses and
scores across the two backends. Neither dataset nor score logic was changed.
The policy was developed on these public examples, including intermediate
failed trials. The results are descriptive. Knowledge Scale repeats the same
five questions across 10, 50 and 100 pages, with all target documents at the
front. Its 15 checks represent only five distinct prompts.

## What the adapter does

[NoteMemory](../../../benchd_adapter.py) ingests user messages in stream order
as individual sessions. It ignores assistant and system messages, timestamps
and metadata. User erasure requests matching a narrow English pattern clear
the **entire disposable index**. This intentionally over-deletes and misses
unrecognized phrasings. This policy is unsuitable for a persistent archive.
The original public inputs remain in the upstream evaluation traces.

One ordinary relevance call yields up to five candidates within the default
2,400-character context budget. The query must overlap the body, excluding
role boilerplate. Case-marked names and numeric words must be present. In
their absence the body must match at least half the remaining terms. A later
candidate with a change cue and shared subject terms can displace the first
eligible one. Parallel sentences can narrow to one source sentence. The
response is one excerpt or an explicit abstention. The adapter reads no item
IDs, dataset names, labels, hints or expected answers. Alias resolution,
pronoun following, multi-note synthesis and authoritative conflict resolution
remain unsupported. A shared generic word can still admit a distractor.

## Reading the receipts

- Each linked file is the original runner output, including the public
  synthetic fixture histories. Local Ed25519 signatures authenticate these
  files only. The adapter and [runner](../../../benchd_run.py) never upload
  data. The optional harness is isolated from the package and ordinary tests.
- The [audit](audit.json) checks file and manifest hashes, CLI signature,
  exact benchmark items, unmodified deterministic scores, errors and totals.
  The harness package advertises 0.3.0 but its runner records 0.1.0. Its
  manifest builder aggregates only recall, temporal and reasoning. These
  three sets use other dimensions, so **both overall fields are null**.
  The CLI computes pass percentages from traces and displays unknown system
  and benchmark labels because it reads deprecated flat fields. The signed
  nested fields identify the adapter and set.
- The upstream CLI and submit command verify the signature on the SHA-256
  hex string. The separate upstream `verify_json` function verifies the
  canonical payload directly and returns false on all three files. This
  discrepancy remains visible in the audit. No signatures were rewritten.
- Upstream exact matching accepts substrings, so a passing response need
  not be a complete answer. Reliability checks positive keywords, without
  rejecting trap keywords. A separate raw substring inspection flags two
  rows. A passed negative statement in stale_004 still contains the attribute
  it denies. Failed stale_005 returns a superseded book. The other misses
  are stale_001, stale_002 and stale_007. Current-state recall remains
  weak on indirect updates. The five erasure passes do not prove fine-grained
  deletion or protection of unrelated memories.

## Reproduce

Start in this checkout with a fresh Python 3.12 environment, a C compiler
and SQLite FTS5. Use a separate sibling checkout for the upstream harness.

```sh
git clone https://github.com/benchdai/harness.git ../benchd
git -C ../benchd checkout bd4824fe5efc095151115c45219c1ef0baa88132
python -m pip install setuptools click==8.5.1 pynacl==1.6.2 requests==2.34.2
CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace
export PYTHONPATH="$PWD/src:$PWD:$PWD/../benchd"
export MEMORY_BOOK_TEXT_BACKEND=native
report=benchmarks/reports/round13-20261216/benchd
python -m unittest discover -s tests -p 'test_benchd*.py'
python -m benchmarks.benchd_run "$report" --audit-only
for file in "$report"/*/*/manifest.signed.json; do
    python -m benchd_harness.cli verify "$file"
done
python -m benchmarks.benchd_run ../fresh-benchd-run
python "$report/compare.py" ../fresh-native.json
MEMORY_BOOK_TEXT_BACKEND=python python "$report/compare.py" ../fresh-python.json
```

The run command requires a new output directory. By default its signing key
stays in memory. Run IDs, keys, timestamps, signatures and latency vary.
Compare paired rows, excluding the backend label.
