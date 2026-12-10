# Original LongMemEval-S: round 3 measurement

Three fresh runs of all 500 original LongMemEval-S questions completed for
both methods. Ranked session IDs match exactly across repeats and all
quality-metric standard deviations are zero. These are local measurements;
upstream acceptance and an official ranking remain separate.

| Configuration | Hit@20 | Evidence recall@20 | All-evidence recall@20 |
|---|---:|---:|---:|
| Unchanged native session retrieval | **99.8% (499/500)** | 97.9700% | 95.6% (478/500) |
| Frozen optional lexical retrieval | **99.6% (498/500)** | 98.2667% | **96.6% (483/500)** |
| Published MemOS reference | 99.4% (497/500) | **98.2967%** | 96.4% (482/500) |

The native result has two more Hit successes than the published reference.
The lexical result has one more Hit and one more all-evidence success, but
its macro evidence recall is 0.03 percentage points lower. Preserve each
configuration's complete row; do not combine native Hit with lexical
all-evidence recall.

## Scope and selection

Original dataset revision `2ec2a557f339b6c0369619b1ed5793734cc87533`,
uncompressed SHA-256
`08d8dad4be43ee2049a22ff5674eb86725d0ce5ff434cde2627e5e8e7e117894`.
All 500 questions and all 30 abstention examples were retained. Scoring
calls unchanged MemOS `evaluateQueryAtK`, with K=20 distinct source IDs.

Eleven generic lexical configurations were compared only on the first 80
examples. All tied at 100% recall-family metrics there; the selected
configuration had the best MRR. Its code and weights were frozen before
the remaining 420 examples were accessed. The prefix has only user and
multi-session types, and the full-set result includes those 80 development
examples. The native method was the unchanged baseline, not this selected
candidate. Choosing native for the proposed headline is a publication
choice after observing full results.

On the 420 examples unseen until freeze, native achieved 419/420 Hit and
399/420 all-evidence; lexical achieved 418/420 Hit and 403/420 all-evidence.
No ranker changes followed full evaluation.

## Retrieval and cardinality audit

The engine receives only raw role/content sessions, dates, and query text.
Benchmark IDs are replaced by neutral ordinals. Gold evidence, answers,
question types, and original ID semantics do not enter retrieval. There
are no embedding, reader, judge, or other model calls.

The pinned native core uses `segmentation="session"`, creating exactly one
page per nonempty source-session occurrence. Runtime assertions checked
page/source cardinality in all 1,500 query constructions. Original data
contains 1,230 empty session occurrences and 15 repeated-ID occurrences
across the 500 corpora. Empty sessions are not indexed; repeated original
IDs are deduplicated after ranking. Distinct indexable corpus size is
38–62, safely above K=20.

Native recall requests at most 50 page results. The harness maps ordinals
back to original IDs, preserves their first rank, and retains at most 20
distinct IDs. Every saved result has 1–20 distinct IDs and no duplicates.
`protocol-audit.json` records these checks and the structural counts.

## Integration and replay

The reusable module is `benchmarks/session_retrieval.py` and byte-matches
the MemOS artifact. `benchmarks/replay_longmemeval.sh` fetches a pinned
MemOS fork revision, compares that module, and invokes a fresh three-run
reproduction. Its `__MEMOS_COMMIT__` placeholder must be replaced with the
published artifact commit by the integrating change.

The MemOS package is under
`benchmarks/leaderboard/artifacts/ai-memory-book-longmemeval-s`, with the
separate native manifest
`benchmarks/leaderboard/ai-memory-book-longmemeval-s-retrieval.json`.
It includes all three raw receipts, frozen source, scorer, data/source
hashes, and a clean-workdir bootstrap script. No dataset or model archive
was copied into either repository.

All artifact checksums and the portable core-source checks passed. Shell
syntax was checked. The three local runs are complete; a separate fresh
network/install bootstrap and the future pinned wrapper have not yet been
executed. `SUBMISSION.md` documents the current upstream schema ambiguity
and the recommendation to retain LoCoMo and LongMemEval as separate entries.
