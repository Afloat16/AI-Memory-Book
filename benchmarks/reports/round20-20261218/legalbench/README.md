# AMB LegalBench-RAG mini · neutral names

Our two local runs on all 776 questions scored **88.50723%** mean marked
character recall@5 with neutral filenames. This exceeds the corresponding
[Hindsight reference](https://github.com/hindsightai/agent-memory-benchmark/blob/0bdeccdce268c9ca70330497d459f18a0e8c1f08/outputs/legalbench-rag/hindsight-no-filenames/retrieval/mini.json.gz)
by **1.28316 points**. We trail Hindsight's separate run with descriptive
filenames (94.96615%). There is no organizer-verified rank here.

| Public reference | Mean recall@5 | Precision@5 | Our gains | Equal | Our losses |
| --- | ---: | ---: | ---: | ---: | ---: |
| AI-Memory-Book batched | 86.72520% | 4.51% | 14 | 762 | 0 |
| Hindsight neutral | 87.22407% | 3.83% | 143 | 526 | 107 |
| AI-Memory-Book heading | 88.50723% | 4.69% | | | |

[Full comparisons](comparison.json) match all question IDs and texts.
The caller specified five results and a 4,096 token budget for every
question in all three files. The new provider initially ranks a single
source using the old batched policy. The product's literal HeadingIndex can
override weak matches, including ambiguous initialisms and numbered
revisions. For an unmatched compound name, we also allow a unique prefix
and adjacent word match. This can select a different organization with
a similar name. These two steps changed 16 source choices. The section
ranker was held fixed. No reference IDs, labels, filenames, corpus order
or category-specific rules were used to choose those overrides.

The [audit](audit.json) checks that all 2,768 passages came from the
claimed source ranges, that the formatted context agrees with the returned
passages, and that each score and reason can be replayed. The original
placement algorithm retained its 46,238 unplaced characters. It can lose
characters during normalization or map duplicate passages to earlier
occurrences. 717 questions had some overlap and 551 had complete coverage.
Token counts on the rendered context can exceed the passage budget because
the runner adds labels. This is an exposed public development set. We
examined routing errors before making the change. There is no held-out
claim. An interrupted preliminary run of the earlier provider was discarded.
The first full new run saved all results before a diagnostic print failed.
The second run uses the same provider and omits the invalid summary field.
All query fields other than time matched. We packaged the second run.

## Scope

We checked the [upstream manifest](https://github.com/hindsightai/agent-memory-benchmark/blob/0bdeccdce268c9ca70330497d459f18a0e8c1f08/results-manifest.json)
and its [external results](https://github.com/hindsightai/agent-memory-benchmark/blob/0bdeccdce268c9ca70330497d459f18a0e8c1f08/external_results.json).
The 98 direct rows include 9 vanilla controls, hybrid search and agent
configurations. A strict subset counts Hindsight and Cognee directly.
The 326 external rows have 136 distinct labels. The conservative
[allowlist](count.py) adds 20 distinct named projects after collapsing
model variants and versions, for at least 22 across the site. This is a
lower bound. It omits many ambiguous model-only and baseline rows.

For **this particular task**, two direct rows are both Hindsight. Only
one uses neutral filenames. Eight more neutral retrieval products are
listed from a single comparison by Conare. Those eight include embedding
baselines. They do not establish eight direct participants. Do not count
this task as another independent competition with six directly measured
memory systems. See [counts and scores](count.json).

## Offline replay

Use a fresh checkout of the
[existing AMB submission](https://github.com/Afloat16/agent-memory-benchmark/tree/513f5b98e8aaf215bb9f524bb23b8a31da59ee0e)
as AMB, the upstream snapshot above as BOARD and
[AI-Memory-Book](https://github.com/Afloat16/AI-Memory-Book/tree/aeb81a1e6021219d57b400f06710dee8f674cbd5)
as BOOK. Use absolute paths. Install AMB's locked dependencies for this
task and the native extension in BOOK. Precache cl100k_base and the
upstream dataset. The checks here used Python 3.12.16, SQLite 3.55.0 and
tiktoken 0.12.0. The small launcher bypasses unrelated provider imports
and raises if an LLM judge is constructed. The upstream loader, runner,
retrieval mode and scoring functions are unchanged. The two later changes
in upstream knowledge modules only add another dataset.

```sh
export PYTHONPATH="$BOOK/src:$AMB/src" MEMORY_BOOK_TEXT_BACKEND=native
unset AMB_LEGALBENCH_NAMES
cp ai_memory_book_heading.py "$AMB/src/memory_bench/memory/"
cp test_ai_memory_book_heading.py "$AMB/tests/"
python -B run20.py first
python -B run20.py second
python -B -c 'import access,json,audit; print(json.dumps(audit.validate("second"),indent=2))' | diff -u audit.json -
python -B count.py "$BOARD" | diff -u count.json -
python -B package.py first second \
  "$AMB/outputs/legalbench-rag/ai-memory-book-sections-batched/retrieval/mini.json.gz" \
  "$BOARD/outputs/legalbench-rag/hindsight-no-filenames/retrieval/mini.json.gz" \
  "$AMB/results-manifest.json" publication
```

For the CLI or registry tests also add AIMemoryBookHeadingProvider and
its name to the provider registry. The [test helper](registry.py) loads
just the AI-Memory-Book import lines and dictionary entries. Seventy tests
passed in this isolated registry, including five new ones. Raw logs and
the private SQLite files stay local. Timings and their file hashes vary.

## Paired sensitivity

The [submitted result](https://github.com/Afloat16/agent-memory-benchmark/blob/f2577ec612e3d7c226146f9802e7139a2bea4f17/outputs/legalbench-rag/ai-memory-book-heading/retrieval/mini.json.gz)
and public neutral reference agree on question identifiers, text and source sets.
We grouped by category and the ordered reference document IDs, resampled these
72 units within the four categories and computed the mean of four category
differences. The [observed results](paired.json) give 7,346 positive differences
in 10,000 draws. The central 95% range spans -3.11 to +5.54 percentage points.
The public lead does not establish superiority on unseen documents.

```sh
python -B paired.py "$SUBMITTED_GZIP" "$NEUTRAL_REFERENCE_GZIP" | diff -u paired.json -
```
