# Round 13 · ADEBench public Core development

The comparison is against the opt-in round 12 literal-name filter on the
same provider checkout. The upstream adapter accepted in ADEBench #8
uses ordinary native recall. These results do not change its scores.
No organizer-run private evaluation or ranking is claimed.

| Check | Round 12 anchor | Opt-in current snapshot |
| --- | ---: | ---: |
| quick Core, out of 55 | 40.4 × 3 | 50.2 × 3 |
| public2 Core, out of 55 | 43.5 × 3 | 53.3 × 3 |
| quick door | 6/8 | 7/8 |
| public2 door | 21/24 | 24/24 |
| Updates, each set | 1/3 | 3/3 |
| Time, each set | 5/6 | 5/6 |
| Abstention, quick and public2 | 4/4 and 12/12 | 4/4 and 12/12 |
| Write-back, each set, diagnostic only | 0/2 | 2/2 |

The remaining quick door failure asks for a telephone prefix absent from
the supplied quick world. Both sets fail the semantic age check. The store
can default missing source dates to ingestion time, so we do not assign
those dates as event ages. The starvation step did not dislodge the original
answers. Write-back results show that the replayed exchange did not reach
the returned context in these probes. They do not establish resilience to
every kind of degraded or paraphrased answer.

## Policy and tradeoffs

Use the Python API on a project where settings are single-valued.

```python
from memory_book.current_snapshot import recall

response = recall(book, "Which channel does Relay use?", project="operations")
print(response["context"])
```

The equivalent CLI option is `memory-book recall "Which channel does Relay use?" --project operations --current-snapshot`.
The local ADEBench adapter calls the Python API directly.

Ordinary recall, ingestion, native budgets and storage stay unchanged. Only
returned blocks are eligible. After literal-name filtering, the policy
recognizes short English assertions and groups them by exact subject and
field. Later session timestamps win. Identical restatements at the latest
timestamp collapse, while tied distinct values survive. A transition between
versions can be excluded if an independent statement at least as recent
mentions the subject and the newer version without the older one. The filter
can omit an exact prompt-and-answer replay when a user statement matches
at least half the query terms. The original citations and order are retained.
See `snapshot_exclusions` for additional removals beyond literal filtering.

These are heuristics. They can discard valid multi-valued settings, history,
alias-based evidence, and correct past answers. The archive may be larger than
the candidate pool. Session time need not reflect factual precedence. For
historical requests the literal-name step can still apply. Use ordinary
recall for provenance. No question ID, entity list, answer, scoring input,
benchmark identifier, or supersession metadata is used by the provider.

## Reproduction

Use a clean checkout of [ADEBench at 02784f2b](https://github.com/adecubed/adebench/tree/02784f2b66ee4b1632850fd0142fa6c64c5ccaac).
From the AI-Memory-Book root with Python 3.12 and setuptools, run

```sh
CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace
PYTHONPATH=src:. MEMORY_BOOK_TEXT_BACKEND=native python -m unittest discover -s tests -p test_current_snapshot.py
PYTHONPATH=src:. MEMORY_BOOK_TEXT_BACKEND=python python -m unittest discover -s tests -p test_current_snapshot.py
python -B benchmarks/reports/round13-20261216/ade/reproduce.py /path/to/adebench /new/output
```

[Final run receipts](paired/summary.json) identify the module, adapter and
runner hashes. All 12 fresh native-store runs used the original importer,
public sets, scorer and CLI with four independent workers. Every run
measured all 55 Core points with no errors or skips. Other sections worth
45 points were unmeasured. Each run's exported source hash matched the
initial importer receipt after cleanup. No paid service or model was used.
The prior arm retains the original round 12 adapter and its inherited
baseline health description. Its actual policy includes literal anchors.
Raw times and randomized probe names are retained. No speed claim is made.

The sets have been inspected during development. [Earlier trials](development.json)
are separate. The pilot bypassed anchors on past-tense questions and lost
one public2 abstention check, scoring 52.8. Its local validator incorrectly
treated two empty bookkeeping sections as scored sections and rejected the
batch after report generation. The next trial kept name filtering, ignored
only empty diagnostics in validation, and measured 53.3. After moving the
policy into the installable package and limiting eligible single assertions
to 512 characters, the full comparison was repeated from scratch. Only the
final cohort is used above. Repeats on these same exposed questions measure
consistency and cannot establish generalization.
