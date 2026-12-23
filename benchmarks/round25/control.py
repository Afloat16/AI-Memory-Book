"""Rebuild previous retrieval results in isolated worker processes."""
from unittest.mock import patch

from benchmarks.omni_beam import archive, paired
from benchmarks.round24.dated import DatedIndex
from .inputs import compact


class Reuse:
    """Only valid within a single call to historical() for one frozen archive."""
    def __init__(self):
        self.memory = None
        self.original = paired.SessionMemory

    def __call__(self, sessions, dates):
        if self.memory is None:
            self.memory = self.original(sessions, dates)
        return self

    def __getattr__(self, name):
        return getattr(self.memory, name)

    def close(self):
        pass


def historical(track, sessions, dates, questions):
    if track == "halu":
        index = DatedIndex(sessions, dates)
        return ["\n".join(index.search(q)) for q in questions]
    wrapper = Reuse()
    try:
        with patch.object(paired, "SessionMemory", wrapper):
            return ["\n".join(compact(b) for b in archive.build_context(q, sessions, dates))
                    for q in questions]
    finally:
        if wrapper.memory is not None:
            wrapper.memory.close()
