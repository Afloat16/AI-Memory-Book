# Landscape draft verification

[Issue 546](https://github.com/MrPeppersDev/agent-infrastructure-landscape/issues/546)
is the single intake for both results. The catalog's automated review created
[draft 547](https://github.com/MrPeppersDev/agent-infrastructure-landscape/pull/547).
This local replay of that proposed change does not establish a published rank.

| Track | Mentions | Rows with a value parsed by the site | Displayed projects | Highest shown | Proposed | Draft position |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| LongMemEval | 19 | 17 | 8 | 96.6% | 96.00% | 2 |
| LoCoMo | 31 | 15 | 8 | 92.2% | 92.14% | 2 |

The counts before the draft come from the pinned catalog. Its website
displays eight entries on each of these tracks. The eight displayed entries
on each list refer to distinct systems. Letta and MemGPT form one entry,
as do Zep and Graphiti. These counts exclude unscored mentions and
baseline-only comparisons. No additional configuration of AI-Memory-Book
was entered. The displayed count is a lower bound on qualifying systems.

Do not equate the larger parser counts with independent comparable projects.
For example, MemMachine occurs in both product and paper records for LoCoMo.
The parser also extracts some improvements, subcategories and F1 values as
if they were full results. Sources include self-reported numbers. Neither the
draft order nor the displayed values substitute for an evaluation by the
original benchmark authors.

To reproduce this check, run the following commands from this report
directory with Node 24 and Git. The check uses the site's own parser and
ranking implementation. It verifies the source digest before loading it.

```bash
set -eu
work=$(mktemp -d)
repo=https://github.com/MrPeppersDev/agent-infrastructure-landscape.git
git -C "$work" init -q
git -C "$work" fetch -q --depth=1 "$repo" ebf1bda4e077d7a55264b44bddbde6afbf425662
git -C "$work" checkout -q --detach FETCH_HEAD
git -C "$work" fetch -q --depth=1 "$repo" eec80be41205f6213651e1dbc7c18486f2fb1552
git -C "$work" show FETCH_HEAD:data/landscape.json > "$work/proposed.json"
node landscape.mjs "$work" "$work/proposed.json"
```
