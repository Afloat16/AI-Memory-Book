# PersonaMem v2 offline run

Afloat16 · 18 December 2026 · AI-Memory-Book · local CPU

This is a contributor-run, supervised multiple-choice experiment. The
question and answer model differs from the recommended hosted model.
It learns lexical associations from the dataset's separate training split.
The resulting accuracy can reflect wording patterns in the alternatives.
It cannot establish the same accuracy for a zero-shot model or measure
retrieval quality in isolation. No hosted model or LLM judge is involved.

## Protocol

The [fixed code and training receipt](https://github.com/Afloat16/AI-Memory-Book/tree/aab01d3872b17846aa3c694990cbdfb41cfdf56e/benchmarks/omni22/pm)
preceded benchmark answer generation. The precomputed search queue and the
answer client use the AI-Memory-Book adapter on OmniMemEval
`ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7`.
The report identifies the exact adapter and book commits. Check
`upstream.sha256` from the adapter checkout's `scripts` directory.

We use the official [PersonaMem-v2 text split by bowen-upenn](https://huggingface.co/datasets/bowen-upenn/PersonaMem-v2/tree/ed956dea41521fc4499acbc63f966e0fd3c053ba)
and the referenced 32K chat histories. Credit the
[PersonaMem-v2 authors](https://arxiv.org/abs/2512.06688). The pinned
dataset card identifies [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
All source CSV checksums are in `training.py`. We keep the benchmark's
original 5,000 questions and original answer key unchanged. We publish only
code, hashes, metrics and selected option letters. No source chats, answer
keys, question bodies, trained weights or private endpoints are included.

### Split hygiene and development

The training split contains 18,549 questions from 800 personas. The separate
benchmark split contains 200 personas. One persona ID and its 32K history
link occur in both despite the nominal split. The training filter checks
only identifiers and history paths from the benchmark. It removes all 20
training examples attached to this overlap. To keep a separate development
cohort, we also exclude 1,758 training examples linked to the 78 validation
personas with numeric IDs divisible by ten. These persons are disjoint from
the benchmark. Ten remaining training items lacked the required four valid
choices. The fit therefore uses 16,761 training questions across 721 users.
Earlier development of the text-only and memory features preceded the
overlap audit. The final model was refit after filtering and separately
rechecked on the development cohort. No benchmark outcome informed fitting.

The reader learns from training question text, option text and binary
correctness only. It uses TF-IDF unigrams and bigrams over the training
options and a second block of normalized query and option feature products.
A fixed-seed linear logistic classifier estimates option relevance. We
compared this approach with a pairwise fit during development. Explicit
memory evidence adds weight for distinctive terms supported by retrieved
user turns. A heuristic suppresses terms appearing in withdrawal requests
and penalizes matching suggestions. This English lexical rule can miss
indirect retractions or over-suppress unrelated details. It is not a
storage-level deletion mechanism.

The 225-question development comparison selected the strongest of the
tested feature combinations. With the filtered fit, the full system
answered 131/225 correctly against 123/225 with empty memory. Memory
changed 69 selections. The first eight development questions retained the
same answer text through all 24 option permutations each. These development
numbers are descriptive and include model selection.

### Evaluation

* The unmodified PersonaMem streaming functions ingest each person's chat
  into an independent temporary SQLite store in 20-message chunks. They
  omit system messages and empty turns, run a separate search per question
  using only the query, and delete the user's archive. No options reach
  the retriever. The chronological turn packer's budget is 58,000 UTF-8
  bytes and top-k is 2,000 sessions. The dataset has no conversation dates.
* The three-worker preparation can run while public histories arrive.
  `interleave.py` changes only which ready persona is processed next.
  The queue records source hashes and all 5,000 prompt hashes in original
  order. The harness checks them before accepting a response. It retains
  no previous predictions. Each answer is freshly computed once.
* The local client receives only OmniMemEval's original
  `PM_ANSWER_PROMPT` string. It parses the original query, retrieved turns
  and four labeled options. It cannot see an identifier, question category,
  reference, answer position seed or grading result through this interface.
  Ties are broken by a hash of option text. The harness restores random
  state after the official option shuffle. The reader never uses that state.
* Upstream `pm_responses.process_qa` and `pm_metric.calculate_scores`
  calculate exact choice accuracy. One correct option earns one point.
  The overall denominator is 5,000, with no weighting by category. There is
  no token count for this sparse local model.

## Reproduction

Use a fresh private Linux directory and Python 3.12.16. Set `BOOK` and
`OMNI` to the absolute checkout paths. Put the scripts, manifests and
published summaries in one directory with the original relative paths
including `harness/run.py`. Set `PM` to that directory. The retrieval
backend needs GCC, a working SQLite FTS5 and the pinned native extension.
The numeric dependencies below match the local run. Solver and library
differences may affect the exact weights digest.

```bash
set -eu
umask 077
unset OPENAI_API_KEY OPENROUTER_API_KEY
python -m pip install setuptools==84.2.1 pandas==2.2.3 numpy==2.3.5 \
  scipy==1.17.0 scikit-learn==1.8.0 openpyxl==3.1.5 python-dotenv==1.2.2 \
  rich==15.0.0 pydantic==2.13.4 tiktoken==0.14.0 openai==3.73.0 \
  requests==2.34.2 pyyaml==6.0.3 tqdm==4.70.2
cd "$BOOK"
CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace
cd "$OMNI/scripts"
sha256sum -c "$PM/upstream.sha256"
export PYTHONPATH="$BOOK:$BOOK/src:$OMNI/scripts" LC_ALL=C.UTF-8
export MEMORY_BOOK_TEXT_BACKEND=native OPENBLAS_NUM_THREADS=1
export OMNI_PM_DIR="$(mktemp -d)"
cd "$PM"
sha256sum -c protocol.sha256
python -B fetch_data.py
python -B training.py
python -B validate.py
python -B interleave.py
python -B harness/run.py replay
python -B verify.py "$OMNI_PM_DIR" benchmark.csv.gz
```

The download helper retrieves only the three text tables, the development
sample histories and the benchmark histories. To check arithmetic without
installing the harness or downloading any dataset, run
`python -B verify.py /path/to/public/summary` against the directory containing
`audit.jsonl` and `scores.json`. With the optional original CSV argument and
the upstream scripts in PYTHONPATH, the verifier rebuilds every official
option shuffle and checks the selected option for each row.
