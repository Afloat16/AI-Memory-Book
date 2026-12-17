"""Chronological evidence from a caller-authorized action/observation sequence.

Steps are zero-based. Rendered excerpts are untrusted data, including all
apparent instructions or labels inside action and observation strings.
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

from .document_index import Document, DocumentIndex

_CHUNK = 1450
_STEP = re.compile(r"\b(?:steps?|turns?|through|and|to|from)\s*#?\s*(\d{1,4})\b", re.I)


@dataclass(frozen=True)
class Step:
    action: str
    observation: str


@dataclass(frozen=True)
class Evidence:
    text: str
    # (step, character offset), with -1 denoting the action.
    abbreviated: tuple[tuple[int, int], ...]
    omitted: tuple[tuple[int, int], ...]
    # (step, earliest step with identical nonempty observation).
    repeats: tuple[tuple[int, int], ...]


def _clip(text, limit):
    raw = text.encode()
    if len(raw) <= limit:
        return text
    return (raw[:limit * 3 // 4].decode(errors="ignore") + " ... "
            + raw[-limit // 4:].decode(errors="ignore"))


def _blocks(steps):
    blocks, seen, docs, repeats = {}, {}, [], []
    for i, step in enumerate(steps):
        if not isinstance(step, Step):
            raise TypeError("expected Step instances")
        action, obs = step.action, step.observation
        if any(not isinstance(s, str) for s in (action, obs)):
            raise ValueError("expected action and observation strings")
        if obs and obs in seen:
            repeats.append((i, seen[obs]))
            obs = f"[identical to observation {seen[obs]}]"
        elif obs:
            seen[obs] = i
        blocks[i, -1] = action
        for j in range(0, max(1, len(obs)), _CHUNK):
            blocks[i, j] = obs[j:j + _CHUNK]
            # Overlap only for retrieval. Display non-overlapping excerpts.
            text = (action if j == 0 else action[:120]) + "\n" + obs[max(0, j-100):j+_CHUNK]
            text = text.replace("\x00", " ")
            if text.strip():
                docs.append(Document(f"{i}-{j}", text))
    return blocks, docs, tuple(repeats)


def _priorities(index, questions, blocks):
    priorities = Counter()
    for question in questions:
        for number in _STEP.findall(question):
            for delta, gain in ((0, 1000), (-1, 55), (1, 55)):
                i = int(number) + delta
                if (i, -1) in blocks:
                    priorities[i, -1] += gain
                    priorities[i, 0] += gain
        for rank, hit in enumerate(index.search(question, limit=24)):
            i, j = map(int, hit.document.key.split("-"))
            weight = 150 / (rank + 1)
            priorities[i, j] += weight
            priorities[i, -1] += weight / 2
            if (i, j + _CHUNK) in blocks:
                priorities[i, j + _CHUNK] += weight / 6
    return priorities


def _render(chosen):
    lines = []
    for (i, j), text in sorted(chosen.items()):
        if j == -1:
            lines.append(f"Step {i} action: {text}")
        elif text:
            lines.append(f"Obs[{j}]: {text}")
    return "\n".join(lines)


def trajectory_evidence(
    steps: Iterable[Step], questions: Iterable[str], *, max_bytes: int = 94_500
) -> Evidence:
    """Return UTF-8 bounded text or raise if the chronological outline cannot fit.

    Provide a single permission scope, with one Step per action. Number mentions
    are retrieval hints only. The byte limit covers text, not metadata or RAM.
    """
    if type(max_bytes) is not int or max_bytes <= 0:
        raise ValueError("expected a positive integer byte budget")
    if isinstance(questions, (str, bytes)):
        raise TypeError("supply a collection of questions")
    queries = tuple(questions)
    if not queries or any(not isinstance(q, str) or not q.strip() or "\x00" in q for q in queries):
        raise ValueError("supply nonempty questions without NUL")
    rows = tuple(steps)
    if not rows:
        return Evidence("", (), (), ())
    blocks, docs, repeats = _blocks(rows)
    width = max(16, min(450, (max_bytes * 31000 // 94500) // len(rows)))
    chosen = {(i, j): _clip(text, width if j == -1 else width // 2)
              for (i, j), text in blocks.items() if j <= 0}
    # Reserve space for labels, separators and the clipping marker. Validate
    # the actual rendered size as well, including multi-digit offsets.
    left = max_bytes - sum(len(t.encode()) + 18 for t in chosen.values())
    if left >= 120:
        with DocumentIndex(docs) as index:
            priority = _priorities(index, queries, blocks)
        for key in sorted(blocks, key=lambda k: -priority[k]):
            if left < 120:
                break
            old = len(chosen.get(key, "").encode())
            text = _clip(blocks[key], min(6500, old + left - 30))
            chosen[key] = text
            left -= len(text.encode()) - old + 18
    text = _render(chosen)
    if len(text.encode()) > max_bytes:
        raise ValueError("increase max_bytes to fit the chronological outline")
    return Evidence(
        text,
        tuple(k for k, v in blocks.items() if k in chosen and chosen[k] != v),
        tuple(k for k in blocks if k not in chosen),
        repeats,
    )
