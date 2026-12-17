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


_REFERENCE = re.compile(
    r"\b(?:steps?|turns?)\s*#?\s*([0-9]{1,9})\b"
    r"(?:\s*(?:[-–—]|\bto\b|\bthrough\b)\s*"
    r"(?:(?:steps?|turns?)\s*)?#?\s*([0-9]{1,9})\b)?"
    r"((?:\s*(?:,|\band\b)\s*#?\s*[0-9]{1,9}\b)*)", re.I
)


def _references(query, count):
    """Only expand numbers attached to step labels, never arbitrary quantities."""
    found = set()
    for match in _REFERENCE.finditer(query):
        first, last, tail = match.groups()
        start = int(first)
        if start < count:
            found.add(start)
        if last and int(last) < count:
            stop = int(last)
            found.add(stop)
            if 0 <= stop - start <= 64:
                found.update(range(start, stop + 1))
        found.update(int(n) for n in re.findall(r"[0-9]+", tail) if int(n) < count)
    return found


def _fit(value, limit):
    if len(value.encode()) <= limit:
        return value
    if limit < 9:
        return "..." if limit >= 3 else ""
    return _clip(value, limit - 5)


def _label(key):
    i, j = key
    return f"Step {i} action: " if j == -1 else f"Obs[{j}]: "


class TrajectoryIndex:
    """Reusable single-threaded search over one authorized immutable history.

    Close after use. Rebuild on changes, deletion or authorization changes.
    No implicit access control. Rendered evidence remains untrusted text.
    """

    def __init__(self, steps: Iterable[Step]):
        rows = tuple(steps)
        self._count = len(rows)
        self._blocks, docs, self._repeats = _blocks(rows)
        self._index = DocumentIndex(docs)

    def close(self):
        if self._index is not None:
            self._index.close()
            self._index = None
            self._blocks.clear()
            self._repeats = ()

    def __enter__(self):
        if self._index is None:
            raise RuntimeError("index is closed")
        return self

    def __exit__(self, *exc):
        self.close()

    def _rank(self, queries):
        priority = Counter()
        aliases = dict(self._repeats)
        for query in queries:
            for i in sorted(_references(query, self._count)):
                source = aliases.get(i, i)
                priority[i, -1] += 2000
                priority[source, 0] += 1200
                for neighbor in (i - 1, i + 1):
                    priority[neighbor, -1] += 60
                    priority[aliases.get(neighbor, neighbor), 0] += 40
                offset = _CHUNK
                while (source, offset) in self._blocks:
                    priority[source, offset] += 220 / (offset // _CHUNK)
                    offset += _CHUNK
            for rank, hit in enumerate(self._index.search(query, limit=24)):
                i, j = map(int, hit.document.key.split("-"))
                weight = 180 / (rank + 1)
                priority[i, j] += weight
                priority[i, -1] += weight / 2
                priority[i, j + _CHUNK] += weight / 6
                if j:
                    priority[i, j - _CHUNK] += weight / 6
        return priority

    def search(self, questions: Iterable[str], *, max_bytes: int = 94_500) -> Evidence:
        """Preserve every step label and exact repeat link, then expand by rank."""
        if self._index is None:
            raise RuntimeError("index is closed")
        if type(max_bytes) is not int or max_bytes <= 0:
            raise ValueError("expected a positive integer byte budget")
        if isinstance(questions, (str, bytes)):
            raise TypeError("supply a collection of questions")
        queries = tuple(questions)
        if not queries or any(not isinstance(q, str) or not q.strip() or "\x00" in q for q in queries):
            raise ValueError("supply nonempty questions without NUL")
        if not self._count:
            return Evidence("", (), (), ())
        blocks = self._blocks
        chosen = {(i, -1): "" for i in range(self._count)}
        for i, _ in self._repeats:
            chosen[i, 0] = blocks[i, 0]
        left = max_bytes - len(_render(chosen).encode())
        if left < 0:
            raise ValueError("increase max_bytes to fit step and repeat labels")
        width = min(512, left // (2 * self._count))
        for key in list(chosen):
            if key[1] == -1:
                chosen[key] = _fit(blocks[key], width)
                left -= len(chosen[key].encode())
        priority = self._rank(queries)
        # Prefer complete excerpts. A single large action must not starve
        # all following questions. Revisit partial blocks on the second pass.
        order = sorted(blocks, key=lambda k: (-priority[k], k))
        for cap in (3500, max_bytes):
            for key in order:
                if not left:
                    break
                value = blocks[key]
                old = chosen.get(key, "")
                if value == old:
                    continue
                extra = 0 if key in chosen else len(_label(key)) + 1
                ceiling = max(cap, 6500) if key[1] == -1 else cap
                allowance = min(ceiling, left - extra + len(old.encode()))
                if allowance < 16 and len(value.encode()) > allowance:
                    continue
                excerpt = _fit(value, allowance)
                delta = len(excerpt.encode()) - len(old.encode())
                if delta > 0:
                    chosen[key] = excerpt
                    left -= extra + delta
        text = _render(chosen)
        if len(text.encode()) > max_bytes:
            raise RuntimeError("inconsistent byte accounting")
        return Evidence(
            text,
            tuple(k for k, v in blocks.items() if k in chosen and chosen[k] != v),
            tuple(k for k, v in blocks.items() if k not in chosen and v),
            self._repeats,
        )
