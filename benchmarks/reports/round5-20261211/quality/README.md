# Round 5: bounded native-anchor development experiment

This experiment tests whether a small native-retrieval anchor can recover
evidence lost by the frozen hybrid reranker. It changes only up to three tail
slots; the first five hybrid positions remain protected. It is separate from
the model-computation cache and legal-window experiments.

The only three candidate policies use one, two or three native anchors.
Selection uses the already exposed LoCoMo conversations 0 and 1: 304 inputs,
302 scoreable under the unchanged official scorer. Cached, byte-pinned Round
4 hybrid features are reused for development only; the native rankings are
freshly computed from the same original speaker/text sources. No benchmark
category, gold evidence or answer reaches either retriever or the selector.

The pre-score plan fixes source identities, candidate count, selection and
promotion rules. If every candidate fails its development gate, preserve all
results and stop this hypothesis without a full-corpus run. Any selected
candidate must be frozen before complete evaluation. Both development and
full public suites are exposed regressions, not independent holdouts.

## Result: all three candidates rejected

The unchanged scorer exactly reproduces the existing frozen hybrid's
development metrics. Every proposed native-anchor policy reduces all three
primary recall metrics, so none advances to a full-corpus evaluation.

| Native anchors | Hit@10 | Macro evidence recall@10 | All-evidence recall@10 | Decision |
|---|---:|---:|---:|---|
| 0: frozen hybrid control | 91.3907% | 87.2296% | 83.4437% | Retain |
| 1 | 90.7285% | 86.5673% | 82.7815% | Reject |
| 2 | 90.7285% | 86.4845% | 82.7815% | Reject |
| 3 | 90.3974% | 85.9051% | 81.7881% | Reject |

The native-only diagnostic is 66.5563% / 62.1799% / 58.2781%. This illustrates
that its strong ConvoMem baseline does not make a useful unconditional anchor
for this LoCoMo development sample. No category-dependent exception or extra
parameter was added after these results. The three policies are retained as
failed attempts, not leaderboard submissions.

`development/ranks.json.gz` losslessly stores the exact original JSON bytes
and all five complete ranking populations, including both controls. Its
uncompressed digest is recorded in `development/completion.json`. The plan,
started/completion receipts, complete metrics and decision are preserved.

Reproduce into a fresh output directory, using the same pinned data and core:

```sh
PYTHONPATH=. python benchmarks/reports/round5-20261211/quality/develop.py \
  --data /absolute/path/to/locomo10.json --output /absolute/path/to/new-output
node benchmarks/reports/round4-20261211/dialogue/score_development.mjs \
  /absolute/path/to/locomo10.json /absolute/path/to/bench-metrics.ts \
  /absolute/path/to/new-output
```

The scorer is the original MemOS `aa01c7e` metric module with SHA-256
`b057679e1e1b1376605f3ee3dd01b4881f134869fc70c4534469680546581dd8`.
