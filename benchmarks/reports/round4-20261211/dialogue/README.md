# Frozen semantic-candidate experiment — 2026-12-11

**Development candidate, not a promoted provider or an accepted leaderboard
result.** The next gate is one complete, source-audited regression over the
previously exposed public LoCoMo data. No full-corpus score is claimed by the
development work recorded here.

## What changed

The existing neural provider sometimes misses relevant turns before reranking:
several development evidence turns are absent even from its first 80 lexical
candidates. The optional `HybridDialogue` adds a second candidate source using
the project's existing, pinned `SemanticModel`. It encodes the original
speaker/text utterances and unions the top 40 semantic candidates with the
frozen provider's first 40 lexical candidates. Deduplication keeps the pool at
80 individual original turns or fewer.

The selected policy retains the frozen provider's first **five** results. It
fills the remaining slots by cross-encoding the union. Its own-turn/context
mixture is 0.25/0.75; its additional retrieval-rank fusion weight and neighboring
turn penalty are both zero. Every returned slot remains one original source
turn. No answers, evidence labels, categories, benchmark IDs, or earlier
questions enter the retrieval interface.

The original first-40 cross-encoder calls run separately from the added
candidates, including the original short final batch. This prevents the new
candidates from changing padding or logits of the baseline block.

## Development evidence and selection

Only conversations 0 and 1 were used in this round's selection: 304 submitted
questions, 302 scoreable under the unchanged upstream scorer. Both conversations
had already been used in earlier rounds. The remaining conversations are also
public data evaluated in earlier project rounds, so the upcoming full run is
a regression check, not a new hidden holdout.

| Development metric | Frozen neural provider | Selected semantic union |
|---|---:|---:|
| Hit@10 | 90.0662% (272/302) | 91.3907% (276/302) |
| Macro evidence recall@10 | 85.9327% | 87.2296% |
| All-evidence recall@10 | 82.1192% (248/302) | 83.4437% (252/302) |
| Multi-hop all-evidence recall@10 | 27.9070% (12/43) | 30.2326% (13/43) |
| Multi-hop Hit@10 | 76.7442% (33/43) | 74.4186% (32/43) |

The paired changes include eight hit improvements and four losses, and nine
all-evidence improvements and five losses. Conversation 1's hit rate falls
from 91.4286% to 90.4762%, despite its higher all-evidence recall. These are
small development gains with real regressions; they do not establish a
generalization benefit. The multi-hop weakness is not resolved.

All **28 new configurations** are retained, including rejected candidates:

1. Twelve cached-logit collection/diversity policies produced no all-evidence
   improvement and were rejected.
2. Eight fresh semantic-union fusions with only three protected baseline
   results regressed the overall metrics and were rejected.
3. Eight bounded follow-up policies protected five or eight baseline results.
   The selected five-protected, zero-fusion policy improved all three overall
   recall-family metrics and was frozen before the full regression.

The upstream development history separately records 213 earlier configurations
and a nine-trial conversation-0 screen. This work does not restart that count
or describe reused public development material as unseen.

During the fresh development inference, the original provider was executed
independently for every question. **All 304 independently produced baseline
rankings exactly matched the preserved first-40 block** in the new candidate.
This is a same-host batching/parity result; it does not claim identical neural
rankings across hardware.

## Measured development costs

Fresh development inference took 657.42 seconds including both methods and
source indexing. The independently executed baseline search averaged 782.79 ms
per query; hybrid **feature generation** averaged 1,326.77 ms, about 1.69 times
as much. The latter excludes the separately scanned selection step and must
not be represented as a measured final-provider latency. Median candidate count
was 68, with a mean of 66.64 and a 95th percentile of 77.

Indexing both development conversations took about 0.078 seconds for the
baseline and 14.836 seconds for the semantic union, excluding initial model
loads. The optional embedding model adds 118,453,870 bytes of ONNX weights and
9,081,518 bytes of tokenizer data. The candidate therefore needs an actual
full-data quality gain to justify its added cost.

