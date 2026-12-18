"""Dense serialization of intact turns for one immutable conversation."""
from datetime import datetime, timezone
import json

from benchmarks.session_retrieval import SessionMemory, timestamp
from benchmarks.thread_context import _scores, _turns, _REPLY


def line(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


MAX_BYTES = 14600


class Selector:
    """One owner, one immutable session snapshot, one thread."""

    def __init__(self, sessions, dates):
        if len(sessions) != len(dates) or not all(isinstance(d, str) for d in dates):
            raise ValueError("one string date per session")
        self.sessions = [[m for m in _turns(row) if m["content"].strip()] for row in sessions]
        self.dates = list(dates)
        self.memory = SessionMemory(self.sessions, self.dates)
        self.encoded = [[line([t["role"], t["content"]]) for t in s] for s in self.sessions]
        self.headers = [line([d])[:-1] for d in dates]
        self.order = []
        for sid, d in enumerate(dates):
            stamp = datetime.fromisoformat(timestamp(d, sid))
            self.order.append((stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc), sid))

    def close(self):
        self.memory.close()

    def rank(self, question):
        if not isinstance(question, str) or not question.strip():
            raise ValueError("empty question")
        native = self.memory.native(question)
        match = _scores(self.memory, question)
        prior = {sid: 6 / (i + 1) for i, sid in enumerate(native)}
        users, replies = [], []
        for sid, turns in enumerate(self.sessions):
            positions = [i for i, m in enumerate(turns) if m["role"] == "user"]
            peak = max((match.get((sid, i), 0) for i in positions), default=0)
            for j, pos in enumerate(positions):
                neighbors = positions[max(0, j - 1):j] + positions[j + 1:j + 2]
                follow = max((match.get((sid, i), 0) for i in neighbors), default=0)
                adjacent = max(match.get((sid, pos + delta), 0) for delta in (-1, 1))
                score = (match.get((sid, pos), 0) + 0.5 * follow + 0.25 * adjacent
                         + 0.5 * peak + prior.get(sid, 0))
                users.append((-score, sid, pos))
            for pos, item in enumerate(turns):
                if item["role"] == "assistant":
                    score = (match.get((sid, pos), 0) + 0.85 * match.get((sid, pos - 1), 0)
                             + 0.3 * match.get((sid, pos + 1), 0) + prior.get(sid, 0))
                    replies.append((-score, sid, pos))
        return sorted(users), sorted(replies), bool(_REPLY.search(question))

    def search(self, question):
        """Return one JSON [date, [role, text], ...] line per selected session."""
        users, replies, wants_reply = self.rank(question)
        chosen, used = {}, 0

        def add(sid, pos, bound):
            nonlocal used
            turns = self.sessions[sid]
            paired = (turns[pos]["role"] == "assistant" and pos and turns[pos - 1]["role"] == "user")
            selected = chosen.get(sid, set())
            wanted = (pos - 1, pos) if paired else (pos,)
            fresh = [i for i in wanted if i not in selected]
            if not fresh:
                return
            extra = sum(len(self.encoded[sid][i].encode()) + 1 for i in fresh)
            if not selected:
                extra += len(self.headers[sid].encode()) + 1 + int(bool(chosen))
            if used + extra <= bound:
                chosen.setdefault(sid, set()).update(fresh)
                used += extra

        for _, sid, pos in users:
            add(sid, pos, int(MAX_BYTES * (0.5 if wants_reply else 0.9)))
        for _, sid, pos in replies + users:
            add(sid, pos, MAX_BYTES)
            if MAX_BYTES - used < 10:
                break
        output = []
        for sid in sorted(chosen, key=self.order.__getitem__):
            rows = [self.encoded[sid][i] for i in sorted(chosen[sid])]
            output.append(self.headers[sid] + "," + ",".join(rows) + "]")
        if len("\n".join(output).encode()) != used or used > MAX_BYTES:
            raise RuntimeError("budget accounting error")
        return output
