# Agent Memory Bench integration check, 2026-12-16

This is a local installation and data conversion check for [GiulioDER/agent-memory-bench](https://github.com/GiulioDER/agent-memory-bench).
No Claude Code task, paid API call, task score, admission decision or organizer ranking
is represented. The four adapter files are the only proposed upstream changes. The
organizers control registration, review, preregistration, execution and publication.

Use the upstream source at `f460123bf7cc951bf09af8ccb37135d365c42211` with
the proposed `adapters/ai_memory_book` directory applied. The combined Git tree
is `db29385c91b9443cc1785d0d5cc640acc84a1a18`. The submission policy calls for
a publicly shipped product. We used the [v0.13.0 release wheel](https://github.com/Afloat16/AI-Memory-Book/releases/tag/v0.13.0)
for CPython 3.12 on Linux x86_64, SHA-256
`340579e1fabcce75a6e05d5c38fbe22601f116b055fceb3972bcd737f0f680fe`.
The source tag points to `4977ebc13e9da10a8fa4cb95f39e2c533aabe790`.
The test venv used CPython 3.12.16 and inherited installed dependencies,
including MCP SDK 1.29.0. The product interpreter ran in isolated mode.

## Evidence

- `replay.py` verifies the public manifest and imports all 196 transcripts
  using the canonical importer. It opens the resulting SQLite database
  read-only and checks each neutral ID, first timestamp, project, text role,
  text body and tool payload. The 2,281 events contained 1,463 tool payloads.
  Events with both text and a tool yield two messages. All 2,283 messages
  matched. `result.json` records a complete replay. Wall time varies.
- `smoke.py` uses a synthetic two-session feed to check namespace and digest
  handling, the shared prompt, allowlist, stdio MCP initialization, all seven
  read-only tool names, one real recall including a tool result and source,
  and rejection of an out-of-scope project. The first task and an unrelated
  second task see identical MCP settings. This does not exercise Claude's
  own process startup or the live admission gate.
- 94 selected upstream tests passed under pytest 9.2.0. Ruff 0.17.7 passed on
  the adapter. The tests exercise harness behavior, separate from the direct
  product checks above. The local dependency set emitted one pytest plugin
  deprecation and a Pydantic field warning at MCP startup.

## Reproduce

Start in a directory with the above checkout in `upstream/` and these
scripts in `report/`. Install the product and MCP dependencies in a new
Python 3.12 venv with SQLite FTS5. The scripts need no network after setup.

```sh
set -eu
python3.12 -m venv product
export AI_MEMORY_BOOK_VENV="$PWD/product"
product/bin/python -m pip install -r upstream/adapters/ai_memory_book/pins
product/bin/python -IB report/smoke.py upstream
product/bin/python -IB report/replay.py upstream
```

Use a separate environment for the benchmark's development requirements.
From the proposed upstream checkout, run the following checks.

```sh
python -m pytest -q tests/test_namespace_guard.py tests/test_adapters.py tests/test_gate.py tests/test_instruction_fairness.py tests/test_neutral_corpus_names.py
ruff check adapters/ai_memory_book
```

Submitted as [#124](https://github.com/GiulioDER/agent-memory-bench/pull/124).
Use [the submitted checkout](https://github.com/Afloat16/agent-memory-bench/tree/d4e6181d606d1f9fb24a266d6aa89c307e83e4a4)
for the combined tree above.
