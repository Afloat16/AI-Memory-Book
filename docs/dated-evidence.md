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
