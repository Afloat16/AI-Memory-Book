# Shared-ranking execution recovery

## Preserved local result

The native differential suite completed **7 tests, 0 failures, 0 skips**.
Its unittest timer was 66.505 seconds; its complete process, including
imports, took 197.045422293 seconds. The exact log, execution environment,
source hashes and receipt are in [tests-attempt1](tests-attempt1/).

The first frozen synthetic execution exited with **code 120** after
**833.869039042 seconds**. Both `results.json` and `benchmark.log` were created
but contained zero bytes. The execution receipt and all empty outputs remain
in [synthetic-attempt1](synthetic-attempt1/). The source hashes were unchanged
before and after the attempt.

An immediate filesystem check reported 100% usage and only 80 KiB available.
This state, exit code 120 and the empty outputs are consistent with an output
write or flush failure. Because stderr was also empty, the original exception
was not recovered; this report does not invent an ENOSPC traceback.

The result file is opened only after the benchmark's `run()` returns, but that
control-flow observation cannot replace persisted raw measurements. **This is
a failed execution with no valid speed result or claim that all 432 timed
calls passed.** The 833.869-second process duration is not retrieval latency.
The successful seven-test result remains separate.

## Storage inspection and cleanup decision

The authorized workspace occupied approximately 537 MiB: the main checkout
about 340 MiB, including a 293 MiB required virtual environment, and original
evaluation data about 174 MiB. No project-root pip unpack, build or metadata
temporary directories remained. No source checkout, actual data, original
archive, virtual environment, failed receipt or cache was deleted.

Available filesystem space had already recovered to 1,110,204 KiB before any
cleanup and later read 1,114,264 KiB during read-only inspection. The deletion
list is empty; none of that recovery is attributed to this agent. Most disk
usage is outside the inspected workspace, and its cause was not investigated.
Exact observations and the empty deletion list are in
[storage-diagnosis.json](synthetic-attempt1/storage-diagnosis.json).

## Permitted recovery on a free hosted runner

The next attempt is execution recovery under the existing
[synthetic plan](synthetic-plan.json), not a new candidate-selection round.

1. Preserve the first failed attempt, its empty outputs and its diagnosis.
2. Use the same frozen implementation and plan hashes. Do not change ranking,
   allocation, guard, inputs, budgets, repetitions or acceptance criteria.
3. Run all six balanced rounds, three repetitions per arm and all twelve
   source/query/cache groups: 432 timed calls. Preserve every call and every
   group, including ties and slower results.
4. Record the actual new host, Python, SQLite, tokenizer, native binary hash,
   source identities and available disk before execution. Make enough disk
   available to capture outputs and failures; require a completed raw JSON.
5. Verify every persisted full span/receipt output against the frozen
   reference. Publish pooled p50/p95 and all six paired round-median ratios
   per group, including the worst group. Do not select the fastest attempt.
6. Keep the separately planned full 776-query original-source replay as its
   own gate. Synthetic equality is not complete public-corpus equivalence.

Any hosted timings describe that host and the prepared-index allocation/guard
boundary only. They are not native ingestion, source routing, official CLI,
LLM, end-to-end task latency, an accepted ranking or a new quality score.
No local repeat or new parameter trial was started after the storage failure.
