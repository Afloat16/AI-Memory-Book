# ContextArena offline adapter check

[The upstream project](https://github.com/huangpufan/SSOT-CONTEXT-bench/tree/a1c57df7b31fc2d007a94b81e2bf4f2d78f7ae27#submitting-a-new-adapter-prs-welcome)
accepts adapter PRs with reproduction parameters. A frozen comparison cannot
be changed by this preparation run. Future inclusion and scoring depend on
the maintainers.

The [patch](context-arena.patch) targets that exact revision. It uses
AI-Memory-Book at `b40e9eddd0aa26a47f9867ae5b6732e7da734ef9` so the upstream
experiment can run independently of the v2 preview. It leaves scoring,
fixtures and previous results intact. The adapter snapshots the initial
entry and allowed owner files only. It builds a fresh in-memory book on each
lookup, including the ingestion cost. The agent must check current files
after changes. The snapshot does not track subsequent edits.

1. Apply with `git apply --check /path/to/context-arena.patch` and
   `git apply /path/to/context-arena.patch` in a clean upstream checkout.
2. Use the patched benchmark README to stage the pinned peer in a clean
   environment. Use SSOT-CONTEXT bundle `0165d59fb41163d6e19f24040c3bf50b2be99f30`.
3. Run from the benchmark root with a fresh output directory.

```sh
python3 tests/benchmark/context_arena.py --prepare \
  --bundle ../SSOT-CONTEXT --output /tmp/arena-memory-book \
  --arms plain,ai_memory_book --suites all --scale 150 --repeats 1
```

On 29 December, preparation succeeded for all 66 units (33 scenarios,
two arms). The offline test selection passed 55 and skipped two optional
environment checks for namespace mounts and QMD. The all-peer smoke test
also logged unavailable peers. The dedicated pair above had zero setup
failures. We did not execute a live model or measure a score.

The [older panoramic run](https://github.com/huangpufan/SSOT-CONTEXT-bench/blob/a1c57df7b31fc2d007a94b81e2bf4f2d78f7ae27/tests/benchmark/results/2026-12-02-contextarena-oss-sota-v5.30.json)
has 12 arms and 216 observed units. Eight external projects and SSOT
give nine distinct projects after grouping SSOT with SSOT plus search and
excluding plain and append-only controls. The later seven-arm Stage 3A
highlight contains just five distinct projects by the same rule. Neither
table lists this adapter.
