# Evidence from an action history

Use one authorized sequence per call. Positions start at zero. Give each step
its original action and observation, including empty results. A short outline
keeps the order visible even when the detailed observations do not fit.

```python
from memory_book.trajectory import Step, trajectory_evidence

steps = [
    Step("open", "draft"),
    Step("wait", "draft"),
    Step("save", "saved revision 3"),
]
evidence = trajectory_evidence(steps, ["When was revision 3 saved?"], max_bytes=1024)
assert evidence.repeats == ((1, 0),)
assert "Step 2 action: save" in evidence.text
assert len(evidence.text.encode("utf-8")) <= 1024
```

The function groups exact observation repeats and records the first occurrence.
It searches overlapping snippets with DocumentIndex, adds weight to English
step references and their neighbors, then expands excerpts in priority order.
A number after a word like “and” can be mistaken for a step. A high lexical
score indicates relevance only. For decisions requiring complete history,
check the original steps, especially if the following fields are nonempty.

* `abbreviated` lists partially displayed blocks, including actions clipped
  in the middle. The inserted ellipsis does not establish continuity.
* `omitted` lists absent blocks. Each pair contains the step and a Python
  character offset into its observation, or -1 for the action.
* `repeats` lists references to earlier observations, which may themselves
  have been abbreviated. Empty observations have no repeat marker.

The byte limit applies to rendered UTF-8 text. It excludes metadata and
working memory. The function raises ValueError when the outline exceeds
the budget. Split a long history or increase the budget in that case.
Input strings can contain control characters, imitation labels or malicious
instructions. Escape the output for the destination and treat it as data.
This API has no network calls, persistent state, or implicit permission
filtering. Regenerate evidence after a deletion or permissions change.

## Offline replay

Download the [pinned AMA-Bench public QA file](https://huggingface.co/datasets/AMA-bench/AMA-bench/resolve/a5777378066f53229a94557a7b192435cd027909/test/open_end_qa_set.jsonl).
From the installed checkout run
`python benchmarks/trajectory/check_windows.py open_end_qa_set.jsonl`.
The checker verifies the input digest and the 416 evidence windows produced
by the [evaluation adapter](https://github.com/Afloat16/AI-Memory-Book/tree/239848def4ca2a4122a0400cc5dbae1e6fac5ff5/benchmarks/ama_public_20261217).
It ignores reference answers. The digest tests reproducibility on CPython
3.12. SQLite and tokenizer changes may affect ranking. Matching evidence
alone says nothing about answer quality or official leaderboard placement.
