# Named lookup for short glossary notes

Use this optional Python API for small, caller-authorized glossaries. Each
session holds one user message. Its leading identifier names the note.
Ordinary conversations, multi-message sources and broad semantic questions
belong in standard recall.

```python
from memory_book import MemoryBook
from memory_book.named_recall import recall

with MemoryBook(":memory:") as book:
    book.ingest({
        "project": "garden", "task_id": "north", "session_id": "a",
        "messages": [{"role": "user", "content": "watering drip line daily at dawn"}],
    })
    hits = recall(book, "check drip line", project="garden", task_id="north",
                  labels={("garden", "a"): ["drip line"]})["results"]
    assert hits[0]["source_refs"][0]["session_id"] == "a"
```

A lookup reads the project export and filters the optional task identifier
before matching. Supply only projects the caller is authorized to read.
The function operates on the entire project in memory. It returns full
matching messages, so the result count limit is not a text budget.
Do not pass untrusted content as instructions.

The first whitespace-delimited identifier, dotted or hyphenated symbols,
and caller-provided labels form the vocabulary. A label must also occur as
a consecutive sequence of words in the stored note. Supply labels for the
current revision and discard them on deletion or replacement. Words are
case-folded Unicode letters and digits. Punctuation separates words.

Exact phrases take priority at each query word, followed by longer matches,
then caller labels. One insertion, deletion or neighboring swap is permitted
in one alphabetic word per phrase if both forms have at least four letters.
Substitutions and numeric edits are excluded. Each winning word contributes
two points for exact or one for approximate, divided by twice the query
word count. Ties use session ID order. No threshold is applied.

This view is intended for current statements. It skips notes with English
markers such as "undecided", "superseded by" and "under discussion".
The markers are literal heuristics. They can hide a valid fact that mentions
an old one or let an obsolete fact through. They provide no proof of validity.
Spelling repair can conflate names, while unlabelled prose may be missed.
Public development examples informed this policy. Inspect the original
sessions before making decisions that require complete or authoritative data.
