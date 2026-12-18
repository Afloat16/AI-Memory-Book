# LongMemEval-S residual errors

**33 of the 38 original-judge errors occurred with every marked turn in
the reader input.** The [original judge](../original/README.md) accepted
462 of 500 predictions. [OmniMemEval](../omni/README.md) accepted 480
of the same 500. Both accepted 462, both rejected 20, and only OmniMemEval
accepted the remaining 18.

| Reader evidence | Items | Both wrong | Original alone wrong | Omni alone wrong |
| --- | ---: | ---: | ---: | ---: |
| All marked turns present | 468 | 18 | 15 | 0 |
| No marked turn present | 2 | 1 | 1 | 0 |
| Abstention questions | 30 | 1 | 2 | 0 |

Multi-session questions accounted for 17 original-judge errors out of 133.
Fifteen had full evidence and two were abstentions. Among non-abstention
questions, errors occurred on 7/81 with two cited sessions, 3/21 with
three and 5/19 with four or more. These small groups suggest testing
cross-session aggregation on independent examples.

Temporal reasoning accounted for 11/133 errors. Nine had full evidence.
The other two were the only missing-evidence items in the entire run.
Even correcting both without other changes would yield 464/500. Three
abstention items failed across all categories. They already count in the
category totals.

## Recount

The [script](residual.py) checks the public data digest, ordered IDs,
prediction hashes, labels and every stored reader prompt hash. Presence
requires an exact match on source date, role and full text, counting
multiplicity. The 470 non-abstention items retained 884/886 marked turns.
No items had partial coverage. Identical copies can be ambiguous.
Calendar-hint groups in [results.json](results.json) indicate only
whether a marked turn carried a hint. Neither evidence presence nor
judge disagreement identifies the cause of an error.

Follow the [offline preparation steps](../omni/PIPELINE.md) through
queue creation. From this directory run the following commands with
Python 3.11 or later. No private predictions, API calls or new judgments
are needed.

```bash
python -B residual.py "$LME_DATA" "$OMNI_DIR/prompts" > "$OMNI_DIR/residual.json"
diff -u results.json "$OMNI_DIR/residual.json"
```
