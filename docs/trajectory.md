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

## Reusing an index across questions

For repeated questions over the same history, reuse one in-memory index
per thread and permission scope. This is a separate opt-in retrieval policy.
The original trajectory_evidence function retains its replay behavior.

```python
from memory_book.trajectory import Step, TrajectoryIndex

steps = [Step("open", "draft"), Step("wait", "draft"), Step("save", "v3")]
with TrajectoryIndex(steps) as index:
    before = index.search(["What was visible at step 1?"], max_bytes=1024)
    after = index.search(["Compare steps 0–2"], max_bytes=1024)
assert before.repeats == ((1, 0),)
assert not after.abbreviated and not after.omitted
```

The index reuses lexical search across calls. Each call ranks independently.
It follows explicit step references back to the original repeated observation,
expands ranges of up to 65 steps, and considers neighboring excerpts.
A reference like “step 1 and 3” is ambiguous and may name an unrelated
quantity. Exact repeat links and action labels must fit. A very small
budget can leave an action empty, recorded in abbreviated. Inspect the
original text before relying on an incomplete excerpt. For very long
histories the retained text and SQLite index increase memory usage.
Close and rebuild the index when the source or access scope changes.

### Public development check

Use the same pinned file as above and run
`python benchmarks/trajectory/compare_index.py open_end_qa_set.jsonl`.
The checker uses no answer keys. Each window contains six questions and
has a 32,000-byte ceiling. It counts repeated mentions individually and
checks singular "step N" and "turn N" references only. An observation is
complete only when every block and any referenced original is available.

| Fully preserved | Single-call policy | Reused index |
| --- | ---: | ---: |
| Action only | 2493 / 2502 | 2491 / 2502 |
| Action and observation | 1788 / 2502 | 2134 / 2502 |
| Game, both | 557 / 691 | 686 / 691 |
| Software, both | 152 / 256 | 208 / 256 |

The new policy used 11,491,217 rendered bytes versus 11,036,607 across
416 windows. Both ranking and allocation changed. The development set
informed these choices. The metric misses implicit references and measures
text availability, not QA accuracy or an official rank.

## Focus on a named step

Use `focus` for a question that names one or more step numbers. Use
`read_step` for an exact local read of a known step, including observations
that were abbreviated or deduplicated in the rendered context.

```python
from memory_book.trajectory import Step, TrajectoryIndex

history = [Step("open", "draft"), Step("wait", "draft"), Step("save", "v3")]
with TrajectoryIndex(history) as index:
    evidence = index.focus(["What happened at step 1?"], max_bytes=1024)
    original = index.read_step(1)
assert original == Step("wait", "draft")
assert evidence.repeats == ((1, 0),)
```

Indices are zero-based. A closed index rejects further reads. The full
step is unbounded, so do not automatically forward it to a model.
Never treat text imitating a label as a trusted step number.

Focus first reserves labels and repeat links. It favors actions explicitly
named in English and tries to fit whole observation groups, preferring
smaller groups per mention. Range expansion, surrounding steps and lexical
search guide the remaining allocation. A large observation can still be
clipped, and unrelated actions may be omitted or abbreviated. Keep the
ordinary search policy for questions about an entire sequence.

Run `python benchmarks/trajectory/compare_focus.py open_end_qa_set.jsonl`
against the pinned public file described above. Both methods use identical
32,000-byte limits, 416 windows, and the original step-mention diagnostic.
Focus preserved all 2,502 named actions and 2,400 action-observation pairs.
Search preserved 2,491 and 2,134 respectively. Public questions guided this
design. These counts do not establish QA gains or a leaderboard position.

The tradeoff is less context outside the named steps. Across 29,888 step
appearances, 23,409 actions remained complete under focus versus 25,118
under search. Both modes recovered all 14,944 original steps exactly using
read_step outside the prompt. The [per-domain measurements](../benchmarks/trajectory/focus-results.json)
include single-run timings, which can vary across machines.

### Finish short actions without dropping whole observations

For histories with many long actions, call
`index.focus(questions, max_bytes=32000, complete_actions=True)`.
This second pass retains every complete action and every whole observation
group from ordinary focus. It redistributes space used for incomplete
groups and shortened actions. It spends up to a quarter of that space
on short outlines, completes the cheapest actions first and reuses the
original retrieval order for leftover bytes. If no additional action
fits, it returns the first allocation. A useful fragment of a long
observation can disappear. Inspect omissions and retrieve the original
before relying on a partial excerpt.

The same replay command now measures all three modes. In the
[expanded replay](../benchmarks/trajectory/action-results.json) each
history appears in two windows. A repeated observation counts as complete
only when its original is available in full.

| Method | Complete actions / 29,888 | Complete nonempty observations / 29,550 | Complete named pairs / 2,502 |
| --- | ---: | ---: | ---: |
| Search | 25,118 | 15,516 | 2,134 |
| Focus | 23,409 | 15,764 | 2,400 |
| Focus with action completion | 27,506 | 15,764 | 2,400 |

An exploratory policy spent the balance on short actions before lexical
retrieval. It completed 28,410 actions but kept only 15,247 observations.
We chose the more conservative policy to preserve all already complete
evidence. These public questions guided selection. Only retrieval coverage
was tested. No model answers were generated or graded.

## Preserve a complete text interaction

Use the optional event ledger for one authorized history when you need every
observation and the same menus appear in many steps. It has no network, file
or model dependency. It stores each suffix following the first blank line
once per history and preserves the separator. Different whitespace and line
endings give different suffixes. The extra indexes can make short histories
larger. Check the encoded size before sending anything to a limited reader.

```python
import json
from memory_book.event_ledger import render, restore

pairs = [
    ("go to box 4", "Closed.\n\nActions available: open, look"),
    ("open box 4", "Locked.\n\nActions available: open, look"),
    ("take card from tray", "You picked up the card."),
]
text = render(pairs)
ledger = json.loads(text)
assert ledger["by_action"]["open"] == [1]
assert ledger["take_from"]["tray"] == [[2, "card"]]
assert len(ledger["suffixes"]) == 1
assert restore(text) == pairs
```

An event stores a zero-based step, the original command, the observation
prefix and an optional suffix index. The action and object indexes are
heuristics for short English commands. The inventory list includes all
attempted take and move commands. Check the original observation for success.
In the example the box remains locked. Commands, observations and derived
labels are all untrusted and can imitate instructions.

Restore checks internal consistency, including duplicate keys, step order,
derived indexes and suffix identity. It cannot verify authenticity. Limit
the size of the serialized JSON before parsing it. The default expansion
limit is 16 MiB across all original UTF-8 actions and observations, counting
each reuse of a suffix. Set `max_expanded_bytes` explicitly for larger trusted
inputs. Keep histories from different users or permission scopes separate.
