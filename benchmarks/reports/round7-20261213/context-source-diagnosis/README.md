# Source-only context truncation diagnosis

## Result: no observed truncation; do not create a candidate from this hypothesis

The fixed 105 development inputs contain **4,089 original candidate turns** in the completed paired feature pass. With the original tokenizer, 384-token longest-first pair truncation, original previous + target + next context, and original batch boundaries:

| Observation | Candidate contexts | Inputs affected |
|---|---:|---:|
| Context truncated | 0 / 4,089 | 0 / 105 |
| Target turn entirely removed | 0 / 4,089 | 0 / 105 |
| Target turn partially removed | 0 / 4,089 | 0 / 105 |
| Target text body entirely removed | 0 / 4,089 | 0 / 105 |
| Target text body partially removed | 0 / 4,089 | 0 / 105 |

The longest complete query/context pair contains **263 tokens**, below the 384-token limit. Every original target token survives. These source-only observations provide no evidence that truncation is the source of the current development errors. No target-preserving context candidate is proposed or evaluated from this result.

## Method and scope

`diagnose.py` reads only the pinned `source-only.json`, the completed 105-input `features.jsonl.gz`, and the pinned cross-encoder tokenizer. It does not open evaluation files, scored reports, gold, category labels or benchmark question IDs. Only the source-only ordinal index is retained for complete input accounting.

For every candidate, it reconstructs the exact original previous/target/next passage, including speaker prefixes and newline separators. It computes target-turn and target-text character spans, then compares token offsets, token IDs and sequence IDs before truncation and after the actual pair tokenization. A token is retained only when its original offset/token-ID occurrence appears in the retained context sequence. Padding and special tokens are excluded. Baseline/extra blocks and 16-input batch boundaries match the original collector.

All 4,089 numeric per-candidate records are preserved in `token-audit.jsonl.gz`; `diagnosis.json` contains aggregate statistics, distributions, all 105 per-input counts and file/source hashes. No benchmark text is copied into the outputs.

**Reranker inference calls: 0. Embedding inference calls: 0. Evaluation files opened: 0. Quality scores computed: 0.** Only tokenizer execution was used, taking 1.726 seconds. No dependencies were installed and no data were downloaded.

This result applies to the fixed exposed development geometry. It does not establish the behavior of unknown data, other model tokenizers, different context windows or the full remaining public corpus, and it does not explain the observed model-export differences.

## Reproduction

```bash
python -B diagnose.py \
  --source /absolute/r7-convomem-inputs/source-only.json \
  --features /absolute/r7-development-1/features.jsonl.gz \
  --tokenizer /absolute/r7-models/reranker/tokenizer.json \
  --output /absolute/new-output/diagnosis.json
```

The output parent must exist and both output files must be new. The tokenizer dependency is exactly `tokenizers==0.22.2`.
