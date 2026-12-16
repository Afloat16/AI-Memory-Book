"""Conservative title matching for an already authorized list of source headings.

Give this index the first part of each document, in a stable order. Keep one
index per principal and rebuild on insert, delete, edit or permission change.
It makes no access decisions and never inspects a path, identifier or answer.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from itertools import pairwise

_WORD = re.compile(r"[^\W_]+")
_STOP = frozenset(
    [
        "a",
        "an",
        "and",
        "as",
        "at",
        "between",
        "by",
        "for",
        "from",
        "in",
        "of",
        "on",
        "or",
        "the",
        "to",
        "under",
        "with",
    ]
)


def _tokens(text: str) -> list[str]:
    return _WORD.findall(unicodedata.normalize("NFC", text.casefold()))


@dataclass(frozen=True)
class TitleMatch:
    """The caller's zero-based ordinal and counts, without source contents."""

    index: int
    terms: int
    pairs: int
    reason: str


class HeadingIndex:
    """Rerank a fallback only on strong literal evidence in source introductions.

    Index at most 4,096 characters per source. Short or ambiguous titles retain
    the caller's fallback. Query titles over 1,024 characters are ignored.
    """

    def __init__(self, headings: Iterable[str]):
        if isinstance(headings, str):
            raise TypeError("expected a sequence of source headings")
        self._terms = {}
        self._pairs = {}
        self._size = 0
        for idx, heading in enumerate(headings):
            if not isinstance(heading, str):
                raise TypeError("expected heading text")
            words = _tokens(heading[:4096])
            for word in set(words):
                self._terms.setdefault(word, []).append(idx)
            for pair in set(pairwise(words)):
                self._pairs.setdefault(pair, []).append(idx)
            self._size = idx + 1

    def prefer(self, title: str, fallback: int) -> TitleMatch:
        """Prefer a unique title match, preserving an existing scoped fallback."""
        if type(fallback) is not int or not 0 <= fallback < self._size:
            raise ValueError("fallback must refer to an indexed source")
        if not isinstance(title, str):
            raise TypeError("expected title text")
        if len(title) > 1024:
            return TitleMatch(fallback, 0, 0, "over_limit")
        words = _tokens(title)
        distinct = set(words) - _STOP
        pairs = set(pairwise(words))
        counts = Counter(i for word in distinct for i in self._terms.get(word, ()))
        links = Counter(i for pair in pairs for i in self._pairs.get(pair, ()))
        original = TitleMatch(fallback, counts[fallback], links[fallback], "fallback")
        if len(distinct) < 4 or not counts:
            return original
        best = max(counts, key=lambda i: (counts[i], links[i]))
        score = (counts[best], links[best])
        if best == fallback or sum((counts[i], links[i]) == score for i in counts) > 1:
            return original
        if counts[best] < 4 or counts[best] * 4 < len(distinct) * 3 or links[best] < 2:
            return original
        # A better partial match must not lose a requested document number.
        for term in distinct:
            if term.isdecimal() and best not in self._terms.get(term, ()):
                return original
        if counts[best] >= counts[fallback] + 2 and links[best] > links[fallback]:
            return TitleMatch(best, *score, "stronger_heading")
        # Numbered editions may all mention one another in their text. Require
        # the requested number together with a neighbor in the title sequence.
        numbered = {pair for pair in pairs if any(word.isdecimal() for word in pair)}
        if (
            numbered
            and counts[best] >= counts[fallback]
            and links[best] >= links[fallback] + 2
            and any(
                best in self._pairs.get(pair, ())
                and fallback not in self._pairs.get(pair, ())
                for pair in numbered
            )
        ):
            return TitleMatch(best, *score, "numbered_phrase")
        return original
