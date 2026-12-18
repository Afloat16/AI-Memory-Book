# Long-conversation source selection

The selector is scoped to one ordered history. It builds AI-Memory-Book's
DocumentIndex over the prior user messages. It creates one supplementary
SQLite FTS5 Porter index for assistant replies. Both indices are reused
across questions. A history change requires a new selector. The public
interface accepts dated blocks and text turns, then a text question. It
never receives reference IDs, labels, rubric entries or question categories.

The user index blends stemmed and literal retrieval. Additional searches
split multi-part questions on punctuation and connectors. A matched
assistant reply boosts its preceding user turn. Personal statements get
a modest boost. Nearby user turns can supply missing context. Sequence
questions reserve some capacity for distinct matching time blocks.
Questions asking about previous replies or summaries give replies more
space. The selector puts retrieved rows back into date and source order.
Turn numbers are one-based within each block. The renderer uses excerpts
for long turns. The total UTF-8 budget is 38,000 bytes including newlines
between blocks and excluding the upstream question and prompt.
No retrieval guarantee extends to omitted text. The synthetic test uses
unambiguous English topics and explicit updates.

The 100 generated blocks contain 20,000 messages. Twenty queries each
refer to an initial statement and two updates. The selector retained all
60 target user statements in source order. Both text backends produced
the same digest. These are generated source-retention checks only.

Use a pinned AI-Memory-Book tree with Python 3.12 and SQLite FTS5. Build
the optional native text extension before selecting the native backend.
Run in the directory containing selector.py, with BOOK set to the checkout.

```bash
export PYTHONPATH="$BOOK/src"
for backend in python native; do
  export MEMORY_BOOK_TEXT_BACKEND="$backend"
  python -B -m unittest test_selector
  python -B probe_selector.py > "check-$backend.json"
done
cmp check-native.json check-python.json
```
