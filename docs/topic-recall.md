# Focused lookups with topic recall

Use this optional view for questions about named subjects in a collection of
short notes. Ordinary `book.recall` stays unchanged. For tasks where missing
even one alternative matters, start with the ordinary result and inspect the
sources directly.

```python
from memory_book import MemoryBook
from memory_book.topic_recall import recall

with MemoryBook(":memory:", segmentation="session") as book:
    for key, text in [
        ("invoice", "Old invoices for fennel seeds."),
        ("plot", "Fennel seeds go into plot D."),
    ]:
        book.ingest({
            "project": "garden",
            "session_id": key,
            "messages": [{"role": "user", "content": text}],
        })
    answer = recall(
        book, "Fennel seeds", project="garden",
        labels={("garden", "plot"): ("fennel seeds",)},
    )
    assert answer["results"][0]["source_refs"][0]["session_id"] == "plot"
    print(answer["context"])
    print(answer["topic"])
```

Labels are optional. Supply a sequence of strings for each `(project, session)`
pair, from an authenticated caller. Keep labels in sync with that session's
revision. Replace them on overwrite and discard them when the session is
deleted. The caller stores these hints. The view has no persistent index.

The selector makes one ordinary recall call. It considers only excerpts
already visible under the supplied scope, limit and character budget. It
splits the query at English “and” or “or” and common list punctuation. The
book's normal word tokenizer handles identifiers and Chinese bigrams. This
view additionally drops generic English request words such as “remember”,
“user” and “prefer”. For each part and each project it compares two counts
in order.

1. Distinct matched words in labels whose nonempty normalized word set
   occurs in both the query part and the excerpt. Word order is ignored.
2. Total distinct matching content words.

All tied winners with positive overlap are retained. Order, scores, text and
source spans come from the original result. No extra candidates are fetched.
The diagnostic lists the original count, omitted page IDs and any bypass.
`truncated` is true if anything was omitted. Historical, current-state,
occurrence, semantic and exact-token-budget queries use the native result.

A hint that names a completely absent subject cannot supply evidence. A
visible but mistaken hint can still promote the wrong passage. Another
source might contain the only correct value, share fewer words, or match
only an inflection. A request with only framing words can return nothing.
The view does not establish a fact's validity, arbitrate contradictions,
or repair an outdated label. It can trade recall for precision.
