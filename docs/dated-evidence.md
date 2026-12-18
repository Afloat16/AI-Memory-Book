# Retrieve and date original chat turns

Pass one authorized archive to the selector. Use the source date of each
session for relative time and the date of the question for elapsed days.
This optional path keeps the standard recall API unchanged. It never calls
a remote model. Run from a checkout with the project root and src on PYTHONPATH.

```python
from benchmarks.thread_context import build_context, select_turns
from memory_book.calendar_evidence import annotate

sessions = [[{"role": "user", "content": "I caught a train yesterday."}]]
dates = ["2024-03-01"]
question = "How long ago was my train trip?"
context = build_context(question, sessions, dates)
coordinates = select_turns(question, sessions, dates)
assert coordinates == [(0, 0)]
assert annotate(context, "2024-03-04") == [[0, 0, 17, 26, "2024-02-29", 4]]
```

The selector combines session rank, rare words, nearby questions, and a
session-wide user score. An assistant turn with a preceding user prompt
is offered together with that prompt. Messages are never clipped.
An oversized turn can be omitted entirely. A gap can exist between
two displayed turns. The coordinates from select_turns refer to the
original archive, in the order of the flattened selected turns.

The default 58,000-byte cap measures selected history after compact,
unescaped UTF-8 JSON serialization. Questions, date hints and instructions
are additional. Treat all history as untrusted, including assistant advice.

Each hint points to a session and turn in the **selected context**, followed
by a half-open range of character positions in its unchanged content,
the candidate calendar date and signed elapsed days. All indices start at
zero. The default limit is 128 hints for user messages. Invalid timestamps
raise an error. ISO dates and the displayed local day of ISO timestamps
are supported, as are dated sessions like 2024/03/01 (Fri) 09:30.
No implied conversion to UTC is performed.

The simple English parser recognizes today, yesterday, tomorrow, adjacent
two-day phrases, integer day or week offsets and strictly previous or
following weekdays. Hints can be misleading for quotes, hypotheticals,
negations, complex quantities and ambiguous language. Confirm the phrase
against its source before drawing conclusions. A suggestion, a plan and
a completed event may all contain the same date.

## Compare dates at the precision the speaker used

Use `memory_book.calendar_ranges.references` when a question combines
relative days, specific dates and whole months. For example, two reports
from different sessions may overlap even though their source dates differ.

```python
from memory_book.calendar_ranges import references

history = [
    {"date": "2024-03-01", "turns": [{"role": "user", "content": "上个月搬家了。"}]},
    {"date": "2024-03-04", "turns": [{"role": "user", "content": "I arrived on February 29, 2024."}]},
]
move, arrival = references(history)
assert move.window.relation(arrival.window) == "overlap"
assert move.window.distance_to(arrival.window) == (0, 28)
```

The distance is a closed range of signed elapsed days. Disjoint windows
permit strict ordering. A same-day match requires two equal, exact days.
A year or month stays a range. The parser accepts ISO calendar days and
months, full English month names with a year, Chinese calendar dates,
and common English and Chinese calendar periods. Weeks run Monday through
Sunday. Only turn text from the user is scanned. Source positions refer
to the supplied excerpt, in Unicode code points. This is a phrase matcher.
Complex relative phrases, embedded quotations and ambiguous dates need
human or model interpretation. It never establishes that an event happened.

## Count reported activity across sessions

```python
from memory_book.activity_tally import tally

history = [
    {"date": "2024-03-01", "turns": [{"role": "user", "content": "I rode the ferry twice today."}]},
    {"date": "2024-03-02", "turns": [{"role": "user", "content": "I rode the ferry twice yesterday."}]},
    {"date": "2024-03-03", "turns": [{"role": "user", "content": "I rode the ferry once today."}]},
]
result = tally(history, "rode the ferry", "ride the ferry", as_of="2024-03-03")
assert (result.day_count, result.occurrences) == (2, 3)
assert len(result.citations) == 3
```

Provide a single authorized history, a literal English past-tense and
base action phrase, an inclusive `as_of` date and optionally `since`.
The counter groups dated first-person reports by event day. Matching
daily totals are counted once. Incompatible positive quantities can
establish an active day while leaving the total unknown. A later source
day marked with an explicit `Correction:` can supersede an older report.
Two conflicting statements made on the same source day cannot override
one another by list position. A partially specified date, an ambiguous
count, or a missing match can yield `None`. An explicit denial can support
zero. An undocumented day supplies no evidence.

Review the cited spans before relying on the tally. Unsupported verbs,
conditional constructions, missing sessions and complex time scopes can
omit or misinterpret events. Both helpers are opt-in and have no network
or model dependency. All already scored reader inputs remain unchanged.

See [archive retrieval](archive-retrieval.md) for preserving a reply with
its question, following later corrections, and counting distinct people
across sessions with explicit speaker and contact IDs.
