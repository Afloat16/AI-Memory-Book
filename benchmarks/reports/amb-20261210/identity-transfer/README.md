# Independent synthetic check of scoped subject retrieval

An agent wrote 22 short notes and 42 expected ID sets before inspecting the candidate, AMB files or public benchmark data. The brief specified English exports beginning with a lowercase identifier, optional aliases, scope tags and a user. The fixture was hashed before inspection. No query, document, expected ID, filter or provider was adjusted in response to results.

Each lookup asks for the set of notes filed under a subject and visible to a user in a scope. A name mentioned only in a sentence about someone else does not qualify. Only the text, user and scope tags are supplied as retrieval signals. Query gold fields are empty. The runner passes the unchanged PrecisionMemBench retrieval filter to the registered provider at k = 20 and compares unordered document ID sets locally. It also checks each returned ID against the original note's user and scope tags.

| Cases | Task | Exact sets |
| --- | --- | ---: |
| q01–q29 | Named subjects and aliases across users and scopes | 29/29 |
| q30–q37 | Unknown or inaccessible names | 8/8 |
| q38–q42 | Misspelled names | 4/5 |
| All | Exact ID set | 41/42 (97.62%) |

No query returned a note from another user or outside the requested scope. The sole miss was q42, “What do we know about Moss Radyo?” The expected note was a11, filed as `moss_radio`. The provider returned an empty set. The five-letter word “Radyo” differs by one substitution from “Radio”. The tested provider permits single substitutions only for words of at least six letters.

This is a small synthetic diagnostic. The 42 queries reuse 22 notes, and the identifier-first format is known in advance. The archive lookup labels include dated notes and open questions. The AMB filter rejects notes tagged as historical or open, but these examples express their status implicitly through dates or question wording. The result therefore does not establish that the system can filter out past or unresolved facts. The AMB scorer, pinned context and public fixtures are outside this test.

## Reproduction

Use the AMB environment with the identity provider registered and AI-Memory-Book installed with native support. From this directory, with the AMB environment activated, run

```bash
sha256sum --check transfer.sha256
MEMORY_BOOK_TEXT_BACKEND=native python -B run.py
sha256sum results.json
```

The script uses a temporary local store and rewrites only `results.json`. The optional `freeze.py` generator rebuilds the fixture and checksum. It is unnecessary for replay. The original measurements used Python 3.12.16 and AMB checkout `378f92ebb94d73b038541eb99321689cf5ed704d (same source tree as local commit d145f57)`. Two runs including a replay with PYTHONHASHSEED=7 produced byte-identical output.

| File | SHA-256 |
| --- | --- |
| transfer.json | ed44bdb98a88134dee7c7a00fd68af1fad0374391e5a8cc802583ec5ff23f508 |
| results.json | 67fb3f915db41b50dfc4dcf30a73a22f00f712d282252caeaf6cb9c5911f55e5 |
| ai_memory_book_identity.py | 350ecb54dcc578b70f95cbeeb18a621ccb360cbdb2421b41b7db9d1845425465 |
| precisionmembench.py | 5e844df71cb98c9c1a22fb7bdb85aa0b96bd0ee657786a776e9075317eda6bf3 |
