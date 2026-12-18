# LoCoMo reproduction with speaker-aware retrieval

## Scope and use

This path is for non-commercial research on [LoCoMo](https://github.com/snap-research/locomo)
by Adyasha Maharana, Dong-Ho Lee, Sergey Tulyakov, Mohit Bansal, Francesco
Barbieri and Yuwei Fang. The authors provide the data under
[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).
The source file is unmodified. The adapter selects and reformats dated
speaker excerpts with the supplied image captions. The evaluation excludes
adversarial questions as specified by [OmniMemEval](https://github.com/MemTensor/OmniMemEval/blob/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7/docs/user_memory/benchmark_results/locomo.md).
OmniMemEval is copyright 2026 MemTensor, distributed under Apache-2.0.

Keep the dataset, working directory, prompts, private judge manifest, raw
answers, raw grades and private keys out of source control and public logs.
Use a new private directory for each reproduction. Only the model stage
would send selected text to a provider. The commands below rebuild and
verify the queue and support offline scoring. They never call a model API.

## Run the upstream pipeline locally

Use Linux, CPython 3.12, GCC, SQLite FTS5 and a new virtual environment.
Use absolute paths for all three directories. REPORT contains this
guide and the published audit. BOOK is the source tree with the
[frozen run code](https://github.com/Afloat16/AI-Memory-Book/tree/b5287e065f9334708859e5a90b115c2da16641e4/benchmarks/omni_locomo).
For an explicit reconstruction, start with
[the library checkout](https://github.com/Afloat16/AI-Memory-Book/tree/04b97975eda560815b30c820eb9582337c15be85)
and use the complete benchmarks/omni_locomo directory from the frozen
run revision. Set OMNI to the
[checkout with the AI-Memory-Book client](https://github.com/Afloat16/OmniMemEval/tree/b8385a72132317c63a0a51c0b8c59fb0bfa6805c).
The SHA-256 of scripts/client_factory/aimemorybook_client.py is
`1c0b3e77011dee2045239d276ca6940743c063fd57298dcf932147e74dcc6a08`.
The unchanged benchmark templates and scoring modules are checksum-pinned
in regenerate.py and replay.py. Start from the directory of this guide.
The following shell commands assume BOOK and OMNI are already set.

```bash
set -eu
umask 077
REPORT="$PWD"
unset OPENAI_API_KEY OPENROUTER_API_KEY
export PYTHONHASHSEED=0 LC_ALL=C.UTF-8 OPENBLAS_NUM_THREADS=1 MEMORY_BOOK_TEXT_BACKEND=native
export PYTHONPATH="$BOOK:$BOOK/src:$OMNI/scripts"
python -m pip install setuptools==80.9.0 pandas==2.3.3 numpy==2.3.5 \
  python-dotenv==1.2.4 rich==15.0.0 pydantic==2.14.4 tiktoken==0.14.0 \
  openai==3.73.0 requests==2.34.2 pyyaml==6.0.5 tqdm==4.70.2
cd "$BOOK"
CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python -B setup.py build_ext --inplace
(cd benchmarks/omni_locomo && sha256sum -c freeze.sha256)
for backend in python native
do
  MEMORY_BOOK_TEXT_BACKEND="$backend" python -B -m unittest \
    benchmarks.omni_locomo.test_dialogue benchmarks.omni_locomo.test_follow
done
work=$(mktemp -d)
cd "$work"
curl -fsSL https://raw.githubusercontent.com/snap-research/locomo/3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376/data/locomo10.json -o locomo10.json
python -B -m benchmarks.omni_locomo.prepare locomo10.json wide
python -B -m benchmarks.omni_locomo.prepare_transport locomo10.json wide
python -B -m benchmarks.omni_locomo.audit locomo10.json wide > retention.json
diff -u "$REPORT/retention.json" retention.json
python -B "$REPORT/integrity/check_transcripts.py" locomo10.json wide > totals.json
diff -u "$REPORT/integrity/totals.json" totals.json
```

The driver calls the upstream ingestion function once per session, uses the
registered local client through shared-conversation search and routes each
question through the upstream response function. A local capture transport
stores the exact single user message. Its placeholder is discarded.
AIMEMORYBOOK_READER is 0 and AIMEMORYBOOK_DIALOGUE is 1. The writer has no
model. Each conversation has its own store identifier. Each question gets
an in-memory session index of that conversation. The retrieval call uses
top_k 2000. Session count is limited by the source data.

Only speaker, text, optional source image caption and time enter memory.
Category 5 is excluded by the upstream helper. Only the question is passed
to search. The first 20,000 bytes prioritize whole turns by stemmed term
rarity and neighboring relevance. The next pass recovers question-answer
pairs and vocabulary shared with neighboring turns. Broad questions receive
a 29,000-byte intermediate budget. Other questions receive 35,500 bytes.
A final pass prioritizes first-person reports by the named speakers, repeated
topic words and replies across dates. The total UTF-8 history limit is
45,000 bytes for broad questions and 43,800 otherwise. The query text
determines breadth. Dated excerpts preserve speaker prefixes and whole
messages. An ellipsis indicates omitted
intervening turns. The shared-context routine trims edge whitespace and
deduplicates identical speaker blocks. The captured reader message with the
original template has a 48,000-byte ceiling and a measured peak of 47,482.
The separate 1,423-byte instruction text brings the peak to 48,905 bytes.
A [prior experiment](https://github.com/Afloat16/AI-Memory-Book/tree/d4d5d26da7850c4bb05d7cb0801b7400dda090cb/benchmarks/omni_locomo)
used a different selector. This protocol also draws on a later
[experiment](https://github.com/Afloat16/AI-Memory-Book/tree/445a7f0ea13d4648b69684acfe0a73ab688d1f43/benchmarks/reports/round22-20261218/locomo/follow)
that appended extra turns to the earlier history.

All 1,540 rows are preserved in conversation order. The 1,529 distinct
message digests include repeated questions with identical histories.
No row is deduplicated or selected by quality. The separate judge manifest
contains reference answers and must remain private. Its compact sorted
JSON digest together with the judge template is
`2a145f428d57e489892b6b0a164f54be77097985fa6d30cc273f513b1e636a15`.

## Independent queue verification

The isolated runner avoids extra Python packages after building the native
extension. It reads only SHA-pinned source data and literal template strings.
The compact path was verified against the local upstream pipeline with
byte-identical comparison of all 1,540 prompts and both manifest files.

```bash
mkdir "$work/check"
cd "$work/check"
PYTHONPATH="$BOOK:$BOOK/src" python -B -m benchmarks.omni_locomo.regenerate \
  ../locomo10.json "$OMNI/scripts/utils/prompts.py"
cmp wide/private_jobs.json ../wide/private_jobs.json
cmp wide/template.json ../wide/template.json
diff -qr wide/prompts ../wide/prompts
```

## Offline scoring

The original [model run](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50248348299/job/154977380802)
used the [frozen transport](https://github.com/Afloat16/AI-Memory-Book/blob/b5287e065f9334708859e5a90b115c2da16641e4/benchmarks/omni_locomo/paid.py).
A new model run requires separate authorization and may produce different
answers. The steps below replay a completed run locally. Set PRIVATE_RESULTS
to the absolute path of the decrypted response archive if available. Public
reviewers can go directly to the verification commands below.

The answer
transport sends each captured text as the input to the Responses API.
The reader uses gpt-6.2-sol with high reasoning and a 4,800-token cap,
plus the complete reader.txt as Responses instructions including its
trailing newline. This differs from the recommended gpt-4.1-mini-2025-04-14
deployment. The judge uses one gpt-4o-mini-2024-07-18
verdict per question at temperature zero with a 512-token limit. The judge receives each
original question, reference and generated answer. The archived verdicts
are replayed through the checksum-pinned locomo_grader, extract_label_json
and LLMGrade definitions. The original locomo_metric.calculate_scores
aggregates them. The driver checks all four categories and the overall
score against the original counts. Denominators are 282 multi-hop, 321
temporal, 96 open-domain and 841 single-hop. The output audit contains
hashes, positions, categories, usage counts and correctness flags.

```bash
cd "$work"
printf '%s  %s\n' c7bdca71ad7498740fe1ecc8e8c2368660f03d492590924356915a0e76681a65 "$PRIVATE_RESULTS" | sha256sum -c -
python -B "$BOOK/benchmarks/omni_locomo/verify_requests.py" "$PRIVATE_RESULTS"
python -B -m benchmarks.omni_locomo.replay wide "$PRIVATE_RESULTS" audit.json
python -B "$REPORT/verify.py" audit.json
cmp audit.json "$REPORT/audit.json"
```

The offline transport check rebuilds both request bodies and compares
their digests with the receipt. The public verify.py separately checks
the ordered (index, prompt digest, group, category) sequence, label hashes,
question counts and token totals. It cannot authenticate provider records
or inspect answer content.

## Public verification

From this report directory, use both archived reports to reproduce the
counts, token totals and per-question changes. These commands require
only the Python standard library.

```bash
python -B verify.py
python -B ../compare.py locomo
```

## Paired retrieval diagnostic

Resume in the same shell used to prepare the upstream queue.

The evidence audit compares the dated speaker line including any caption
to each original cited turn, after the reader queue has been sealed.
Question-level all/any coverage uses the full 1,540-item denominator.
Unknown references count as misses. Same-date identical lines are ambiguous.
This diagnostic cannot establish a QA score or leaderboard rank.

The [paired comparison](paired.json) matches every original question by
position, validates both queue digests and records gains and losses. To
reproduce it from scratch, set OLD to a separate checkout of AI-Memory-Book
at d4d5d26da7850c4bb05d7cb0801b7400dda090cb. The following command uses the
same memory library and the previous queue generator and dialogue selector.

```bash
mkdir "$work/previous"
cd "$work/previous"
PYTHONPATH="$OLD:$BOOK/src" python -B -m benchmarks.omni_locomo.regenerate
cd "$work"
python -B -m benchmarks.omni_locomo.paired locomo10.json previous/wide wide > paired.json
diff -u "$REPORT/paired.json" paired.json
```

| All annotated turns visible | Earlier run | Current run | Gained | Lost |
| --- | ---: | ---: | ---: | ---: |
| Multi-hop | 220/282 | 242/282 | 29 | 7 |
| Temporal | 315/321 | 318/321 | 3 | 0 |
| Open-domain | 67/96 | 72/96 | 8 | 3 |
| Single-hop | 836/841 | 838/841 | 3 | 1 |
| Total | 1,438/1,540 | 1,470/1,540 | 43 | 11 |

Of 2,363 cited turn references, 2,274 are visible in full, including 64
newly retrieved ones. A further 23 were present in the earlier run only.
Five references cannot be resolved and four questions have no annotations.
The number of questions with a visible reference rose from 1,515 to 1,522.
The earlier follow-up also reached 1,470 fully covered questions using up to
5,000 extra bytes of dialogue per question. This selector fits the initial
45,000-byte history ceiling and changes which utterances remain visible.
A question with a speaker name can still be about someone else. A name
match may overemphasize a speaker's unrelated remarks or hide relevant ones.

[Token estimates](retention.json) count the captured message and the reader
instruction text with o200k_base, allowing 20 tokens of overhead per row.
The estimate for judge inputs includes a 16-token allowance and omits the
generated answer. Both are estimates for planning. Use the provider's
reported usage for the actual run.
