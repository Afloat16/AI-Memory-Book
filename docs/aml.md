# Agent Memory Leaderboard adapter

`python -m memory_book.aml` serves synchronous Textual/Coding Add/Search APIs
using the existing MemoryBook archive, segmentation and lexical retrieval. It
returns source evidence, never generated answers, and needs no model API key or
additional Python dependencies.

This is an integration implementation, not an AML score or completed official
submission. Cycle 2 evaluation ended November 4, 2026; official results were
published November 19. Check the current participation window:

- [Official rules](https://agentmemoryleaderboard.ai/rules)
- [Add/Search protocol](https://agentmemoryleaderboard.ai/api-guide)
- [Cycle 2 results](https://agentmemoryleaderboard.ai/results/cycle-2/)

## Local smoke run

Use a dedicated evaluation database, separate from personal conversations:

```bash
PYTHONPATH=src python -m memory_book.aml --db .memory-book-aml/evaluation.db --allow-unauthenticated-smoke
```

Unauthenticated operation is explicitly limited to loopback. From another terminal:

```bash
curl -sS http://127.0.0.1:8000/health
curl -sS http://127.0.0.1:8000/add -H 'Content-Type: application/json' -d '{"request_id":"smoke:chunk-1","user_id":"smoke:user-1","session_id":"smoke:session-1","messages":[{"role":"user","timestamp":1704067200000,"content":"The parcel retention is seven days."}]}'
curl -sS http://127.0.0.1:8000/search -H 'Content-Type: application/json' -d '{"query":"What is the parcel retention?","user_id":"smoke:user-1","top_k":100}'
```

Add echoes all three IDs exactly with `success: true`. Search returns
`{"data":[{"id":"...","content":"..."}]}`, adding `created_at` only when the
source has a known time. These checks establish integration, not quality scores.

## Authentication and deployment

Set `MEMORY_BOOK_AML_API_KEY` through the deployment secret manager, then run:

```bash
PYTHONPATH=src python -m memory_book.aml --db /data/aml/evaluation.db --host 127.0.0.1 --port 8000
```

`--api-key-env` selects another environment variable. Use a random high-entropy
key; do not put it in CLI arguments or URLs. Provide exactly one credential:
`Authorization: Bearer <key>`, `Authorization: Token <key>` or `X-Api-Key: <key>`.
`GET /health` is public. The shared key authenticates the evaluation platform;
`user_id` is the platform-controlled memory boundary, not an end-user credential.

Provide HTTPS, request/connection limits and process supervision at a reverse
proxy. The standard-library server defaults to loopback; an explicit public bind
requires a key. This module does not provision public hosting, TLS, platform
credentials, submissions or evaluation jobs.

## Persistence and isolation

Exact `user_id` values map to separate MemoryBook projects through full SHA-256
identities, without trimming or case folding. Search always uses the exact scope
and checks returned source references. Each Add chunk is an immutable core session
keyed by `request_id` within its user; chunks sharing a source `session_id` share a
chapter. Later chunks do not overwrite earlier chunks; Search spans all sessions.

The sidecar `<database>.aml-state.sqlite3` is only a request ledger and SQLite
write lock, not another retrieval engine. It serializes Adds across instances and
processes. The core source/index commits before the ledger and successful response.
Both use `synchronous=FULL`. Identical retries are no-ops; changed input under the
same ID returns HTTP 409. A retry repairs a missing ledger entry after checking
the immutable core source, covering crashes between the two commits.

Message order is preserved. Each provided Unix-millisecond timestamp is included
in evidence as both UTC ISO text and its original integer. Result `created_at` is
the earliest supplied timestamp in the source chunk. Unknown event times are not
replaced with ingestion dates in the external response. Back up the core, journals
and sidecar consistently or stop the service before copying them. The operator
handles evaluation-data retention; this adapter has no automatic deletion job.

## Repeated evidence

All packing modes fetch timestamps in one user-scoped ledger query for a
nonempty result. By default, repeated hits remain separate. Enable
`--distinct-evidence` or `AMLAdapter(path, distinct_evidence=True)` to request
up to three times top_k candidates (maximum 50, same character budget).
Within that response only, keep the first hit for each exact returned text
and source timestamp pair. Missing timestamps compare equal to one another.
Distinct events with identical snippets and no dates can therefore collapse.
Keep the default for counting tasks. No stored history is removed. The
result can contain fewer than top_k items.

## Explicit experimental packing

Default `--packing native` calls `MemoryBook.recall`. All modes use lexical
retrieval and `temporal="relevance"`; unknown event dates cannot gain priority
merely from recent ingestion. Optional multiple-choice `options` are validated
and ignored. No gold answers or benchmark labels influence retrieval.

Opt in with:

```bash
PYTHONPATH=src python -m memory_book.aml --db .memory-book-aml/evaluation.db --packing complete_turn --budget-chars 2400 --allow-unauthenticated-smoke
```

The Python equivalent is `AMLAdapter(path, packing="complete_turn")`. It calls
frozen `memory_book.evidence_pack.recall` (`complete-turn-v2` in this revision),
with the exact user project, relevance mode and final character budget. The
candidate pool is 20 pages or the requested result limit, whichever is larger,
with the existing 50-page cap. It ranks original turns and packs complete source
spans. It falls back to native excerpts if the leading candidate has a split turn
or no complete turn fits. The external AML JSON schema stays the same.

`--packing complete_turn_fast` (or `AMLAdapter(path, packing="complete_turn_fast")`)
selects the opt-in `memory_book.evidence_pack_fast.recall` implementation. It
preserves the frozen v2 retrieval policy and public payload, while deferring
unused lexical work and avoiding repeated trial-context construction. Customized
runtime hooks and cached requests delegate to the reference implementation.
The implementation identifier is `complete-turn-v2-equivalent-v3`; retain that
identifier and the source revision when measuring latency. This option has no
separate accuracy or official leaderboard claim. Use a new run label for it.

This is an experimental optimization from independent retrieval diagnostics,
with no verified AML score. Benefits depend on budget and source structure;
short-budget diagnostic improvements do not establish an AML ranking or universal
gain. Native remains the default, including its 100,000-character budget. Freeze
and record the packing mode, budget, source commit and dependencies for each run.

## Capacity and remaining limitations

| Setting | Behavior |
|---|---|
| Top K | Integer 1–1,000; at most the requested count and at most 50 pages |
| Character budget | 100,000 by default in either mode; configurable down to 256 |
| Page size | 900 by default; configurable with `--page-chars` |
| Query | At most 8,000 characters |
| HTTP body | At most 32 MiB; UTF-8 JSON and one Content-Length |
| Add | At most 50,000 messages and 8M source characters including timestamp annotations |
| Identifiers | At most 4,096 characters each |
| Media | Text/code strings; multimodal content arrays are rejected |
| Timeouts | 30-second socket I/O timeout; bounded database lock waits |

The budget includes internal citations, so fewer pages or excerpts may be
returned. The adapter preserves the selected mode's order and omits optional
scores. The 50-page cap respects AML's Top K upper-bound contract but may reduce
long-history recall. It does not add dense vectors, learned fact extraction,
cross-chunk neighbors, semantic contradiction resolution or an agent executor.
AML's documented open-source restrictions are `text-embedding-v4` for embeddings
and `gpt-4o-mini` for LLM components; adding these requires compliant provider
configuration and measured validation. API compatibility is not formal eligibility.
The official platform supplies Answer/Eval and decides publication after review.

## Tests

```bash
PYTHONPATH=src python -m unittest tests.test_aml -v
```

Tests exercise instant/persistent retrieval, exact isolation, incremental and
cross-session chunks, duplicate/conflicting/concurrent writes, ledger recovery,
timestamps, Top K, opt-in packing scope/budgets, HTTP authentication, invalid JSON,
oversized bodies and sanitized errors. These are correctness checks, not a
substitute for a benchmark run.
