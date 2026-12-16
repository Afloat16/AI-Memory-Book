# Experimental local adapter for agent-memory-benchmarks

[Issue #311](https://github.com/RonsenbergVI/agent-memory-benchmarks/issues/311)
proposes this integration. Maintainer agreement and upstream integration are
pending. No judged score, ranking or acceptance is implied.

The target is [RonsenbergVI/agent-memory-benchmarks at 41b00279](https://github.com/RonsenbergVI/agent-memory-benchmarks/tree/41b0027954b5b083998f20c5d2e0a32789bb2e2d).
This directory is a standalone experimental package for that harness.
Use an isolated Python 3.13 environment with this AI-Memory-Book checkout
and the pinned upstream harness installed. Install this directory as an
external plugin with no other integration named `src` in the environment.

```sh
python -m pip install --no-deps --no-build-isolation .
amb systems
python -m unittest discover -s tests -p '*_test.py'
```

These commands require the upstream dependencies and Hatchling.

The entry point creates a fresh SQLite in-memory book for each sample.
Each incoming turn is a quoted speaker line using the upstream
`Session.dated` method. Parsed session dates are carried into the provider.
Unparseable dates remain absent from the delivered lines. Hashes separate
the internal conversation and session addresses from searchable text.
The provider sees no question labels, gold answers or evidence annotations.
One owner thread serializes all SQLite calls, including searches from
background tool threads. The agent receives only native excerpts and scores
through upstream `SearchToolset.record`. Original source identifiers remain
in the observation records. No model runs inside the adapter.

The direct Python SDK uses its ordinary lexical policy, default character
budget and a result limit bounded by the requested k and the provider cap
of 50. Use fresh runs only. There is no persistent state for `--keep` or
`--reuse`. Leave the memory model and embedding flags unset.

## Local checks

The small synthetic tests exercise scoped ingestion, source provenance,
callback accounting, worker-thread search, cleanup and model rejection.
The real upstream CLI discovered the installed adapter via `amb systems`.
All six tests passed on Python 3.13.5 with the Python text backend, upstream
revision 41b00279, Pydantic 2.14.1 and pydantic-ai-slim 2.57.0. The local
test environment used only the dependencies needed for discovery and these
contracts. No question agent, judge, containers or dataset scoring ran.
