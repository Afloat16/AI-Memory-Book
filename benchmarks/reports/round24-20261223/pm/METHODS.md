# PersonaMem v2 · local choice ranking

Afloat16 · 23 December 2026 · Python 3.12.14 on Linux, SQLite FTS5, CPU.
The [reader and training receipt](../../../round24/training.json) were committed
in [11ecb8c](https://github.com/Afloat16/AI-Memory-Book/tree/11ecb8ce913095604df4447dd36bbc377e737737/benchmarks/round24)
before the benchmark answer pass. The package release stays at v1.0.0.

## Inputs and choices

We used the [PersonaMem v2 text release](https://huggingface.co/datasets/bowen-upenn/PersonaMem-v2/tree/ed956dea41521fc4499acbc63f966e0fd3c053ba)
by bowen-upenn ([paper](https://arxiv.org/abs/2512.06688), CC BY 4.0),
the 32K histories and unmodified answer keys. All three table digests are
checked in [fit.py](../../../round24/fit.py). Only the persona identifier and
history path of the benchmark users enter training exclusion checks.
One user and history overlap the training file. We dropped those 20 training
rows, all 1,758 training rows overlapping development users, and 10 malformed
training rows. The resulting fit used 16,761 questions from 721 users.
The model sees no profile, preference category, reference snippet or persona
ID as a prediction feature. Raw chats, answer keys and trained model files
are kept private.

* The initial text classifier uses training option unigrams and bigrams,
  and their normalized interactions with the question. The vocabulary and
  IDF are fitted once on training choices. Four history-grouped folds give
  out-of-fold logistic scores for training the second stage. A final logistic
  fit uses the full filtered training set.
* A LambdaRank model compares the four choices together. It learns from
  shared and distinctive words, phrasing, answer lengths, query overlap,
  and support in user statements. It scores retraction language separately.
  Training uses all visible user messages in the training histories.
  At evaluation only retrieved user turns count. Assistant assertions never
  become user statements. This lexical heuristic cannot implement deletion.
  Feature rows are symmetric under option permutation. Inference ties use a
  digest of option content, independent of the label position.
* The 78 validation users whose numeric ID is divisible by ten are disjoint
  from both fit and benchmark users. The same fitted ranker got 188/225 with
  retrieved memory and 181/225 with an empty history, changing 11 choices.
  The prior reader got 131/225 and 123/225 respectively. The large gain
  without memory indicates strong answer-writing regularities. The comparison
  measures the complete supervised reader, not retrieval accuracy in isolation.
  It is not comparable to zero-shot hosted systems on equal model settings.

## Reproduction

Use the Round 24 checkout as BOOK, the pinned Round 22 tree as PREV, and
the [upstream OmniMemEval revision](https://github.com/MemTensor/OmniMemEval/tree/f3d8d35cfce8aead40e028eaea243f0fc25a162a)
as OMNI. Use absolute paths and a private empty WORK directory. Run in a
fresh virtual environment without model credentials. The old harness and
parser come from the project rather than a Python package.

```bash
set -eu
umask 077
unset OPENAI_API_KEY OPENROUTER_API_KEY
BOOK="$PWD"
WORK="$(mktemp -d)"
PREV="$WORK/previous"
OMNI="$WORK/OmniMemEval"
git fetch origin bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10
git worktree add --detach "$PREV" bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10
git clone https://github.com/MemTensor/OmniMemEval.git "$OMNI"
git -C "$OMNI" checkout --detach f3d8d35cfce8aead40e028eaea243f0fc25a162a
PM="$PREV/benchmarks/reports/round22-20261218/pm"
export PYTHONPATH="$BOOK:$BOOK/src:$OMNI/scripts:$PM"
export LC_ALL=C.UTF-8 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export MEMORY_BOOK_TEXT_BACKEND=native
python -m pip install setuptools==84.2.1 numpy==2.5.5 scipy==1.17.0 scikit-learn==1.8.0 \
  lightgbm==4.7.0 pandas==2.2.3 openpyxl==3.1.5 tiktoken==0.12.0 rich==15.0.0 \
  openai==3.76.1 requests==2.34.2 python-dotenv==1.2.2 pydantic==2.13.4 \
  tqdm==4.70.2 PyYAML==6.0.3
CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace
(cd "$PM" && sha256sum -c protocol.sha256)
cd "$WORK"
python -B -m benchmarks.round24.fetch_persona data
python -B -m benchmarks.round24.fit data model
python -B -m benchmarks.round24.persona data model
python -B -m benchmarks.round24.prepare data queue
python -B -m benchmarks.round24.persona data model --replay queue
python -B "$PM/verify.py" queue data/benchmark.csv
python -B -m benchmarks.round24.verify_persona "$PM" queue
```

The fit stages were run separately using a private intermediate array of
out-of-fold scores. We downloaded the same CSV files uncompressed and used
a separate local downloader for histories. The commands above combine the
stages and use the pinned downloader. Numerical library and CPU differences
can change the trained weights. The [run receipt](../../../round24/training.json)
identifies both local model files.

## Retrieval, grading and integrity

Each of the 200 users gets a fresh isolated index. The input is partitioned
by OmniMemEval's 20-message batches. System and empty messages are omitted.
Only the question enters search, with 2,000 sessions and 58,000 UTF-8 bytes
as upper limits. The accelerated preparation reuses one session index per
snapshot. It bypasses repeated upstream ingestion and checks the complete
ordered prompt digest against the [previous adapter run](https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round22-20261218/pm).
A separate preparation using the slower adapter was interrupted before
inference. Its partial queue was discarded. The validation process was
restarted after a dependency installation. Neither event consumed a
benchmark prediction.

To reproduce the queue through the original streaming adapter, copy the
pinned PM scripts into the data directory, clear the optional AIMEMORYBOOK
mode variables, and substitute these commands for the preparation step.
Use a new empty output path. The ordered prompt hashes must agree.

```bash
cp -r "$PM/harness" "$WORK/data/"
export OMNI_PM_DIR="$WORK/queue"
python -B "$WORK/data/harness/run.py" prepare
```

The standard PM answer template, shuffle, matching and scoring modules are
unchanged. We used the current upstream tree, whose helper and registry
files have evolved since the older adapter. The local client parses only
the rendered user message. It cannot read the question number, shuffle
state, reference answer or category. The harness restores random state
after shuffling. One answer per question goes through upstream
`pm_responses.process_qa` and `pm_metric.calculate_scores`. Exact option
matching earns one point. All questions carry equal weight. There is no
LLM judge and no hosted API usage or token count.

## Post-run control

After saving the official scorer output, we measured dependence on
history separately. The control receives the same rendered prompts and
passes an empty history to the fitted reader's feature extractor. The
[control script](../../../round24/ablation.py) preserves the primary audit
and uses a fresh temporary directory. To reproduce it from WORK with the
same environment, model and completed queue, run the following command.

```bash
python -B -m benchmarks.round24.ablation data model queue ablation.json
cmp ablation.json "$BOOK/benchmarks/reports/round24-20261223/pm/ablation.json"
```

The published 83.06% uses only the original history-enabled predictions.
The separate 81.22% control quantifies the answer model's reliance on
question and choice text. No control answer can replace a primary answer.
