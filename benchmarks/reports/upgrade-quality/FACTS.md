# Fact selection for single-valued notes

Use this optional profile in one authorized project when session dates
represent the order of revisions. Keep qualifiers such as site or environment
in each key. For example, if a later note says `Quarry owner: Jamie Gray.`
after `Quarry owner = Dale Hunt.`, the query below should return the
later note with its native citation.

```python
from memory_book.fact_recall import recall

result = recall(book, "Who is the Quarry owner?", project="sites", limit=1)
print(result["context"])
```

The corresponding CLI option is `--fact-recall`. The profile makes one
`current_snapshot` search with internal allowances of at least 16 hits and
9,600 characters. It groups short user assignments by exact key, supports
multiword values and several English and Chinese update forms, and checks
quoted phrases, compound identifiers and consecutive title-case names in
excerpts. Exact key matches have priority when all candidates are parsed
bindings. Selecting only part of a recognized latest-date conflict clears
the context. Output stops at the first block that would exceed the caller's
limit or character budget. This can return less evidence and adds search
work. Inspect `fact_selection`, `literal_anchor` and `snapshot_exclusions`
when present. Native diagnostics refer to the underlying search.

Use ordinary recall for multi-valued keys, history, conversation and
indirect evidence. Historical and comparison cues bypass the additional
assignment selection. Filters can lose aliases, treat ordinary modifiers
as names, conflate identical keys in different tasks, or miss a revision
outside the pool. An empty result establishes no archive-wide absence.

## Local development checks

[Handwritten probes](notes_check.py) share 35 one-message notes. Each
question specifies required source indices and any excluded indices.
A missing-answer probe requires both the results and context to be empty.
The script verifies original message text, source identity, visible citations
and output limits. The same 28 questions ran independently under session,
turn and adaptive segmentation, with identical [results](notes.json) on
Python and native backends. Repeated modes do not add independent examples.
All cases are development data selected to exercise this feature.

| Group | Default | Current snapshot | Fact selection |
| --- | ---: | ---: | ---: |
| Updated assignments | 0/8 | 0/8 | 8/8 |
| Single-result limit | 1/5 | 1/5 | 5/5 |
| Missing subjects | 0/5 | 1/5 | 5/5 |
| History | 3/3 | 3/3 | 3/3 |
| Other controls | 3/5 | 5/5 | 5/5 |
| Changes expressed in prose | 0/2 | 0/2 | 0/2 |
| Total | 7/28 | 10/28 | 26/28 |

The last two probes retain both the newer correction and obsolete text.
A move and a withdrawal in free prose have no recognized binding.

[ADEBench public Core](public.json) used a fresh native store for each
profile and set. Each row shows points out of 55. These are local checks
on exposed data. They confer no official score or ranking.

| Public set | Default | Current snapshot | Fact selection |
| --- | ---: | ---: | ---: |
| quick | 37.9 | 50.2 | 50.2 |
| public2 | 38.8 | 53.3 | 53.3 |

The [local profiles](ade_profiles.py) change the provider lookup and
disclose it in health metadata. Import, writes, text rendering and scoring
use the upstream code. Each run measured all four Core sections and checked
the source export after cleanup. The updated profile still fails one quick
door check and one time check per set. Write-back is diagnostic only.
An earlier prototype scored 52.3 on public2 after excluding indirect
evidence for a compound identifier. Name-based narrowing now requires the
literal to occur in a recognized declaration key. The public sets informed
development and provide no estimate of private performance.

## Reproduction

From the provider root with Python 3.12, GCC and setuptools, use an
[ADEBench checkout at 02784f2b](https://github.com/adecubed/adebench/tree/02784f2b66ee4b1632850fd0142fa6c64c5ccaac)
and a new output path for the full per-run logs and reports.

```sh
CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace
report=benchmarks/reports/upgrade-quality
for backend in python native
do
  PYTHONPATH=src MEMORY_BOOK_TEXT_BACKEND="$backend" python -B -m unittest tests.test_fact_recall
  PYTHONPATH=src MEMORY_BOOK_TEXT_BACKEND="$backend" python -B "$report/notes_check.py"
done
python -B "$report/public_check.py" /path/to/adebench /new/output
```
