# BEAM-10M source retention audit

This is a public retrieval diagnostic. It cannot establish answer quality,
evidence completeness, event order or an official nugget score. A retained
turn may appear as a short excerpt. Increasing the byte budget can itself
increase recall.

Use the original [BEAM-10M Parquet shards](https://huggingface.co/datasets/Mohammadta/BEAM-10M/tree/9b2096193fe74e2837e4713e483351e19817773c/data)
by Tavakoli et al. under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
Install DuckDB 1.4.2. Freeze retrieval independently before starting this
program. Supply either no logs for a coverage audit or the two frozen JSONL
coordinate logs in original question order. Each of the 200 lines contains
a zero-based `index` and `pairs`, the zero-based block and turn coordinates.
Keep source IDs and evaluation metadata out of the model and retriever.

```bash
python evaluate_sources.py /path/to/input baseline.jsonl extended.jsonl > comparison.json
```

The process validates both input hashes and reconstructs the source
coordinates using the 921 contiguous date blocks in original order. It
parses only the source-ID field from each question record. It flattens
nested ID groups and counts each ID once per question. Every retained
target ID must map to one message within that conversation. Exclude an
entire item when any ID is missing or ambiguous. Twenty abstentions and
four summaries lack source IDs. One ordering item has a placeholder.
This leaves 175 questions with 1,307 question–turn targets. All 200 queries
must still appear exactly once in each frozen log.

For eligible queries, `any` counts those reaching at least one source and
`full` counts those reaching all listed sources. Micro recall weights each
question–turn target equally. Macro recall averages the per-question rates.
The paired comparison counts gained and lost targets separately. The
evaluator emits only aggregate diagnostics and log checksums.

## Frozen public-data comparison

The [comparison](./comparison.json) contrasts a 38,000-byte retrieval
limit with an 88,000-byte limit. Each column shows baseline and extended
retention in that order. The larger budget is part of the change.

| Eligible scope | At least one target | Every target | Retrieved targets |
| --- | ---: | ---: | ---: |
| All 175 questions | 134 → 150 | 62 → 79 | 305 → 422 of 1,307 |
| 20 multi-session questions | 17 → 19 | 6 → 8 | 38 → 44 of 71 |
| 19 ordering questions | 15 → 18 | 0 → 0 | 62 → 120 of 741 |

The extended logs contain 117 additional marked source turns and omit
none that the baseline had reached. Mean per-question recall increases
from 52.09% to 61.20%. Ordering questions alone account for 741 targets,
so target-weighted recall is much lower at 23.34% and 32.29%.

[Retrieval method and equal-budget control](EXTENSION.md) explain why
the extension is experimental. We reproduced the archive digest through
the OmniMemEval client. Complete question coverage rose by 17. The
[development decision](policy.md) called for a 10-point gain in micro
recall or eight new fully covered questions in the two weakest dimensions.
The measured gains were 8.95 points and two questions respectively.
No new model run was started for this variant.
