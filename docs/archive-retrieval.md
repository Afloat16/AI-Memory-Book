# Choose evidence for a long conversation

These four optional selectors run locally with the Python standard library and the
project checkout. Each one takes an ordered list of sessions and the corresponding
source dates. The examples use one authorized history. Never mix separate accounts.
Load a new snapshot after an edit or deletion. Retrieval never generates an answer
or decides whether a claim is true.

| Input | Selector | Output |
| --- | --- | --- |
| Dialogue with speaker names already in the messages | `omni_locomo.dialogue.build_dialogue` | Dated lines with intact statements and omission markers, up to 45,000 UTF-8 bytes |
| User questions with long assistant replies | `omni_beam.archive.build_context` | Dated groups with one-based positions and role labels. Long assistant excerpts carry their parent question. The default limit is 70,000 bytes. |
| Many sessions with updates or corrections | `omni_halu.selector.Selector` | Compact evidence with complete turns and follow-ups. A 14,600-byte first pass expands to at most 24,600 bytes. |
| Large archives with rare terms across sessions | `omni_beam10.selector.Selector` | Dated blocks of positions, roles and excerpts. The index requires SQLite FTS5. The final selection fits 104,000 bytes. |

The budgets apply to the selector's serialization. Model tokens and prompt overhead
vary with the reader and the language. The long-archive selector may shorten a turn.
Check the source for omitted context before inferring an event sequence. These four
modules are available under `benchmarks` in a checkout. The installed package's
default recall behavior is unchanged.

```python
from benchmarks.omni_beam.archive import build_context
from benchmarks.omni_halu.selector import Selector

sessions = [
    [{"role": "user", "content": "I plan to take the Tuesday train."},
     {"role": "assistant", "content": "Do you have a ticket?"}],
    [{"role": "user", "content": "Tuesday was sold out. I booked Thursday."}],
]
dates = ["2026-12-12", "2026-12-13"]
question = "Which train did I book?"
groups = build_context(question, sessions, dates)
assert groups
index = Selector(sessions, dates)
try:
    assert "Thursday" in "\n".join(index.search(question))
finally:
    index.close()
```

## Finding shared activities across sessions

A single person may describe the same event twice, a guest may use the
same account, or an assistant may repeat an unverified name. This optional
helper finds named companions for one selected speaker. It keeps original
turn positions and distinguishes people from person-days.

### Example

Run from the repository root with PYTHONPATH=.:src on Linux or macOS.

```python
from memory_book.companions import companions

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
