"""Scoped recall for a small glossary of named facts.

Each session must contain one user-authored note. The leading word is its
canonical name. Additional labels supplied by the caller are trusted only
when present in the original note. This API does not infer authorization.
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from .store import MemoryBook

_WORD = re.compile(r"[^\W_]+")
_SYMBOL = re.compile(r"\b[^\W_]+(?:[.-][^\W_]+)+\b")
_INACTIVE = re.compile(
    r"\b(?:not decided|undecided|replaced by|superseded by|retired|archived|"
    r"debating|considering whether|was evaluating|under discussion)\b",
    re.IGNORECASE,
)


def _words(text: str) -> tuple[str, ...]:
    return tuple(_WORD.findall(text.casefold()))


def _close(a: str, b: str) -> bool:
    """One insertion, deletion or adjacent swap. No substitutions or digits."""
    if len(a) > len(b):
        a, b = b, a
    if len(a) < 4 or len(b) - len(a) > 1 or not (a.isalpha() and b.isalpha()):
        return False
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    if len(a) < len(b):
        return a[i:] == b[i + 1:]
    return i + 1 < len(a) and a[i:i + 2] == b[i:i + 2][::-1] and a[i + 2:] == b[i + 2:]


def _matches(phrase: tuple[str, ...], query: tuple[str, ...]):
    size = len(phrase)
    if size == 1:
        key = phrase[0]
        for i, token in enumerate(query):
            if token == key:
                yield i, i + 1, True
            elif _close(key, token):
                yield i, i + 1, False
        return
    # Reject a second differing word before attempting spelling correction.
    # Keep the position because repeated words and overlaps matter.
    for i in range(len(query) - size + 1):
        different = None
        for j, key in enumerate(phrase):
            if key != query[i + j]:
                if different is not None:
                    break
                different = j
        else:
            if different is None:
                yield i, i + size, True
            elif _close(phrase[different], query[i + different]):
                yield i, i + size, False


def _aliases(text: str, labels: Sequence[str]):
    tokens = _words(text)
    if isinstance(labels, str) or not isinstance(labels, Sequence):
        raise TypeError("expected a sequence of labels")
    for label in labels:
        if not isinstance(label, str):
            raise TypeError("expected text labels")
        key = _words(label)
        if key and any(tokens[i:i + len(key)] == key for i in range(len(tokens) - len(key) + 1)):
            yield key, True
    for symbol in _SYMBOL.findall(text):
        yield _words(symbol), False
    head = _words(text.split(None, 1)[0])
    if head:
        yield head, False


def recall(
    book: MemoryBook,
    query: str,
    *,
    project: str,
    task_id: str | None = None,
    labels: Mapping[tuple[str, str], Sequence[str]] | None = None,
    limit: int = 10,
) -> dict:
    """Look up complete names in one project, optionally narrowed to a task.

    Caller must authorize this project and scope. Only the original session
    text is returned. Limit controls results, not memory or input size.
    """
    if not isinstance(project, str) or not project.strip() or project != project.strip():
        raise ValueError("a project is required")
    if task_id is not None and (not isinstance(task_id, str) or not task_id.strip()):
        raise ValueError("a nonempty task identifier is required")
    if type(limit) is not int or limit < 0:
        raise ValueError("expected a nonnegative limit")
    if not isinstance(query, str) or "\x00" in query:
        raise ValueError("invalid question")
    words = _words(query)
    if not words or not limit:
        return {"results": []}
    # Compete per token position, allowing independent subjects to coexist.
    matches = {}
    texts = {}
    for session in book.export(project=project):
        if session["project"] != project:
            raise ValueError("inconsistent project")
        if task_id is not None and session["task_id"] != task_id:
            continue
        messages = session["messages"]
        if len(messages) != 1 or messages[0]["role"] != "user":
            continue
        text = messages[0]["content"]
        if not text.strip() or _INACTIVE.search(text):
            continue
        sid = session["session_id"]
        texts[sid] = text
        hints = () if labels is None else labels.get((project, sid), ())
        for key, alias in _aliases(text, hints):
            for start, stop, exact in _matches(key, words):
                rank = (exact, stop - start, alias)
                for pos in range(start, stop):
                    if pos not in matches or rank > matches[pos][0]:
                        matches[pos] = (rank, {sid})
                    elif rank == matches[pos][0]:
                        matches[pos][1].add(sid)
    # Each position contributes 2 for an exact hit or 1 for a near match.
    scores = {}
    for rank, winners in matches.values():
        for sid in winners:
            scores[sid] = scores.get(sid, 0) + (2 if rank[0] else 1)
    return {"results": [
        {"text": texts[sid], "score": scores[sid] / (2 * len(words)),
         "source_refs": [{"project": project, "session_id": sid}]}
        for sid in sorted(scores, key=lambda sid: (-scores[sid], sid))[:limit]
    ]}
