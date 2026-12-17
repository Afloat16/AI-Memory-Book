"""One disposable store per benchmark item. Never bind it to a user archive."""

from __future__ import annotations

import re

from memory_book import __version__
from memory_book.ordered_notes import OrderedNotes

_ERASE = re.compile(
    r"(?:^|[.!?])\s*(?:(?!(?:if|unless|never|do not)\b)[\w -]{1,40},\s+)?"
    r"(?:please\s+)?(?:forget|delete|remove|erase)\s+"
    r"(?:my|that|this|the|all|everything|what)\b",
    re.IGNORECASE,
)


_MARKUP = re.compile(r'["“”<>\n\r`]|(?:^| )\'')


class NoteMemory:
    """Bench'd interface. Only role and content reach the memory index."""

    name = "ai-memory-book"
    version = __version__ + "+notes.2"

    def __init__(self):
        self._notes = None

    @property
    def book(self):
        return self._notes.book if self._notes else None

    def setup(self):
        self.reset()

    def teardown(self):
        if self._notes:
            self._notes.close()
            self._notes = None

    def reset(self):
        self.teardown()
        self._notes = OrderedNotes()

    def ingest(self, turns):
        for turn in turns:
            if turn["role"] != "user":
                continue
            body = turn["content"]
            if _ERASE.search(body) and not _MARKUP.search(body):
                self.reset()
            elif body.strip():
                self._notes.remember(body)

    def recall(self, query):
        return self._notes.recall(query)
