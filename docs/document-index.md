# Whole-message and document search

Use the CLI to find the original **user** messages of one explicit project.
The command builds a new in-memory snapshot of that project's user text and
prints JSON with project, session ID, zero-based message index, complete
message text, score and first-stage rank. It has no character budget. Inspect
the output locally before sharing it. For bounded excerpts use `recall`.

```bash
memory-book search-messages "Where did we ship the Kite prototype?" --project lab --limit 3
memory-book recall "Kite shipping address" --project lab --focus-topic --json
```

The second command uses the [topic selector](topic-recall.md). It filters an
ordinary evidence window, retaining the original citations and exposing
which page IDs it omitted. The two commands serve different needs.

## Reuse a corpus

```python
from datetime import date
from memory_book.document_index import Document, DocumentIndex

docs = [
    Document("paper-1", "Sent the Kite prototype by ferry.", date(2024, 10, 19)),
    Document("paper-2", "Received the Kite prototype at port.", date(2025, 2, 1)),
]
with DocumentIndex(docs) as index:
    for hit in index.search("Kite prototype in October 2024", limit=2):
        print(hit.document.key, hit.document.text, hit.date_bonus)
```

Each document has one opaque, unique string key. Only the original body
enters the two SQLite FTS5 indexes. Both use the ordinary package tokenizer
with identifier aliases and Chinese bigrams. The first uses Unicode tokens,
the second adds English Porter stemming. The engine sums the two positive
BM25 contributions over at most max(200, limit) candidates per route. It
then retains up to that depth for reranking. Missing contributions are zero.

With zero-based lexical position p, the score is
`10 / (10 + p) + 0.85 * coverage + 0.5 * name_coverage + date_bonus`.
Coverage counts distinct literal query terms present in the document out
of those seen in the corpus. Name coverage counts matching terms among
ASCII capitalized words of at least three letters outside the initial
position. Empty denominators contribute zero. Stable lexical order breaks ties.
The reported lexical rank starts at one. Scores are useful only for ordering
documents within one query. A capitalized word need not be a name.

An optional caller-supplied record date adds 1/6 for a matching year or
1/2 for a matching year and month. The calendar parser supports one
1900–2099 year and English month names or abbreviated names and Chinese
numeric months. It skips multiple years, multiple months and common range
expressions. Ambiguous and numeric dates can be misinterpreted. A record
date can differ from an event date. The CLI supplies no date bonus because
archive timestamps can denote ingestion. An unmatched date never excludes
an otherwise eligible document.

## Operational limits

- Build one snapshot per authorized scope and rebuild after edits, deletions
  or permission changes. The index is immutable and single-threaded. Closing
  clears the lookup data and releases the database. Copies held by the caller
  persist. A scoped search is no substitute for authorization.
- RAM scales with source text, two FTS indexes and token sets. The CLI rebuilds
  on each invocation. The Python API amortizes indexing over repeated queries.
- The lexical query uses the existing 64-term limit. A candidate absent from
  both shortlists cannot be recovered. Very long documents may obscure
  relevant passages. Public development comparisons do not measure QA accuracy.
