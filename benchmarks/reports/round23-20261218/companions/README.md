# Finding shared activities across sessions

A single person may describe the same event twice, a guest may use the
same account, or an assistant may repeat an unverified name. This optional
helper finds named companions for one selected speaker. It keeps original
turn positions and distinguishes people from person-days.

## Example

Use the [dated evidence checkout](https://github.com/Afloat16/AI-Memory-Book/tree/04b97975eda560815b30c820eb9582337c15be85)
with its src directory on PYTHONPATH. Run from this directory.

```python
from companions import companions

def session(day, speaker, message):
    return {"date": day, "turns": [{"role": "user", "speaker": speaker, "content": message}]}

history = [
    session("2028-02-29", "alex", "I played chess with Eve and Ray today."),
    session("2028-03-01", "alex", "Yesterday, Evelyn and I played chess."),
    session("2028-03-01", "guest", "I played chess with Max today."),
    session("2028-03-02", "alex", "Correction: I didn't play chess with Ray two days ago."),
]
contacts = {"Eve": "a", "Evelyn": "a", "Ray": "b", "Max": "c"}
report = companions(history, "alex", "played chess", "play chess", contacts,
                    since="2028-02-01", as_of="2028-03-02")
assert report.people == ("a",)
assert report.person_days == (("2028-02-29", "a"),)
assert report.count == 1

extra = session("2028-03-02", "alex", "I met Max and we played a match today.")
extended = companions(history + [extra], "alex", "played chess", "play chess", contacts,
                      as_of="2028-03-02", introductions=["met"],
                      equivalents=[("played a match", "play a match")])
assert extended.count == 2
```

Only use data already authorized for this caller. Each user turn needs a
stable speaker ID from a trusted source. Supply an explicit surface-name to
contact-ID mapping and two literal English verb phrases. The helper never
guesses speaker identity or resolves homonyms. It ignores anonymous,
assistant and other-speaker turns. It does not grant access to a transcript.

Only enable additional phrase pairs when your application knows the
two forms denote the target activity. For example, "a match" is ambiguous
in a general sports diary. Each introduction must assert a shared meeting
and the following "we" must refer to the named people. An overlapping
interpretation, a missing declaration in this construction or a number in
place of a contact suppresses the count. Contact names cannot contain
numbers. The helper never expands the contact list from new text.

The helper recognizes explicit first-person activity reports, joint
subjects and individually named denials. It converts dates relative to
the source day, preserves aliases as a single person ID, and groups by
event day. An explicit correction on a later source day can replace an
earlier claim about the same person and date. Incompatible same-day
claims, unresolved names in matching sentences, and unsupported date
precision can withhold a count. The evidence still available is returned.
An absence of positive evidence leaves the count unknown.

Inspect the cited spans before using any number. Session and turn
indices start at zero. Character ranges exclude the end. A reported
count covers only the grammar the helper recognized. Unsupported
paraphrases can silently omit a person, even when the other citations
are precise. Separate reports about one person and day cannot establish
the number of meetings.

## Synthetic evaluation

The [earlier error breakdown](https://github.com/Afloat16/AI-Memory-Book/tree/445a7f0ea13d4648b69684acfe0a73ab688d1f43/benchmarks/reports/round22-20261218/residual)
identified cross-session reasoning as a frequent source of errors.
The examples here are invented. The evaluation never reads those test
questions, model answers or reference answers.

[The generator](compare.py) builds six scenario families with 36
variants each, each with a four-day interval, repeated descriptions
and shuffled session order. The variants reuse templates, so these
counts cannot be interpreted as estimates for natural dialogue.
A match requires the precise set of contact IDs, or an unknown result
when the date does not establish eligibility. The first control takes
the union of known names mentioned with the action by any user. The
second uses the same rule and filters to the selected speaker. Both
use the same explicit alias map. They are simple controls created for
this exercise. The previous product had no direct named-companion API.

| Family | Name union | Speaker-filtered union | Default | With declared introduction |
| --- | ---: | ---: | ---: | ---: |
| Direct statements | 36 | 36 | 36 | 36 |
| Other speakers | 0 | 36 | 36 | 36 |
| Quoted plans | 0 | 0 | 36 | 36 |
| Later correction | 0 | 0 | 36 | 36 |
| Ambiguous date | 0 | 0 | 36 | 36 |
| Paraphrase | 36 | 36 | 0 | 36 |
| Total | 72/216 | 108/216 | 180/216 | 216/216 |

The default missed all 36 instances of "Today I got together with Evie and
we made tea." It now withholds the count in this construction whenever
the introduction is unrecognized. After seeing this failure we added
support for caller-declared introductions and supplied "got together with"
to all cases. This is a targeted regression test. The configured version
recovered the exact 180 known person-day sets and withheld all 36 unknown
counts. The original ambiguous-date template was adjusted to use this
month with a four-day window starting on the tenth, to ensure genuine
boundary uncertainty. No hosted model was used. These results do not
establish a new LongMemEval score, a ranking, or out-of-sample accuracy.

## Reproduce

```bash
set -eu
export PYTHONPATH="$BOOK/src"
sha256sum -c freeze.sha256
python -B -m unittest test_companions
python -B compare.py | cmp results.json -
```

The fifteen tests include alternative vocabulary, ambiguous parses,
negation and unknown group size. The parsing path itself
uses only Python and the project's civil-date utilities.

See [LongMemEval submissions and eligibility](routes.md).
