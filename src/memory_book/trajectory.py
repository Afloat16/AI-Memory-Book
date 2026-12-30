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
    # Insertion order is the chronological tie breaker for both rankers.
    blocks, seen, repeats = {}, {}, []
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
    return blocks, tuple(repeats)


def _documents(blocks):
    for (i, j), chunk in blocks.items():
        if j == -1:
            continue
        # Overlap only for retrieval. Display non-overlapping excerpts.
        action = blocks[i, -1]
        prefix = action if not j else action[:120]
        overlap = blocks[i, j - _CHUNK][-100:] if j else ""
        text = (prefix + "\n" + overlap + chunk).replace("\x00", " ")
        if text.strip():
            yield Document(f"{i}-{j}", text)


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


def _render(chosen, *, chronological=False):
    lines = []
    items = chosen.items() if chronological else sorted(chosen.items())
    for (i, j), text in items:
        if j == -1:
            lines.append(f"Step {i} action: {text}")
        elif text:
            lines.append(f"Obs[{j}]: {text}")
    return "\n".join(lines)


def _all_expandable(blocks, left):
    # A sufficient bound independent of the order. Reserve the full block
    # even if some of it was already charged against the initial outline.
    left -= 120
    for text in blocks.values():
        if type(text) is not str or len(text) > min(6500, left - 18):
            return False
        try:
            size = len(text.encode())
        except UnicodeEncodeError:
            return False
        left -= size + 18
        if size > 6500 or left < 0:
            return False
    return True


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
    blocks, repeats = _blocks(rows)
    width = max(16, min(450, (max_bytes * 31000 // 94500) // len(rows)))
    chosen = {(i, j): _clip(text, width if j == -1 else width // 2)
              for (i, j), text in blocks.items() if j <= 0}
    # Reserve space for labels, separators and the clipping marker. Validate
    # the actual rendered size as well, including multi-digit offsets.
    left = max_bytes - sum(len(t.encode()) + 18 for t in chosen.values())
    if left >= 120:
        if _all_expandable(blocks, left):
            text = _render(blocks, chronological=True)
            if len(text.encode()) <= max_bytes:
                return Evidence(text, (), (), repeats)
        with DocumentIndex(_documents(blocks)) as index:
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
        self._blocks, self._repeats = _blocks(rows)
        self._origins = dict(self._repeats)
        self._outline = {k: "" for k in self._blocks if k[1] == -1}
        for i in self._origins:
            self._outline[i, 0] = self._blocks[i, 0]
        self._outline_bytes = len(_render(self._outline).encode())
        # No rendered text or queries are cached. Count only the additional
        # bytes beyond the mandatory action labels and repeat links.
        self._full_bytes = self._outline_bytes
        for key, text in self._blocks.items():
            if type(text) is not str:
                self._full_bytes = None
                break
            if text and not self._outline.get(key):
                if key[1] != -1:
                    self._full_bytes += len(_label(key)) + 1
                try:
                    self._full_bytes += len(text.encode())
                except UnicodeEncodeError:
                    # Keep read_step available even for unencodable sources.
                    # Preserve errors at the original point of use.
                    self._full_bytes = None
                    break
        self._index = DocumentIndex(_documents(self._blocks))

    def close(self):
        if self._index is not None:
            self._index.close()
            self._index = None
            self._blocks.clear()
            self._outline.clear()
            self._origins.clear()
            self._repeats = ()

    def __enter__(self):
        if self._index is None:
            raise RuntimeError("index is closed")
        return self

    def __exit__(self, *exc):
        self.close()

    def _rank(self, queries):
        priority = Counter()
        aliases = self._origins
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
        queries = self._validate_questions(questions, max_bytes)
        if not self._count:
            return Evidence("", (), (), ())
        blocks = self._blocks
        if self._full_bytes is not None and max_bytes >= self._full_bytes:
            return self._evidence(blocks, max_bytes)
        chosen = self._outline.copy()
        left = max_bytes - self._outline_bytes
        if left < 0:
            raise ValueError("increase max_bytes to fit step and repeat labels")
        width = min(512, left // (2 * self._count))
        for key in self._outline:
            if key[1] == -1:
                chosen[key] = _fit(blocks[key], width)
                left -= len(chosen[key].encode())
        priority = self._rank(queries)
        # Prefer complete excerpts. A single large action must not starve
        # all following questions. Revisit partial blocks on the second pass.
        order = sorted(blocks, key=lambda k: priority.get(k, 0), reverse=True)
        for cap in (3500, max_bytes):
            for key in order:
                if not left:
                    break
                value = blocks[key]
                old = chosen.get(key, "")
                if value == old:
                    continue
                if left < 10 and key not in chosen and self._full_bytes is not None:
                    continue  # At least a newline, "Obs[0]: " and one byte.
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
        return self._evidence(chosen, max_bytes)

    def _validate_questions(self, questions, max_bytes):
        if self._index is None:
            raise RuntimeError("index is closed")
        if type(max_bytes) is not int or max_bytes <= 0:
            raise ValueError("expected a positive integer byte budget")
        if isinstance(questions, (str, bytes)):
            raise TypeError("supply a collection of questions")
        queries = tuple(questions)
        if not queries or any(not isinstance(q, str) or not q.strip() or "\x00" in q for q in queries):
            raise ValueError("supply nonempty questions without NUL")
        return queries

    def _evidence(self, chosen, max_bytes):
        blocks = self._blocks
        text = _render(chosen, chronological=chosen is blocks)
        if len(text.encode()) > max_bytes:
            raise RuntimeError("inconsistent byte accounting")
        if chosen is blocks:
            return Evidence(text, (), (), self._repeats)
        abbreviated, omitted = [], []
        for key, value in blocks.items():
            part = chosen.get(key)
            if part is None:
                if value:
                    omitted.append(key)
            elif part != value:
                abbreviated.append(key)
        return Evidence(text, tuple(abbreviated), tuple(omitted), self._repeats)

    def read_step(self, number: int) -> Step:
        """Recover an original step, including the full text of a repeated observation.

        This is an unbounded local read, separate from the prompt budget.
        Never parse action or observation labels from rendered text to do this.
        """
        if self._index is None:
            raise RuntimeError("index is closed")
        if type(number) is not int or not 0 <= number < self._count:
            raise IndexError("step outside history")
        origin = self._origins.get(number, number)
        parts = []
        offset = 0
        while (origin, offset) in self._blocks:
            parts.append(self._blocks[origin, offset])
            offset += _CHUNK
        return Step(self._blocks[number, -1], "".join(parts))

    def focus(
        self, questions: Iterable[str], *, max_bytes: int = 94_500,
        complete_actions: bool = False,
    ) -> Evidence:
        """Spend the context on whole named steps first, then ranked excerpts.

        Keeps all step numbers and repeat links, but can leave unrelated actions
        blank. With complete_actions, rebalance partial evidence to finish
        short actions. This can displace parts of incomplete observations.
        Use read_step for exact recovery.
        """
        if not isinstance(complete_actions, bool):
            raise TypeError("complete_actions must be a boolean")
        queries = self._validate_questions(questions, max_bytes)
        if not self._count:
            return Evidence("", (), (), ())
        blocks = self._blocks
        if self._full_bytes is not None and max_bytes >= self._full_bytes:
            return self._evidence(blocks, max_bytes)
        aliases = self._origins
        chosen = self._outline.copy()
        left = max_bytes - self._outline_bytes
        if left < 0:
            raise ValueError("increase max_bytes to fit step and repeat labels")

        def cost(key):
            # The labels contain ASCII only, including the leading newline.
            label = 0 if key in chosen else len(_label(key)) + 1
            return label + len(blocks[key].encode()) - len(chosen.get(key, "").encode())

        def keep(key):
            nonlocal left
            if not blocks[key]:
                return
            size = cost(key)
            if size <= left:
                left -= size
                chosen[key] = blocks[key]

        direct = Counter()
        nearby = Counter()
        for query in queries:
            nearby.update(_references(query, self._count))
            direct.update(n for n in (int(m.group(1)) for m in _REFERENCE.finditer(query))
                          if n < self._count)
        # Explicit endpoints take precedence over inferred ranges. Shorter
        # equally requested actions win ties instead of using insertion order.
        for i in sorted(direct, key=lambda n: (-direct[n], cost((n, -1)), n)):
            keep((i, -1))
        requested = Counter()
        for i, count in direct.items():
            requested[aliases.get(i, i)] += count
        bundles = []
        for origin, weight in requested.items():
            keys = []
            offset = 0
            while blocks.get((origin, offset)):
                keys.append((origin, offset))
                offset += _CHUNK
            size = sum(cost(k) for k in keys)
            bundles.append((size / weight, origin, size, keys))
        for _, _, size, keys in sorted(bundles):
            if size <= left:
                for key in keys:
                    keep(key)

        def outline(keys, cap, divisor):
            nonlocal left
            width = min(cap, left // (divisor * len(keys))) if keys else 0
            for key in keys:
                excerpt = _fit(blocks[key], width)
                chosen[key] = excerpt
                left -= len(excerpt.encode())

        def fill(order):
            nonlocal left
            for key in order:
                if not left:
                    break
                if left < 10 and key not in chosen and self._full_bytes is not None:
                    continue
                if cost(key) <= left:
                    keep(key)
                    continue
                overhead = 0 if key in chosen else len(_label(key)) + 1
                old = len(chosen.get(key, "").encode())
                if left - overhead >= 16:
                    excerpt = _fit(blocks[key], left - overhead + old)
                    used = len(excerpt.encode()) - old
                    if used > 0:
                        chosen[key] = excerpt
                        left -= overhead + used

        rest = [(n, -1) for n in range(self._count)
                if blocks[n, -1] and not chosen[n, -1]]
        outline(rest, 320, 2)
        remaining = [k for k, v in blocks.items() if v and chosen.get(k) != v]
        if left and remaining:
            if self._full_bytes is None and sum(cost(k) for k in remaining) <= left:
                fill(remaining)
                return self._evidence(chosen, max_bytes)
            priority = self._rank(queries)
            for i, weight in nearby.items():
                priority[i, -1] += weight
            order = sorted(remaining, key=lambda k: priority.get(k, 0), reverse=True)
            fill(order)
            if complete_actions:
                # Keep every full action and every complete observation
                # group. Reuse the ranking, including for partial groups.
                partial = [k for k in rest if chosen[k] != blocks[k]]
                if partial:
                    original = chosen
                    incomplete = {k[0] for k in remaining
                                  if k[1] >= 0 and original.get(k) != blocks[k]}
                    chosen = {k: v for k, v in original.items()
                              if k[1] == -1 or k[0] not in incomplete}
                    for key in partial:
                        chosen[key] = ""
                    left = max_bytes - len(_render(chosen).encode())
                    outline(partial, 128, 4)
                    for key in sorted(partial, key=lambda k: (cost(k), k)):
                        if cost(key) > left:
                            break
                        keep(key)
                    if any(chosen[k] == blocks[k] for k in partial):
                        fill(order)
                    else:
                        chosen = original
        return self._evidence(chosen, max_bytes)