The cross-encoder remains the pinned
[`cross-encoder/ms-marco-MiniLM-L6-v2`](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2/tree/233902d25c440f23af6f7d6e94d2946bac0bee0a).
The added embedding model is the already supported
[`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/tree/e8f8c211226b894fcb81acc59f3b34ba3efd5f42).
Exact bytes, hashes, source revisions, and CPU thread settings are recorded in
[hybrid-freeze.json](hybrid-freeze.json). No reader, judge, or remote inference
API is used by this retrieval experiment.

## Complete regression protocol

The freeze binds the selected parameters, imported retrieval sources, workers,
replay and aggregation scripts, 32 original core source files, both model
identities, and the dataset/scorer SHA-256 values. Core source is pinned to
`856775d4e0d7fde81fb7ccc922b9922dff2cdd7f`; the MemOS data and unmodified scorer
are pinned to `aa01c7e9efddf81a2b0ab75747315ca7431a7ebc`.

The worker accepts only raw speaker/text sessions and question strings. The
Node harness retains all benchmark IDs, gold evidence, and scoring categories.
It checks membership in the original conversation, unique returned IDs, and a
maximum of ten results. The complete corpus contains 1,986 inputs and 1,982
scoreable questions; the four evidence-free questions remain excluded according
to the unchanged upstream convention.

The optional `shared-quality` mode computes both rankings from the fresh trace.
Baseline scores use the separately preserved original forty-candidate block.
**Baseline latency is unmeasured and recorded as `null`;** its per-question
rows have no fabricated zero latency. Candidate search calls are timed before
baseline-quality postprocessing. This mode cannot support a comparative
end-to-end latency claim.

For hosted execution, five disjoint conversation pairs may run on separate
CPU jobs. They form **one complete trial, not five trials**. Their actual
hardware and timing receipts are retained. The merge requires all ten
conversations, rejects overlapping or missing questions, verifies source and
gold identity, and recomputes the official metrics over the complete corpus.

Reject the candidate if any full-corpus Hit@10, macro evidence recall@10, or
all-evidence recall@10 regresses against the fresh baseline trace. Report the
previously exposed conversations 2–9 separately, including category changes
and paired losses. Additional complete trials are justified only after this
first source-audited run passes. Parameters stay frozen during that check.

## Reproduction entry points

Install the pinned core with its native extension and the versions listed in
`runtimePins`. Keep the source repository root on `PYTHONPATH`, with
`memory_book` resolving to that installed core. Set `PYTHON` to the interpreter,
`MEMORY_BOOK_RERANK_MODEL` and `MEMORY_BOOK_EMBEDDING_MODEL` to verified model
directories, and `PYTHONDONTWRITEBYTECODE=1`. Models are downloaded from the
immutable revisions and verified by byte length and SHA-256 before inference.

One conversation pair:

```bash
node benchmarks/reports/round4-20261211/dialogue/replay_hybrid.mjs \
  "$DATASET" "$METRICS" \
  benchmarks/reports/round4-20261211/dialogue/hybrid-freeze.json \
  "$OUTPUT/shard-01" full shared-quality 0,1
```

Use the disjoint pairs `2,3`, `4,5`, `6,7`, and `8,9` for the other four shards,
then merge their complete receipts:

```bash
node benchmarks/reports/round4-20261211/dialogue/aggregate_hybrid.mjs \
  "$DATASET" "$METRICS" \
  benchmarks/reports/round4-20261211/dialogue/hybrid-freeze.json \
  "$OUTPUT/complete" "$OUTPUT/shard-01" "$OUTPUT/shard-23" \
  "$OUTPUT/shard-45" "$OUTPUT/shard-67" "$OUTPUT/shard-89"
```

Output directories must be fresh. The model and source guards also reject
modified inputs when `PYTHONOPTIMIZE=1`. Seven new source/isolation/batching
tests and the three existing dialogue tests passed. The pinned-core synthetic
worker check confirms independent and shared-trace rankings match for both
methods; [wrapper-smoke.json](wrapper-smoke.json) and
[wrapper-guard-checks.json](wrapper-guard-checks.json) preserve those checks.

## Retained evidence

- [Development artifact hashes](development-artifacts.json).
- [Rejected cached lexical/diversity scan](development/cached-lexical/scores.json).
- [Fresh semantic-union scan](development/hybrid-fresh/scores.json),
  [execution provenance](development/hybrid-fresh/provenance.json), and
  [304-query parity completion](development/hybrid-fresh/completion.json).
- [Tail-preservation follow-up](development/hybrid-protected/scores.json) and
  [paired improvements and losses](development/hybrid-protected/selected-development-paired.json).
- Compressed ranks, fresh inference features, and measured query timings in
  those same development directories. Historical cached logits remain linked
  by immutable upstream revision and content hash in the cached scan receipt.
