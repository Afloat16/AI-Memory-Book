# Disposable notes for one writer

`OrderedNotes` selects one verbatim passage from a short stream of statements.
Use a fresh instance per authenticated writer and a single thread. Each
instance has its own in-memory MemoryBook. Supply direct statements in the
order they should take effect. A later message may describe an older event,
so the interpretation depends on that ordering.

```python
from memory_book.ordered_notes import OrderedNotes

with OrderedNotes() as notes:
    notes.remember("I live in Bath.")
    notes.remember("Travel update. We relocated to Cork.")
    result = notes.search("Where do I live?")
    assert result and result.text == "We relocated to Cork."
    assert result.session_id == "2"
    assert result.start == len("Travel update. ")
    assert result.reason == "profile"
    notes.reset()
    assert notes.search("Where do I live?") is None
```

`remember` returns a session ID local to the current stream. `search` returns
a frozen match or `None`. Its offsets are Python character positions in that
session's sole user message, with an exclusive end. Use `recall` to get the
passage directly or the string `I don't know.` on abstention.

## Selection and limits

The lexical path looks for overlapping terms with literal name and number
constraints. A later explicit update can displace an earlier match.
A few simple English questions about the speaker take a separate path.
It asks the native index for related vocabulary and checks complete sentences
in delivery order. Topics include residence, employer, ongoing media and
named companion animals. An accepted role and a matching start can be linked.
An unnamed activity can carry over to a new quoted title only immediately
after a sentence completing the prior title in the same note. No rewritten
query terms are returned as evidence. Names, numbers and detected historical
queries bypass profile expansion.

The profile scan is limited to 20 native results, 16,000 context characters
and single-line notes of at most 800 characters per returned hit. It abstains
if the native result reports truncation. Missing vocabulary or ambiguous
wording can hide a correction or incorrectly connect two mentions. This is a
development policy tested on public examples. Avoid using it for multiple
active values, exact historical answers or consequential decisions.
For caller-managed exact keys and targeted deletion, see
[PreferenceLedger](preference-ledger.md).

## Erasure

The SDK treats every statement as data, including a literal deletion request.
Call `reset()` to discard the whole stream and reuse the instance. IDs restart
at one. Closing also discards the stream. Neither operation wipes caller
copies or system memory. Only application code should invoke them.

The optional Bench'd adapter owns a disposable instance per item. It ignores
non-user turns and metadata. A narrow English command recognizer resets
**all notes** on recognized erasure requests, including unrelated statements.
It can miss legitimate requests or misinterpret instructions. The benchmark
retains its own traces. Never connect this adapter to a user archive.
