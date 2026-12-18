# Counting an activity across dated chat sessions

The optional [counter](activity_tally.py) groups direct user reports by
the date of the activity. A later reminder about yesterday can point to
the same day. Matching numbers on different days still count separately.

```python
from activity_tally import tally

result = tally(history, "rode the ferry", "ride the ferry",
               since="2028-02-01", as_of="2028-03-02")
```

Pass one authorized person's history in the existing dated reader format.
Each session has a date and a list of turns with role and content. Supply
the two literal English action phrases. The result gives the number of
documented active days, the total of unambiguous explicit frequencies,
confirmed dates and original user-turn coordinates. Offsets count Unicode
code points, with an exclusive end. A missing total is `None`.

The helper reuses the project's calendar parser, also accepts ISO dates
and excludes sources after the cutoff. The interval includes both ends.
A later source day with an explicit `Correction:` can supersede an older
report. Conflicting quantities can leave the date known and the count
open. Silence cannot establish zero. Partial archives, paraphrases and
unrecognized clauses can omit real events. Verify each citation before
answering. No model, network, storage change or default-path integration
is involved.

## Invented examples only

The previous calendar helper supplied relative-date hints. For a transparent
baseline we filter its user turns for either action phrase, count distinct
dates in range and assume one occurrence per date. The same raw histories
and date bounds feed both methods. Exact matches include cases where
insufficient evidence warrants an unknown result.

| Suite | Histories | Baseline both correct | Counter both correct |
| --- | ---: | ---: | ---: |
| Initial development | 20 | 4 | 18 |
| Same examples after fixes | 20 | 4 | 20 |
| New cases after freezing the counter | 12 | 1 | 10 |

The initial failures motivated quote isolation and time-of-day handling.
On the [new cases](challenge.json), the counter missed a spelled-out
month and a compound sentence reporting two days. The baseline handled
the compound sentence. Each history has four or more sessions. These
hand-authored checks provide no estimate of benchmark accuracy.

## Reproduction

From this directory with the checkout's src directory on PYTHONPATH, run

```bash
set -eu
sha256sum -c freeze.sha256 challenge.sha256
python -B -m unittest test_activity_tally
python -B compare.py | cmp results.json -
python -B challenge.py | cmp challenge.json -
work=$(mktemp -d)
cp activity_tally.py compare.py test_activity_tally.py "$work"
patch -s -d "$work" -p1 < to_initial.patch
python -B "$work/compare.py" | cmp initial_results.json -
```

## Product follow-up

After inspecting those two failures we added whole-month ranges,
spelled-out calendar days and independent date checks on repeated
first-person clauses to [the product](https://github.com/Afloat16/AI-Memory-Book/tree/04b97975eda560815b30c820eb9582337c15be85/src/memory_book).
Set PYTHONPATH to that version's src directory and run
`python -B recheck.py` here. Both outputs match all 20 and 12 expected
pairs respectively. These are now regression cases, including the two
examples that informed the fixes. Results on new conversations are unknown.
The earlier frozen implementation and the 10/12 result above remain intact.
