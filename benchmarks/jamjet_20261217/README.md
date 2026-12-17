# Frozen LongMemEval-S reader and judge

Single prospective protocol for all 500 original questions. No winner
selection across reader runs. There is no estimate of performance on new
data. The [comparison](https://jamjet.dev/benchmarks/engram-longmemeval/)
uses the raw count divided by 500. Only the organizer can accept an entry.

The provider is AI-Memory-Book 0.14.0.dev1, from
[193d90d0](https://github.com/Afloat16/AI-Memory-Book/tree/193d90d0a53c83ebfb3f099bfe5eaec33836e37e).
The dated turn packer is an experimental client of the session retriever.
See [context notes](CONTEXT.md) for the public development history. The
same system was previously developed and tested for retrieval using the
public corpus. This run freezes the reader, packer and judge before any
end-to-end results from this protocol. It does not use the oracle file.
No answer, question type, question identifier, evidence labels or
has_answer flags enter the reader. Data are checksum-pinned in prepare.py.

GPT-6.1 Terra reads individual questions, a maximum of 58,000 UTF-8
bytes of retrieved history and the supplied question date. It uses
high reasoning with a 3,800-token output cap. There are no tools.
An empty model output stays empty. The run does not drop questions.
All predictions are frozen before reference-based grading starts.

The [official judge source](https://github.com/xiaowu0162/LongMemEval/blob/9e0b455f4ef0e2ab8f2e582289761153549043fc/src/evaluation/evaluate_qa.py)
is fetched and verified by SHA-256. Only its original prompt function
is loaded. The client replicates the script's OpenAI request and verdict
logic, including the abstention branch, without logging references. One
response per question from gpt-4o-mini-2024-07-18, temperature 0, n=1,
max_tokens=10. No override, alternative judge, or manual relabeling.
Transport retries may occur. Timeouts of uncertain cost retain their
full cost reservation. The model endpoints can vary between runs.

## Reproduction

Costs apply. Use a separate checkout of this frozen revision and a
fresh CPython 3.12 environment on Linux with GCC and SQLite FTS5.
Provide an OpenAI project key securely only to the two paid commands.
In a local shell, read it into a non-exported variable without echo.
Recheck service availability and current token pricing before running.
The script budgets use the standard rates at the time of the experiment.

From the repository root in Bash, on a fresh working tree:

```bash
set -eu
python -m pip install setuptools==80.9.0
CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace
export PYTHONPATH="$PWD/src:$PWD" MEMORY_BOOK_TEXT_BACKEND=native
p="$PWD/benchmarks/jamjet_20261217"
work=$(mktemp -d)
cd "$work"
python -B "$p/test_jam_context.py"
python -B "$p/prepare.py"
python -B "$p/test_official_mini.py"
python -B "$p/test_transport.py"
read -rsp 'OpenAI key ' local_key
OPENAI_API_KEY="$local_key" python -ISB "$p/paid.py" read
python -B "$p/score.py" prepare
OPENAI_API_KEY="$local_key" python -ISB "$p/paid.py" judge
unset local_key
python -B "$p/score.py" summarize
```

The work directory contains the source, histories, references, predictions
and raw judge outputs. Keep them private. Only report.json is intended
for publication. Its outcomes are in source order. Each row contains
the SHA-256 of the public question ID, the SHA-256 of the exact answer
and the official binary label. Count the ones to independently recount.
To rerun the unmodified upstream CLI on your private output use
`python evaluate_qa.py gpt-4o-mini hypotheses.jsonl source.json`
in a separately prepared LongMemEval environment. This incurs additional
charges and the original verbose script prints reference data.
