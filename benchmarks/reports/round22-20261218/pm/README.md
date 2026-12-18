# PersonaMem v2 · supervised local choice reader

Afloat16 ran the complete text benchmark on December 18, 2026. The reader
selected the correct option in **2,718 of 5,000** questions (54.36%).
The [existing reproduction table](https://github.com/MemTensor/OmniMemEval/blob/ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7/docs/user_memory/benchmark_results/personamem-v2.md)
lists MemOS at 40.58%. The answer models and training differ. This
comparison cannot attribute the difference to memory retrieval alone.

All 200 benchmark people were included. **One person and history link
appeared across the train and benchmark files.** The 20 related training
questions were excluded before fitting. No benchmark question was removed.
The remaining fit used 16,761 questions from 721 people, after excluding
validation users and malformed records. See [training counts](training.json).
The separate validation ablation used 225 items from 78 people outside
the fit and benchmark. The model selected 123 correct using only the question
and options and 131 with history. It changed 69 choices. The validation
control makes the contribution of option wording particularly important.

## Reproduction

Use the [AI-Memory-Book checkout](https://github.com/Afloat16/AI-Memory-Book/tree/405299b978c5a01f7e6eb62ad494e5d9472fb59c)
with [OmniMemEval and the adapter](https://github.com/Afloat16/OmniMemEval/tree/5b63b06416232e50b93c07e34193681d1ea90945)
and follow [the exact commands](METHODS.md). The
[choice protocol](https://github.com/Afloat16/AI-Memory-Book/tree/aab01d3872b17846aa3c694990cbdfb41cfdf56e/benchmarks/omni22/pm)
was fixed separately. There was one answer pass with no failed,
timed-out, excluded or skipped items. No model API or LLM judge was used.

Use `python -B verify.py .` from this directory to check the
[5,000 predictions](audit.jsonl) against the [summary](scores.json).
With the original benchmark CSV and upstream scripts the verifier also
reconstructs the option shuffles and recomputes the correctness of each
selected letter. No transcripts, training records or model weights are
redistributed. See [dataset attribution and protocol](METHODS.md).
