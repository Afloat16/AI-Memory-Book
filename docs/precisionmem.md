# PrecisionMemBench integration

This is a thin API adapter for [PrecisionMemBench](https://github.com/tenurehq/precisionMemBench),
reviewed against upstream commit `61a712a1754e7d27b6dee42da32a2c214b003ece`.
The wrapper imports no benchmark corpus, expected result, test case, answer, or
scoring implementation. It calls the existing `MemoryBook.ingest` and
`MemoryBook.recall` methods. Adding this integration is not a benchmark result,
an accepted submission, or an official leaderboard rank.

## What is evaluated

The [upstream submission guide](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/SUBMITTING.md)
accepts a public-source container wrapper through a pull request. Maintainers
run the submitted service themselves and publish their results; self-reported
scores are not accepted. The README describes 77 single-turn cases and 12
session assertions. Record the actual complete runner output and denominator,
including every negative/empty case, for any measured result.

This is a small, precision-focused diagnostic authored by a memory provider.
It is useful for retrieval, isolation and update failures, and does not measure
end-to-end QA or replace larger LongMemEval / LoCoMo evaluations. It requires no
answer model or LLM judge. This adapter uses CPU lexical retrieval only: no
embedding model, model download, inference endpoint, API key or telemetry client.

## Protocol and unchanged retrieval settings

| Request | Translation |
| --- | --- |
| `POST /add` with `text`, `user_id`, `metadata.beliefId` | One native source session containing one user message with the supplied text. |
| Repeated `(user_id, beliefId)` | Re-ingest the same native session, replacing its prior text through the native update operation. |
| `POST /search` with `query`, `user_id`, optional `limit` | Call native `recall` for that user's project; return the native first-hit order, scores and excerpts. Default limit is 20. |
| `DELETE /reset` | Delete every project in this service's private archive and clear all ID/scope maps. |

`beliefId` is an opaque map key. It is never appended to text, used as a search
term, or used to choose a retrieval strategy. Internal source IDs depend only
on insertion order. Different users may use the same belief ID. User and scope
identifiers are case- and whitespace-sensitive; their hashed native identifiers
do not enter the indexed message text. Display titles are constant.

The native constructor defaults remain unchanged: adaptive segmentation,
`max_page_chars=900`, `min_page_chars=400`, similarity threshold `0.12`, and
native cache configuration. Search forwards only `query`, `project`, `chapter`
and the requested `limit`; native defaults therefore retain `budget_chars=2400`,
`strategy="book"`, `temporal="auto"`, `semantic=False`, `coverage=False`, and
the native cache. Ingestion times come from the core because this API supplies
no source timestamp. There is no wrapper score threshold, reranker, query
expansion, supersession classifier, or benchmark-specific branch.

The service accepts limits from 0 through 50. Zero returns no results; values
above the native maximum are rejected instead of silently clamped. Native
character budgeting may return fewer results than requested. A long belief
can produce multiple pages; only its first returned native page is exposed,
without backfilling, aggregating scores or fetching extra candidates. The
`memory` response field is that page's native excerpt, not an invented answer.

### Scope and optional fields

The actual [base runner adapter](https://github.com/tenurehq/precisionMemBench/blob/61a712a1754e7d27b6dee42da32a2c214b003ece/src/adapters/baseAdapter.ts)
sends `metadata.scope` on add and `scope` on search. A supplied scope must be one
nonempty string. Each scope maps to a native task/chapter inside that user's
project. A scoped search passes the chapter to `recall`, so filtering happens
inside native retrieval before its candidate limit. Unknown scopes return no
results. Arrays, objects and explicit `null` are rejected with HTTP 422; no
first-element selection or cross-scope fallback is performed.

If add omits scope, it writes to a distinct unscoped chapter. If search omits
scope, it searches all chapters of that user and never other users. Configure
upstream `supportsMultiScope=false`: its unchanged runner splits a multi-scope
request into individual searches and combines them itself.

The runner already serializes canonical names and aliases into `text`. Its
additional top-level `aliases` array is accepted but not appended again.
Additional metadata such as `type`, `pinned`, and `superseded_by` does not enter
the index and receives no wrapper-specific interpretation. The wrapper does
not add type routing, pinning, relation expansion or supersession semantics;
any processing by the unmodified official harness remains the harness's own
behavior. Configure `supportsUpdate=false`: the official session adapter
updates aliases by re-sending `/add` with the same ID and newly serialized text.

## Run locally

From this repository, install the transport dependencies into the evaluation
environment and start one process:

```bash
python -m pip install -e . fastapi==0.141.1 uvicorn==0.52.1
python -m benchmarks.precisionmem_service
```

The service listens on port 8080. Alternatively, from the repository root:

```bash
python -m uvicorn benchmarks.precisionmem_service:create_app --factory --host 0.0.0.0 --port 8080 --workers 1
```

These are exact transport versions available in the development environment,
not a complete container lock. A final submission must pin the source commit,
Python base-image digest and all transitive dependencies in its build artifact.
Do not use multiple Uvicorn workers or replicas: each process intentionally
owns a fresh temporary database and its associated in-process ID map. Threads
are serialized; every operation opens and closes its own SQLite connection.
Restarting starts a clean service that must be seeded again. Normal shutdown
removes the temporary archive. No personal archive path is accepted.

Run the synthetic integration tests with:

```bash
python -m unittest tests.test_precisionmem_service -v
```

The store tests require only AI-Memory-Book and the standard library. The two
HTTP tests require FastAPI and `httpx` (development version `0.28.1`) and are
explicitly skipped when those optional dependencies are unavailable. They use
fresh synthetic text, not the official benchmark cases or their expectations.

## Upstream registration and submission checklist

Keep the upstream test files, fixture corpus and scoring code unchanged. Add
one provider entry in `providers.config.json`, using this configuration:

```json
{
  "ai-memory-book": {
    "envVar": "AI_MEMORY_BOOK_URL",
    "defaultUrl": "http://127.0.0.1:8080",
    "seedDelayMs": 0,
    "supportsUpdate": false,
    "supportsMultiScope": false,
    "waitAfterSeed": false
  }
}
```

This is an entry to merge into the existing provider map, not a replacement
for it. The runner is synchronous with this service: `/add` returns after
native ingestion and indexing have completed. Use the provider-selection and
reporting commands from the pinned upstream runner for both suites. Freeze
the implementation and its hashes before examining full benchmark outcomes.

For the author submission, put the readable service source, a pinned
`Dockerfile`, `docker-compose.yml`, and `SUBMISSION.md` under
`wrappers/ai-memory-book/`. The benchmark service module can be copied there
and run directly after installing the pinned public AI-Memory-Book source;
it imports only the installed `memory_book` package and optional HTTP runtime.
Do not rely on `benchmarks` being part of the Python wheel (it is not).

Suggested submission facts, to fill only after the artifact is frozen:

- Provider: AI-Memory-Book, with the exact evaluated source commit.
- Repository: <https://github.com/Afloat16/AI-Memory-Book>.
- Embedding model: none; native SQLite lexical retrieval.
- LLM: none.
- Network behavior: no inference, embedding or telemetry endpoints; the
  service receives HTTP requests from the official evaluation harness.
- Notes: native 2400-character context budget, requested top-k capped by a
  documented 0–50 API range, first-page ID de-duplication, single-string native
  chapter scope, one worker, fresh state on restart, and ignored optional
  metadata as documented above.

Publish the maintainer-produced result only after they have run the wrapper
and accepted it. A local upstream run is reproducibility evidence and must be
labeled separately from official acceptance or leaderboard placement.

## Reproducible container and hosted validation

The complete source submission is in
[`benchmarks/competitors/precisionmembench`](../benchmarks/competitors/precisionmembench/).
It contains the exact frozen service copy, Dockerfile, Compose file, submission
description, provider-map entry, and the following immutable inputs:

- Public core commit `38c4b88d9efb908f879e18f7a097aa8bbe15e8a9`; 34 selected
  source/license/packaging files, totaling 771,847 bytes, each with its SHA-256.
- Python 3.12 Linux amd64 base-image index
  `sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64`.
- Thirteen exact runtime wheel versions and SHA-256 hashes, totaling 3,281,579
  download bytes. The build performs `pip check` after installing only these
  wheels. It does not install a compiler or download the repository archive.
- The existing Python reference text backend selected explicitly by
  `MEMORY_BOOK_TEXT_BACKEND=python`; retrieval policy and the frozen service
  remain unchanged.

The container has no infrastructure-service dependency and needs no credentials.
From its directory, `docker compose up --build --detach --wait` builds the
pinned source and starts the single-worker service. The source fetcher checks
all file hashes, and the image checks the frozen service hash before starting.

The [PrecisionMemBench workflow](../.github/workflows/precisionmembench.yml)
builds the actual Docker image on a clean hosted runner and records its image
ID, dependency list, source verification, resolved Compose file, and CI identity.
It executes both upstream suites separately using Node 24.22.3 and the pinned
upstream `npm ci` dependency graph. It checks complete case/turn identity
coverage, denominators, assertion status, fresh ingestion, the AVA TAP test
plan, and every observed HTTP response status. An assertion failure is a valid
measured failure; an interrupted or incomplete run fails validation. The
workflow retains both reports and partial evidence even when validation fails.

The controller's `--upstream` argument requires a **separate checkout whose HEAD
is exactly** `61a712a1754e7d27b6dee42da32a2c214b003ece`. It is not intended to
point at the fork after committing this wrapper, because that commit necessarily
has a different HEAD. For local reproduction, use a fresh pinned checkout:

```bash
python benchmarks/competitors/precisionmembench/run_official.py prepare --upstream /path/to/pinned-precisionmembench --output /path/to/new-evidence-directory
python benchmarks/competitors/precisionmembench/run_official.py run --upstream /path/to/pinned-precisionmembench --output /path/to/new-evidence-directory
```

Start the copied wrapper's Compose service and run upstream `npm ci` between
those commands. The final `verify` mode also requires the service access log.
Maintainers evaluating an accepted wrapper on their own checkout can instead
run their unchanged official commands directly, as two separate invocations:

```bash
MEMORY_PROVIDER=ai-memory-book RESEED=true node node_modules/ava/entrypoints/cli.js --timeout 10m src/retrieval.external.eval.test.ts
MEMORY_PROVIDER=ai-memory-book RESEED=true node node_modules/ava/entrypoints/cli.js --timeout 10m src/session-retrieval.external.eval.test.ts
```

The hosted workflow also compares per-case scoring evidence with the frozen
local reports. It excludes only each row's retrieval latency from this quality
comparison; ingestion time and run provenance are retained separately. Hosted
reproduction and maintainer leaderboard acceptance remain distinct milestones.

## Optional lexical selection and independent score checking

The development branch also provides an explicit
`memory_book.precision_recall.recall` entry point, identified as
`lexical-frontier-v1`. It selects an ordered subset of already-budgeted native
evidence; original recall remains the default. It does not change the frozen
wrapper submitted in upstream PR #22.

The [complete frozen comparison](../benchmarks/reports/precision-recall-20261209/README.md)
records 27/77 single-turn strict passes versus native's 23/77, while preserving
the two compound-question recall regressions and one session recall
regression. Session strict passes remain 0/12. The candidate therefore stays
experimental. Its non-null precision denominator changes from 61 to 60;
read the complete metric table before comparing means.

The standalone `benchmarks.audit_precision_experiment` checks saved reports
against the pinned official fixtures and scoring definitions. It independently
recomputes scores and denominators, verifies the frozen source/protocol and
artifact hashes, and records improvements and regressions. An intact, fully
executed report may contain many failed assertions; audit success is evidence
integrity, not a quality pass or official placement.

The [precision experiment workflow](../.github/workflows/precision-recall-validation.yml)
covers core retrieval, both services, the controller, auditor, dependency
bundle, and precision tests. It runs for matching pull requests and main
pushes, with a manual trigger retained. This prevents a core or harness change
from silently retaining an obsolete experimental result.
