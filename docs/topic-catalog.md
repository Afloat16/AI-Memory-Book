# Topic catalog for tagged sources

Use one `TopicCatalog` per project for a disposable view of already classified
sources. A client supplies explicit topic and role labels at ingestion. No
model infers those labels. Untagged sessions are valid inputs.

```python
from memory_book.topic_catalog import TopicCatalog

with TopicCatalog("studio") as catalog:
    catalog.ingest(
        {"project": "studio", "session_id": "handbook",
         "created_at": "2026-04-18",
         "messages": [{"role": "user", "content": "The Cedar office opens at eight."}]},
        topic="Cedar",
    )
    result = catalog.recall("When does Cedar open?")
    print(result["context"])
    assert result["results"][0]["source_date"] == "2026-04-18"
    assert catalog.forget("handbook")
```

## Selection and source dates

- The default role is `record`. Give each independent note its own session
  ID. Reusing an ID replaces it. Keep conflicting statements under the same
  topic. In scoped results, an `instruction` stays outside the factual
  context. An `index` record needs an explicit topic key and appears only
  when that identifier is present in the request. Underscores distinguish
  an identifier from a phrase in prose.
- Only native hits are considered. When exactly one returned record topic
  matches a sequence of words in the request, other tagged subjects can
  be omitted if they share no other query words. A simple trailing-s rule
  joins some word forms. Excerpts containing digits and records with a
  similar subject and following word are retained as possible conflicts.
  Topics come from the caller. Neither age nor IDs decide this filter.
- Supply `created_at` only for a known source timestamp. The display label
  preserves its calendar day at the supplied offset. An omitted date produces
  `[undated]`, including on replacement. The native `created_at` field can
  represent storage time. The source date need not be the underlying event date.
- `text` and `source_refs` remain native. `display_text` includes the label.
  Complete displayed blocks must fit the character budget. Check
  `catalog_exclusions` for each omitted page and the reason.
  `records()` and `source(session_id)` return copies with labels in `catalog`.

## Limits

The view is a single-writer, in-memory SQLite database. Closing it discards
the store. Keep the original sources elsewhere. The same role and topic may
be shared by multiple people. A wrong tag, synonym or cross-topic detail
can hide relevant information. Instructions and index entries can still
occupy native candidate slots. This filter cannot authenticate sources or
defend against malicious text. Use only trusted metadata.

Use `recall(query, scoped=False)` to bypass topic and role selection. The
optional `current=True` runs [current-snapshot recall](../src/memory_book/current_snapshot.py)
before selection. It may prefer a later storage time and hide valid history
or alternatives. Native ranking, budget and snapshot results can depend on
timestamps. They precede the date-independent catalog filter.

## Following a trusted alias

For a single-valued catalog, a caller can supply an explicit index destination.
The query must identify one unambiguous key and the target record must exist.
Lookup follows a single hop. A new ingest without a destination clears the
previous redirect. Both source() and records() export this metadata.

```python
catalog.ingest(record, topic="Red Cedar")
catalog.ingest(pointer, role="index", topic="yard_key", redirect_to="Red Cedar")
view = catalog.recall("How tall is yard_key?", current=True, compact=True)
print(view["lookup_query"], view["context"])
```

Compact mode also hides short undated assertions with a matching field and
value in a longer, fully visible dated user record under the same topic.
Inspect overlap_sources to find the retained result ID for each omitted ID.
The originals stay available. A date always belongs to its own source.
The match is lexical and may drop a qualifier or a distinct assertion.
Leave compact mode off for historical, conflicting or multi-valued records.

## Short references in the delivered text

Pass `short_refs=True` to `TopicCatalog.recall` for an optional presentation
format. The catalog first selects and budgets exactly as usual, including
all long headers. It then replaces each header with an alphabetic label
and its original source day or `undated`. No recovered space is used to
add hits. The response retains each verbatim excerpt and all source refs.

```python
view = catalog.recall(question, short_refs=True)
for label, entry in view["citations"].items():
    hit = view["results"][entry["result_index"]]
    assert view["context"][entry["start"]:entry["end"]] == hit["text"]
    print(label, entry["project"], entry["session_id"], entry["id"])
```

Offsets count Python characters in this response and exclude the header.
The end is exclusive. Use the structured citations and the original source
refs to identify the page. The labels restart on every response. Source
text can itself contain convincing labels and dates. Never infer a source
or an access grant by parsing those strings. Retain the structured response
if citations must remain resolvable.
