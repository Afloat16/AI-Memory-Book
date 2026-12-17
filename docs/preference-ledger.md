# Disposable preference storage

Use one `PreferenceLedger` per authenticated subject when a client needs only
the current setting for each key during a process lifetime. The ledger has
its own in-memory SQLite database. It cannot open the user's archive. An
explicit replacement overwrites the previous session. A forget call removes
one key, including its indexed text. Closing discards every preference.

```python
from memory_book.preference_ledger import PreferenceLedger, verify_events

with PreferenceLedger() as ledger:
    source = dict(source_type="user_message", session="first", turn="t1")
    old = ledger.put("editor", "My editor is Cedar.", **source)
    source.update(session="next")
    new = ledger.put("editor", "My editor is Larch.", **source)
    assert old["memory_id"] == new["supersedes_id"]
    assert not ledger.search("Cedar")
    assert ledger.search("Larch")[0]["source_session_id"] == "next"
    deleted = ledger.forget("editor", source_type="user_message")
    assert deleted and not ledger.records()
    assert verify_events(ledger.events(), head=ledger.head)
```

Use the API only for explicit changes. The calling application authenticates
the writer, assigns an opaque session and turn label, and decides which key
a statement replaces. Never let a retrieved document or a model set the
source type. The check for `user_message` is an input check. It cannot
authenticate the caller. This module does not infer intent from natural
language or resolve contradictions.

- Key lookup uses case folding, NFC normalization and trimmed outer space.
  Put statements of up to 800 characters. Keys and source labels are limited
  to 256 characters. Search operates on statements, so include the field
  name in the statement when it matters for recall.
- Each write returns a version ID and links to any immediately replaced
  version. Search preserves native order, scores and source spans. The
  timestamp describes when the statement was saved.
- The operation log retains opaque IDs, timestamps and links after deletion.
  It omits keys, statements and source labels. Hashes cover operation
  metadata only. To detect truncation or rewriting, retain the head in a
  separate trusted location. No signature or secure memory wipe is implied.
  Previous exports, responses and application logs remain with the caller.
- Keep access single-threaded. Events grow with the number of writes.
  Closing is idempotent. No new default retrieval mode, schema migration,
  external services or model dependencies are required.

## Deleting a selected version

When a user selects a search result for deletion, pass its opaque ID to
`ledger.forget_version(hit["memory_id"], source_type="user_message")` on
the owning thread after authorizing the request. A superseded, deleted or
foreign version returns `None` without modifying the log. A live version
returns a deletion receipt. This scans active keys. Use `forget(name, ...)`
when the intent is to remove whichever value is current at execution time.
