# AI-Memory-Book · public evaluation, 18 December 2026

Afloat16 ran four updated evaluations on public development splits. Three updates have complete scores covering every question under one fixed configuration. BEAM 100K has a separate incomplete grading checkpoint, so the prior full run remains on the submission. The [OmniMemEval submission](https://github.com/MemTensor/OmniMemEval/pull/36) also includes the two earlier evaluations below. All remain contributor results pending independent review. None of these comparisons establishes an official rank.

## What changed

| Task | Questions | Earlier | Current | Highest listed | Difference in points | Higher / same / lower | Mean input tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [LoCoMo](locomo/) | 1,540 | 90.84 | 92.14 | 90.97 | +1.17 | 50 / 1460 / 30 | 11,060 |
| [BEAM 100K](beam100k/) | 400 | 75.90 | Pending | 76.38 | — | 374 complete, 26 incomplete | 16,830 |
| [BEAM 10M](beam10m/) | 200 | 60.31 | 68.29 | 65.09 | +3.20 | 60 / 112 / 28 | 26,540 |
| [HaluMem-Medium](halumem/) | 3,467 | 81.92 | 83.76 | 88.66 | -4.90 | 225 / 3081 / 161 | 5,603 |

The last comparison counts paired questions in their original order. BEAM averages nugget scores over questions. LoCoMo and HaluMem use judge accuracy. All scores use a 0–100 scale. The reference is the [reproduced-results table](https://github.com/MemTensor/OmniMemEval/blob/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7/docs/user_memory/results.md#result-summary) at the pinned upstream revision. Externally published references and later submissions under review are separate. In total, 4 of the six submitted numbers exceed the corresponding values displayed in this table. Reader, prompt and context differences prevent attributing gains solely to retrieval.

- [LongMemEval-S](../round22-20261218/omni/) remains at 480/500 (96.00%, listed high 91.20%). The [original judge prompt](../round22-20261218/original/) assigned 462/500 (92.40%) to the identical answers. [JamJet](https://github.com/jamjet-labs/engram/issues/20) uses this second protocol.
- [PersonaMem v2](../round22-20261218/pm/) remains at 2,718/5,000 (54.36%, listed high 40.58%). This uses a supervised option classifier trained after removing 20 overlapping training questions.
- The three complete updates account for 5,207 answers, 5,426 judgments, 41,765,094 reader input tokens and 2,361,496 judge input tokens. Token counts include instructions. BEAM 100K separately produced all 400 answers with 6,731,807 reader input tokens. Its checkpoint contains 807 retained judgments. The [BEAM report](beam100k/) explains two interruptions and the pinned recovery subset. The last attempt stopped after HTTP 429 responses without adding a judgment. No incomplete score enters the results table. Each task directory documents transport retries and the linked frozen pipeline.
- On HaluMem, [source diagnostics](halumem/outcomes.json) found 72 wrong answers where a uniquely identifiable source session was missed, 442 with a user turn visible from every such session and 49 without a unique mapping. Visibility of a session does not guarantee that the relevant fact reached the reader. Even eliminating all 72 misses alone would leave 99 more correct answers needed to exceed 3,074/3,467. The [script](halumem/outcomes.py) joins frozen coverage and correctness by index after scoring.

## Check the results offline

Run the following with Python 3.12 from this directory. Each task verifier checks its public score records. The final script recomputes every comparison against the prior reports in the same checkout. These checks do not contact a model or independently validate a judge's opinion.

```bash
set -eu
for d in locomo beam10m halumem; do
    python -B "$d/verify.py" "$d/audit.json"
done
python -B compare.py locomo beam10m halumem
python -B beam100k/verify_partial.py
(cd ../round22-20261218/omni && python -B verify_audit.py .)
(cd ../round22-20261218/pm && python -B verify.py .)
python -B ../round22-20261218/original/recount.py
```

## Implementation

All 21 checks passed on [PR #24](https://github.com/Afloat16/AI-Memory-Book/pull/24). The [product revision](https://github.com/Afloat16/AI-Memory-Book/tree/fe403d194fc95a45bc31733a8428855133f7bdc8) collected the same six selector modules that the frozen evaluation branches use. Each branch starts from 04b97975. The [archive guide](https://github.com/Afloat16/AI-Memory-Book/blob/fe403d194fc95a45bc31733a8428855133f7bdc8/docs/archive-retrieval.md) includes working examples. The four selectors are opt-in and keep default recall unchanged. Both Python and native backends passed 187 focused tests each. The [companion counter](companions/) uses declared speaker identities and aliases. Its synthetic regression scores cover explicit phrase patterns, including a declared paraphrase added after inspecting failures. It did not produce any score in the table.

With the product root, its src directory and the [adapter's scripts directory](https://github.com/Afloat16/OmniMemEval/tree/1fb8b20fe5815d84dd733657d189924d354cd155/scripts) on PYTHONPATH, run `python -B test_adapter.py`. This uses invented conversations to test all four paths across separate writers and readers, including retry conflicts, deletion and user switching.

## Submission scope

[Board counts](../round22-20261218/boards.md) cover 21 distinct scored backends across six columns. Merge aliases and versions, count each column separately, and exclude blank entries, unrun placeholders and controls. [Screening](screening.md) and the [submission register](submissions.md) distinguish open competitions, shared score tables, adapter requests and development-only resources.

[Landscape intake #546](https://github.com/MrPeppersDev/agent-infrastructure-landscape/issues/546) cites LongMemEval-S and LoCoMo once for the same project. This catalog compares externally reported scores. On the check date, its [two public lists](https://mrpeppersdev.github.io/agent-infrastructure-landscape/analyses/benchmarks#per-benchmark-leaderboards) each displayed eight projects with absolute scores. The highest values were 96.6% and 92.2% respectively. The catalog created [draft PR #547](https://github.com/MrPeppersDev/agent-infrastructure-landscape/pull/547) from this single intake. It awaits curator review.

The [draft replay](landscape.md) uses the catalog's own ranking code. Both proposed values were parsed correctly. Each would appear in second position in this particular draft snapshot. This is a local preview, with no publication or curator confirmation implied.

## Complete-turn regression check

The [six CI artifacts](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50248899928) came from the GitHub pull-request test merge for revision fe403d19. The frozen candidate and reference returned the same payload in **7,458 of 7,458 query and segmentation combinations**. The two datasets contain 2,486 unique source questions in this check. Each question was exercised with three segmentation strategies and four paired timing rounds per strategy. These are regression checks of the existing complete-turn path, separate from the archive QA evaluations above.

| Input and segmentation | Cases | Mean reference ms | Mean candidate ms | Change in mean time |
| --- | ---: | ---: | ---: | ---: |
| locomo/adaptive | 1,986 | 11.748 | 11.355 | -3.35% |
| locomo/session | 1,986 | 31.177 | 29.170 | -6.44% |
| locomo/turn | 1,986 | 7.331 | 7.249 | -1.13% |
| longmemeval/adaptive | 500 | 16.089 | 16.003 | -0.53% |
| longmemeval/session | 500 | 84.338 | 83.426 | -1.08% |
| longmemeval/turn | 500 | 26.742 | 26.326 | -1.56% |

All measurements used warmed, file-backed connections on CI machines. The 29,832 timed pairs are repeated measurements of the same questions. These differences can reflect timing noise. They do not measure the end-to-end cost of a reader or the accuracy of a new selector. See [aggregate timings](equivalence.json). To verify, download only the six dataset and segmentation ZIPs from this run, keeping the source documents private. Run `python -B equivalence.py /path/to/six-artifacts/*.zip` before the CI retention period ends. The [checker](equivalence.py) validates the source freeze, file hashes, coverage, equality flags and paired times.
