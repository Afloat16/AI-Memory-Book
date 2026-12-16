# Named-source retrieval on LegalBench-RAG mini

These are development checks on exposed questions using the AMB loader and
scoring function. The candidate is opt-in. No organizer score or ranking was
observed. The [previous submission](https://github.com/hindsightai/agent-memory-benchmark/pull/112)
remains the record of what was submitted. No old result is relabeled.

## Results

[The full source replay](results.json) reproduces the submitted score and
judge reason on every query before changing the router. Reference values
use the same neutral-name input profile. Each cell reports mean character
recall@5 as a percentage.

| Set | Queries | Submitted batched | Heading candidate | Hindsight reference |
| --- | ---: | ---: | ---: | ---: |
| ContractNLI | 194 | 89.1753 | 89.1753 | 81.9067 |
| CUAD | 194 | 86.8487 | 89.3377 | 95.9816 |
| MAUD | 194 | 81.9473 | 81.9473 | 72.0825 |
| PrivacyQA | 194 | 88.9295 | 88.9295 | 98.9255 |
| All | 776 | 86.7252 | 87.3474 | 87.2241 |

The gain of 0.6222 percentage points comes entirely from CUAD. Seven
questions changed source, five improved and two were unchanged. In total
771 scores stayed equal and none fell. Of the 776 new scores, 708 are
nonzero and 542 reach full recall. The difference from the neutral Hindsight
reference is 0.1234 percentage points. The small number of changes, use of
public misses during development and remaining deficits on two sets all
limit the inference one can draw about other corpora.

We also ingested the 714 documents separately into two fresh native
stores and ran all 776 queries through each provider. Rescoring the two
retrieval logs with `--logs` yielded byte-for-byte identical [results.json](results.json),
including the ordered digest of both sets of excerpt coordinates and scores.
Six changes came from stronger term coverage and one from a numbered phrase.
The mean of AMB's per-query precision@5 values (each rounded to four decimals
by AMB) increased from 4.5139% to 4.5497%. AMB's text locator still reports
unplaced characters, averaging 60.09 and 59.59 per query respectively. It
strips whitespace from the portions it searches. Both providers passed the
independent exact-slice check for every returned excerpt.

## Protocol and limits

Use all 714 sources, 776 queries (194 in each set), neutral names, at most
five disjoint literal excerpts and 4,096 cl100k_base tokens when joined with
two newlines. AMB scores the fraction of marked characters retrieved for
each question and takes the mean. Its unmodified locator strips surrounding
whitespace and can align repeated text to an earlier occurrence. The driver
also verifies that each excerpt is the exact original slice at its reported
coordinates. The token bound excludes AMB's display headers.

