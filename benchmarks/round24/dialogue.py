"""Repeated queries on an immutable, speaker-attributed dialogue archive."""
from collections import defaultdict
from contextlib import AbstractContextManager
import json
import re

from benchmarks.omni_locomo.dialogue import _BROAD, _INFERENCE, _candidates, _expand, _weights
from benchmarks.session_retrieval import SessionMemory, timestamp


class DialogueIndex(AbstractContextManager):
    """One caller-authorized snapshot. Rebuild after any edit or permission change."""

    def __init__(self, sessions, dates):
        if len(dates) != len(sessions) or not all(isinstance(d, str) for d in dates):
            raise ValueError("expected one date per session")
        self.dates = tuple(dates)
        self.order = sorted(range(len(dates)), key=lambda i: (timestamp(dates[i], i), i))
        self.sessions, self.short = [], []
        names = {}
        self._safe_aliases = True
        for turns in sessions:
            row, short = [], []
            for turn in turns:
                text = turn["content"]
                name, sep, body = text.partition(": ")
                if turn["role"] != "user" or not sep or not name.strip():
                    raise ValueError("expected speaker-prefixed user dialogue")
                if "\n" in name or re.search(r"\n\d+:", body):
                    self._safe_aliases = False
                row.append(dict(role="user", content=text))
                alias = names.setdefault(name, len(names))
                short.append(f"{alias}:{body}")
            self.sessions.append(row)
            self.short.append(short)
        self.legend = "Speakers by index (from 0): " + json.dumps(list(names), ensure_ascii=False)
        self.memory = SessionMemory(self.sessions, dates)

    def close(self):
        if self.memory is not None:
            self.memory.close()
            self.memory = None

    def __exit__(self, *exc):
        self.close()

    def _rank(self, query):
        matches = _weights(self.memory, query)
        prior = {sid: 1.5 / (1 + rank) for rank, sid in enumerate(self.memory.native(query))}
        scores = []
        for sid, session in enumerate(self.sessions):
            def nearby(i):
                return matches.get((sid, i), 0.0)
            peak = max((nearby(i) for i in range(len(session))), default=0)
            for pos in range(len(session)):
                weight = (nearby(pos) + .75 * max(nearby(pos - 1), nearby(pos + 1))
                          + .35 * max(nearby(pos - 2), nearby(pos + 2))
                          + .12 * peak + prior.get(sid, 0))
                scores.append((-weight, sid, pos))
        return sorted(scores)

    def _render(self, selected, short):
        result = []
        for sid in self.order:
            if sid not in selected:
                continue
            lines = [self.dates[sid]]
            previous = None
            for pos in sorted(selected[sid]):
                if previous is not None and pos > previous + 1:
                    lines.append("…")
                lines.append(self.short[sid][pos] if short else self.sessions[sid][pos]["content"])
                previous = pos
            result.append("\n".join(lines))
        if short and result:
            result[0] = self.legend + "\n" + result[0]
        return result

    def search(self, query, top_k=2000, max_bytes=45000, *, compact=True):
        """Preserve the original selection. Use saved bytes for additional whole turns."""
        before, after = self.compare(query, top_k, max_bytes)
        return after if compact else before

    def compare(self, query, top_k=2000, max_bytes=45000):
        """Return both renderings for a paired evidence audit."""
        if self.memory is None:
            raise RuntimeError("index is closed")
        if not isinstance(query, str) or not query.strip():
            raise ValueError("missing question")
        if any(type(n) is not int or n < 1 for n in (top_k, max_bytes)):
            raise ValueError("invalid limit")
        if not any(self.sessions):
            return [], []
        selected = defaultdict(set)
        used = 0

        def fill(order, limit, short=False):
            nonlocal used
            for _, sid, pos in order:
                present = selected.get(sid, ())
                if pos in present:
                    continue
                text = self.short[sid][pos] if short else self.sessions[sid][pos]["content"]
                cost = len(text.encode()) + 1
                if not present:
                    if len(selected) >= top_k:
                        continue
                    cost += len(self.dates[sid].encode()) + bool(selected)
                else:
                    cost += 4 * (1 - int(pos - 1 in present) - int(pos + 1 in present))
                if used + cost <= limit:
                    selected[sid].add(pos)
                    used += cost

        ranked = self._rank(query)
        fill(ranked, min(20000, max_bytes))
        if max_bytes > 20000:
            broad = _INFERENCE.search(query) or _BROAD.search(query)
            limit = max_bytes if broad else min(max_bytes, 43800)
            expanded = _expand(ranked, self.sessions, selected)
            fill(expanded, min(limit, 29000 if broad else 35500))
            follow = sorted(_candidates(query, self.sessions, selected))
            fill(follow, limit)
            fill(expanded, limit)
        # Include the legend itself in the cap. Small archives keep full names.
        before = self._render(selected, False)
        short = False
        if selected and self._safe_aliases and max_bytes > 20000:
            size = len("\n".join(self._render(selected, True)).encode())
            if size < used:
                short = True
                used = size
                fill(follow, max_bytes, True)
                fill(expanded, max_bytes, True)
                fill(ranked, max_bytes, True)
        result = self._render(selected, short)
        if len("\n".join(result).encode()) != used or used > max_bytes:
            raise RuntimeError("dialogue byte accounting failed")
        return before, result
