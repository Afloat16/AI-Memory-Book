# 0.14.0.dev1 source preview

This is a development snapshot. The published installer and release checks
still target v0.13.0. To try this snapshot in a fresh virtual environment,
run `python -m pip install .` from the checkout, then
`python -m memory_book --version`. For an existing archive, back it up first.
The default recall implementation, schema and storage format are unchanged.

| Need | Interface | Main boundary |
| --- | --- | --- |
| Locate complete original messages | [DocumentIndex or search-messages](document-index.md) | Fresh in-memory snapshot per project, potentially large output |
| Review action and observation history | [trajectory_evidence](trajectory.md) | Per-call snapshot with a UTF-8 byte limit and explicit omissions |
| Look up a named glossary entry | [named_recall.recall](named-recall.md) | One short user note per session, explicit authorized project |
| Answer a named lookup in fewer pages | [topic_recall.recall or --focus-topic](topic-recall.md) | Can omit alternative evidence |
| Keep factual records separate from instructions | [TopicCatalog](topic-catalog.md) | Caller classifies sources and supplies dates |
| Follow changes in short first-person notes | [OrderedNotes](ordered-notes.md) | Limited English grammar and one authenticated writer |
| Remove exactly the selected version | [PreferenceLedger.forget_version](preference-ledger.md) | One ephemeral ledger per owner |
| Resolve a named document in a shortlist | [HeadingIndex](../src/memory_book/source_routing.py) | Requires a valid fallback and an authorized list of headings |

For heading disambiguation, initialize `HeadingIndex(headings)` with a stable
sequence of document introductions and call `prefer(title, fallback=0)`.
The result contains a zero-based index, matching counts and a decision reason.
Only a unique strong match may replace the supplied fallback. Numbered editions
need direct numeral evidence. The index sees at most 4,096 characters per source.
Use the original scoped retriever to choose a fallback. Rebuild the index after
source or permission changes. Never supply file names or private identifiers as
headings. See the [synthetic controls](../tests/test_source_routing.py).

The [note adapter comparison](../benchmarks/reports/round15-20261216/benchd/)
includes exposed public tasks. Local results and upstream submission status
must be tracked separately. No paid service is required by these modules.