The public [upstream manifest](https://github.com/hindsightai/agent-memory-benchmark/blob/06f785964459017abcc3086bb4d026f56291438f/results-manifest.json)
contains two Hindsight profiles here. The comparable neutral-name reference
is 87.22407029%. Hindsight with original filenames scored 94.96615423% on a
different input profile. Both are configurations of one project. We did not
run Hindsight. Its neutral results were read directly from the pinned snapshot.

The prior AMB integration uses the batched provider from `945a7163` and
documents the core pin `856775d4`. The comparison uses the same submitted
provider on the newer store based on [696fb46c](https://github.com/Afloat16/AI-Memory-Book/commit/696fb46c4193fa3cb7ff124e29385f93a4393588).
Those store and batched ranker files were unchanged on that main branch.
The [0.14.0.dev1 candidate](https://github.com/Afloat16/AI-Memory-Book/commit/23cc46f55faa228ea8d5fca94ec7df01918e599e)
adds [HeadingIndex](../../../../src/memory_book/source_routing.py) and a
[provider](../../../amb_sections_headings_provider.py).
The tested files were checked against this commit. Their respective SHA-256
digests are `89704187792980f1d141f81e3728066ec093d71f50583ef0eb317eafcb55810b`
and `5f49da97cba5ce9fa8b7a9148f948defbd760171b368be773d21b4b3c4bd6a8b`.
Changes to unrelated entry points or package metadata are outside this comparison.

## How the decision works

For a question with an explicit source title before a semicolon, the AMB
adapter obtains the existing scoped fallback. It gives the heading index only
the title and the first 4,096 characters of each document in the same scope.
The original document ID is used to return results after selection. Neither
file names, evaluation IDs, reference answers nor group labels enter ranking.

The index case-folds and normalizes NFC, then splits on non-word characters
and underscores. It ranks by unique title terms present after a short English
function-word filter, breaking ties by the number of distinct adjacent title
word pairs found in order. Repeated occurrences have no extra weight.

- Preserve the fallback for titles longer than 1,024 characters, fewer than
  four distinct content terms, ties, fewer than four matched terms, under
  75% term coverage, fewer than two matched pairs or a missing requested
  decimal number.
- Otherwise reroute for at least two additional matched terms and more
  matching pairs. For numbered editions, at least two extra pairs and a
  new matching pair containing the number suffice with no term-count loss.
- The existing batched passage policy, occurrence guard and source budgets
  then run on the selected source. A new route can change every excerpt.
  The guard protects occurrences within that document only.

The public misses informed this design. Short aliases, redacted names and
implicit titles remain hard. A table of contents, incidental date or embedded
quotation can look like the requested work. A stronger heading need not imply
a better passage. The index costs extra memory, must be isolated by principal,
and must be rebuilt when content or access changes. The adapter resets its
per-scope indexes on prepare and ingest. This adapter expects immutable source
documents during the query phase. No latency or statistical claim is made.

## Reproduce

Use CPython 3.12, SQLite FTS5, GCC, setuptools and tiktoken 0.12.0. Start at
the AI-Memory-Book checkout root and point `report` to this directory. The
original public download returned a temporary-disabled page during setup.
The [public mirror](https://huggingface.co/datasets/awinml/legalbench-rag/tree/2b9c248bc8179ef0908fd6ba01d50b156facd48b)
preserves the decoded documents in order and the exact question and evidence
arrays. Both digests match [the earlier freeze](https://github.com/Afloat16/AI-Memory-Book/blob/696fb46c4193fa3cb7ff124e29385f93a4393588/benchmarks/reports/round9-20261214/batched-guard/replay-plan.json).
The archive itself was not compared. Review [the per-source terms](https://huggingface.co/datasets/awinml/legalbench-rag/blob/2b9c248bc8179ef0908fd6ba01d50b156facd48b/LICENSE)
before use. The mirror marks MAUD's license as unverified. Data, raw prompts,
texts, contexts, labels and question-level reports are excluded here.

```bash
set -eu
report="$PWD/benchmarks/reports/round15-20261216/amb"
work=$(mktemp -d)
export PYTHONPATH="$PWD/src:$PWD" MEMORY_BOOK_TEXT_BACKEND=native
python -m pip install setuptools tiktoken==0.12.0
CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace
python -c 'import tiktoken; tiktoken.get_encoding("cl100k_base")'
export AMB_REPO="$work/amb"
git init -q "$AMB_REPO"
git -C "$AMB_REPO" fetch --depth=1 --filter=blob:none https://github.com/Afloat16/agent-memory-benchmark.git 513f5b98e8aaf215bb9f524bb23b8a31da59ee0e
git -C "$AMB_REPO" sparse-checkout set src tests outputs/legalbench-rag/ai-memory-book-sections-batched outputs/legalbench-rag/hindsight-no-filenames
git -C "$AMB_REPO" checkout -q --detach FETCH_HEAD
suite="$work/cache/legalbench_rag"
git init -q "$suite"
git -C "$suite" fetch --depth=1 https://huggingface.co/datasets/awinml/legalbench-rag 2b9c248bc8179ef0908fd6ba01d50b156facd48b
git -C "$suite" checkout -q --detach FETCH_HEAD
(cd "$suite" && sha256sum --check SHA256SUMS && touch .complete)
unset AMB_LEGALBENCH_NAMES
python -B -m unittest discover -s tests -p 'test_source_routing.py'
python -B "$report/test_provider.py"
python -B "$report/replay.py" "$AMB_REPO" "$work/cache" --source > "$work/source.json"
cmp "$report/results.json" "$work/source.json"
python -B "$report/replay.py" "$AMB_REPO" "$work/cache" > "$work/native.json"
cmp "$report/results.json" "$work/native.json"
```

The default replay runs both providers directly in new temporary native
stores. It bypasses unrelated provider registry imports and does not invoke
the AMB CLI. The faster `--source` mode rebuilds only the full in-memory
document directory and heading index. For identical routes it shares the
same deterministic passage extraction. A third mode, `--logs OLD NEW`,
checks two already completed store log directories without fresh retrieval.
Each mode uses the original loader and scorer and checks every baseline
score and reason against the submitted result. The ordered SHA-256 covers
all group names, both scores, reference scores, excerpt coordinate digests,
route-change flags and candidate token counts, excluding timing.


## Optional local AMB integration

[adapter.patch](adapter.patch) adds the same provider to AMB, registers a
separate configuration, and adds five tests and local usage notes. It
preserves every prior result. The replay above imports the provider from
AI-Memory-Book and requires a clean AMB source tree. Apply the patch only
after replay, in the disposable AMB checkout. It has not been sent upstream.

```bash
git -C "$AMB_REPO" apply --check "$report/adapter.patch"
git -C "$AMB_REPO" apply --index "$report/adapter.patch"
test "$(git -C "$AMB_REPO" write-tree)" = 63cd0accfe0f8fcebab7fed894d55f511500b936
cmp benchmarks/amb_sections_headings_provider.py "$AMB_REPO/src/memory_bench/memory/ai_memory_book_sections_headings.py"
```

The patch SHA-256 is
`9a34dd87715434eefa3b9bc98ed4e77740edb4ed75aee2e99a24b2cb063f87c5`.
The tree check uses the exact base in the reproduction commands. The
resulting `AI_MEMORY_BOOK.md` includes instructions for an AMB environment
with the full registry dependencies. We ran nine title-index tests, four
standalone provider tests and all 70 AI-Memory-Book adapter tests in a
separate copy of the patched source. Only the last suite used the existing
[optional imports patch](../../amb-20261210/optional-imports.patch) to defer
unused dependencies. The default AMB CLI and a hosted leaderboard run have
not been verified for this candidate.
