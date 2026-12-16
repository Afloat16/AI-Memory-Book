# Round 13 · Public retrieval evaluation, 16 December 2026

[Provider source](https://github.com/Afloat16/AI-Memory-Book/commit/49d37db58b62ff2ef0e165b1b4e89fa4419a7ddb) builds on main after #14, #15 and #16.
All numbers below come from local public runs. No paid model calls, private runs or
organizer-confirmed ranks. [Submission and eligibility review in Chinese](STATUS.zh-CN.md).

## Find current settings without changing the archive

Use the opt-in snapshot on one project's short English declarations, where
a newer statement of the same field ordinarily supersedes an older one.

```sh
memory-book --db ./notes.db recall "Which channel does Relay use?" --project operations --current-snapshot --json
```

```python
from memory_book import MemoryBook
from memory_book.current_snapshot import recall

with MemoryBook("notes.db") as book:
    result = recall(book, "Which channel does Relay use?", project="operations")
    print(result["context"])
    print(result.get("snapshot_exclusions", {}))
```

Read the warnings and `literal_anchor` diagnostics as well. A missing name
can suppress a valid alias. Session times may reflect the write time, and
the latest session need not be authoritative. The filter sees only the
native result pool. For history, multi-valued fields, or exact occurrences,
use ordinary recall. Returned source spans are preserved. Neither the
database format nor default behavior changes.

## ADEBench

The [official evaluator](https://github.com/adecubed/adebench/tree/02784f2b66ee4b1632850fd0142fa6c64c5ccaac)
ran two separate comparisons. Each cell used three fresh databases per arm.
All three trials in each cell agreed. The two comparisons expose the same
questions and cannot be treated as independent validation sets.

| Public Core, out of 55 | quick | public2 |
| --- | ---: | ---: |
| Default recall on the updated adapter | 37.9 | 38.8 |
| Current snapshot on the updated adapter | 50.2 | 53.3 |
| Earlier literal anchors in the development comparison | 40.4 | 43.5 |
| Current snapshot in the development comparison | 50.2 | 53.3 |

[Direct comparison](ade/reference-pair/comparison.json) · [Adapter and original reports](ade/reference-pair/) · [Development comparison](ade/) · [Independent arithmetic and hash checks](ade/audit.py)

Across the six paired default and snapshot builds, 129 scored passes
persisted, 60 failures became passes and nine checks still failed. No
scored pass regressed. The additional 12 write-back checks went from zero
to 12 passes and add no points. The remaining quick item asks for a phone
prefix absent from the source. Both sets still miss the semantic age check.
A write timestamp cannot establish the date of the fact. Four optional
sections worth 45 points were unmeasured.

The [candidate adapter](https://github.com/Afloat16/adebench/tree/72e184f0a5dade4549d17254aac91077b2784212/examples/ai_memory_book_report)
returns the provider's actual CLI text. Run its two documented controller
commands to regenerate the direct comparison. The audit checks all 24 saved
reports, including the separate development cohort. It checks section scores,
coverage, case order and checksums without contacting a service. It does
not replay the raw stores. Use the reproduction commands for a fresh run.

## Separate retrieval protocols

- [Bench’d](benchd/) uses disposable short user notes. The first-excerpt
  control and the selected policy scored 15/20 and 20/20 for Knowledge
  Retrieval, 15/15 each for Scale, and 11/25 and 21/25 for Reliability.
  The harness emits no overall score on these tasks. The local signature
  check cannot grant a verified badge. The erasure heuristic resets the
  **entire disposable archive** and must not be applied to user archives.
- [LMEB](lmeb/) uses a separate document retriever. Combining literal and
  Porter-stemmed ranks improved NDCG@10 from 0.659010 to 0.683020 on
  LMEB_SciFact and from 0.418430 to 0.433008 on LoCoMo (five-subset mean).
  Both were complete public tasks. These cover only two of the 22 LMEB
  tasks. This comparison isolates the effect of the second retrieval index.
- [ATM-Bench](atm/) covers the 1,013 Main and 31 Hard questions with public
  text, OCR and captions. Calendar reranking raised Main mean Recall@10
  from 74.0320% to 74.5996%, lowered Recall@5 from 67.7404% to 67.5282%
  and left Hard Recall@10 at 23.5815%. This is a retrieval experiment.
  The primary question-answering score QS remains unmeasured.
- The [experimental RonsenbergVI plugin](../../experiments/ronsenberg/)
  was discovered by the upstream CLI and passed six synthetic integration
  checks. [Inclusion request #311](https://github.com/RonsenbergVI/agent-memory-benchmarks/issues/311)
  is pending. This is separate from Hindsight's benchmark.

## Verification

From the repository root, run the following commands. The linked experiment
directories contain dependency pins, the separate Bench’d signature audit,
and instructions for the optional official evaluators.

```sh
r=benchmarks/reports/round13-20261216
python "$r/ade/audit.py"
python -B -m unittest discover -s "$r/atm" -p 'test_calendar*.py'
python "$r/lmeb/compare.py" "$r/lmeb/literal" "$r/lmeb/fused"
PYTHONPATH=src:. python -m unittest discover -s tests -p 'test_current_snapshot*.py'
PYTHONPATH=src:. python -m unittest discover -s tests -p 'test_benchd*.py'
PYTHONPATH=src:. python -m unittest discover -s tests -p 'test_lmeb*.py'
```

Local native discovery with the full report archive and an explicit
`TIKTOKEN_CACHE_DIR` completed 2,045 tests, 122 skipped and no failures
or errors. Earlier local attempts had missing historical fixtures in a
sparse checkout and an offline MCP child without the tokenizer cache.
The new source inventory covers 62 files. [Provider CI](https://github.com/Afloat16/AI-Memory-Book/actions/runs/49732499231)
passed. The PR's separate equivalence workflow checks the original paired
payloads on both datasets in all three segmentation modes.
