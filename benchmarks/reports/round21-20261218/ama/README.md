# Final AMA replay using the packaged reader index

We re-created the input byte stream for all 30 interaction histories from
the public release with the [PR 23 provider](https://github.com/Afloat16/AI-Memory-Book/tree/f610357cdb85e23dd1f33c30ddc582932ab03f58).
The [reader checksum](product.json) agrees with the original
[frozen input check](https://github.com/Afloat16/AI-Memory-Book/blob/78c0400987ffb1f9e781853ae31fbd341905633a/.github/workflows/ama-state20.yml)
for all 3,610 steps. This includes questions, goals and the complete recorded
input. Indexed history size decreased 56.62% in UTF-8 bytes. This is a byte
count, not a token or accuracy estimate.

The [offline replay](replayed.json) also passed all 2,496 previously recorded
judge responses back into the pinned public AMA-Hub evaluator. Every boolean
in the saved file matched. The canonical Space validator accepted the file
locally. **71.36%** is the developer-side 24-cell mean, with 1,787 positive
judgments. There is no new official evaluation or second submission here.
See [round 20](../../round20-20261218/ama/) for benchmark tuning, stated
model differences, uncertainty and earlier scores.

Use the product checkout and this directory with the original public test
JSONL as QUESTIONS. Only the second check requires the private inputs.
Neither command sends a request.

```sh
export PYTHONPATH="$BOOK/src:$PWD/../../round20-20261218/ama"
python -B verify_product.py "$QUESTIONS" | diff -u product.json -
python -B verify_judgments.py "$HUB" "$QUESTIONS" "$FINAL" "$BASE_DECISIONS" "$INTERACTION_DECISIONS" | diff -u replayed.json -
```
