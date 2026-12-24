"""Reuse one isolated SQLite session index for repeated thread-context queries."""
from collections import defaultdict
from contextlib import AbstractContextManager

from benchmarks.omni_halu.selector import Selector
from benchmarks.thread_context import _size


class ThreadIndex(AbstractContextManager):
    """An immutable, single-owner snapshot. Close and rebuild on edits or deletions."""

    def __init__(self, sessions, dates):
        # Reuse the role-aware ranker and chronology. Encode whole messages in
        # the thread_context JSON format, including session and separator bytes.
        self._ranker = Selector(sessions, dates)
        self._sizes = [[_size(turn) + 1 for turn in row] for row in self._ranker.sessions]
        self._headers = [_size({"date": d, "turns": []}) - 1 for d in dates]

    def close(self):
        if self._ranker is not None:
            self._ranker.close()
            self._ranker = None

    def __exit__(self, *exc):
        self.close()

    def search(self, question, max_bytes=58000):
        """Match build_context, returning a fresh copy of every selected turn."""
        ranker = self._ranker
        if ranker is None:
            raise RuntimeError("index is closed")
        if type(max_bytes) is not int or max_bytes < 2:
            raise ValueError("expected enough bytes for an empty list")
        users, replies, wants_reply = ranker.rank(question)
        selected = defaultdict(set)
        used = 2

        def add(sid, pos, limit):
            nonlocal used
            row = ranker.sessions[sid]
            pair = row[pos]["role"] == "assistant" and pos and row[pos - 1]["role"] == "user"
            indices = (pos - 1, pos) if pair else (pos,)
            seen = selected.get(sid, ())
            fresh = [i for i in indices if i not in seen]
            if not fresh:
                return
            delta = sum(self._sizes[sid][i] for i in fresh)
            if not seen:
                delta += self._headers[sid] + bool(selected)
            if used + delta <= limit:
                selected[sid].update(fresh)
                used += delta

        reserved = int(max_bytes * (.5 if wants_reply else .9))
        for _, sid, pos in users:
            add(sid, pos, reserved)
        for _, sid, pos in replies + users:
            add(sid, pos, max_bytes)
        return [
            {"date": ranker.dates[sid],
             "turns": [ranker.sessions[sid][i].copy() for i in sorted(selected[sid])]}
            for sid in ranker.continuation.order if sid in selected
        ]
