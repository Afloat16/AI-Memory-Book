# Long-archive retrieval

`Selector` accepts one immutable history. Supply lists of dated blocks containing
speaker and text, then call `search` with a single question. Close the selector
when the store changes or the user signs out. The reader receives one JSON
line per matching block, sorted by conversation date and original position.
Rows within each block have the form `[turn, speaker, excerpt]`, with one-based
positions. The date belongs to the conversation. Ellipses indicate excerpts
and position gaps allow the reader to distinguish separate exchanges. Some
original messages can themselves contain ellipses.

## Retrieval

1. Index user text in AI-Memory-Book's DocumentIndex and assistant text in
   SQLite FTS5. Search the entire question and its constituent clauses.
   Personal statements, user messages introducing a matched reply and nearby
   turns get extra weight. Explicit time language increases the range of
   matching dates considered. The first selection fits 38,000 UTF-8 bytes.
2. Add infrequent terms connected to self-identifications, likely actions and
   nearby first-person statements. Discount repeated boilerplate and hypothetical
   language. Keep shorter windows for the additions. This stage fits 98,000
   bytes and preserves the first stage's text.
3. Replace the repeating field names in each row with a positional array.
   Use the freed space and another 6,000 bytes for first and last mentions
   of uncommon question terms, related reports sharing rare words with strong
   matches, and short nearby updates. The latter search stops at each block
   boundary. Replies with a known parent bring that user message with them.
   Every selected row preserves the original speaker, date, position and text
   window from earlier stages. The final cap is 104,000 bytes, including
   newlines and JSON syntax. It excludes the question and reader instructions.

Retrieval uses neither answer generation nor reference metadata. The user
and reply indexes are local and reused per conversation. Evidence windows
can omit key details. A retained message ID cannot establish that the reader
saw the required words. A long input can also include distracting matches.

## Generated regression checks

The original 20-question history with three explicit updates per question
retains 60 of 60 statements in order. A harder development history contains
100 conversation blocks and 20,000 messages. The check counts a match only
when the exact target span appears at the correct date and turn. A question
counts as complete if all targets appear in order. These histories were
available during development. Neither test measures answer quality.

| Selection | Spans out of 228 | Complete out of 30 | Total history bytes |
| --- | ---: | ---: | ---: |
| Initial 38k | 121 | 1 | 1,138,742 |
| Compact 98k | 197 | 14 | 2,939,024 |
| Packed 104k, lexical continuation | 201 | 14 | 3,118,284 |
| Packed 104k, cross-date evidence and updates | 214 | 21 | 3,118,394 |

`control.py` runs a post-freeze comparison only on the generated history.
It preserves both prior selections, the array format, the excerpt widths
and the 104,000-byte limit. The last stage fills remaining capacity from
the initial lexical scores. The final system retains 104 of 110 multi-session
spans and 110 of 118 ordering spans. See [probe.json](probe.json) and
[control.json](control.json). The [pipeline instructions](PIPELINE.md)
include the environment setup.

```bash
for backend in python native; do
  export MEMORY_BOOK_TEXT_BACKEND="$backend"
  python -B -m unittest benchmarks.omni_beam10.test_selector \
    benchmarks.omni_beam10.test_dates benchmarks.omni_beam10.test_compact
  python -B -m benchmarks.omni_beam10.probe_selector > "original-$backend.json"
  python -B -m benchmarks.omni_beam10.probe > "hard-$backend.json"
  cmp "original-$backend.json" "$BOOK/benchmarks/omni_beam10/native.json"
  cmp "hard-$backend.json" "$BOOK/benchmarks/omni_beam10/probe.json"
done
python -B -m benchmarks.omni_beam10.control > ablation.json
cmp ablation.json "$BOOK/benchmarks/omni_beam10/control.json"
```
