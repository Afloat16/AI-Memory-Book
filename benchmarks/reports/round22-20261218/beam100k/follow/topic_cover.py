"""Whole-turn retrieval with cross-topic coverage and a separate reply reserve."""

from collections import defaultdict
from datetime import datetime, timezone
import re

from benchmarks.session_retrieval import SessionMemory, timestamp
from benchmarks.thread_context import _size, _turns


_OVERVIEW = re.compile(
    r"\b(?:summari[sz]\w*|summary|summaries|recap|synthesi[sz]\w*|overview|"
    r"key (?:takeaways|points|ideas)|highlights|main (?:points|topics|themes))\b",
    re.IGNORECASE,
)
_PAST_REPLY = re.compile(
    r"\b(?:you (?:said|advised|suggested|recommended|explained|proposed|provided|"
    r"gave|taught|shared)|your (?:earlier |prior |previous )?(?:advice|solution|answer|"
    r"suggestion\w*|recommendation\w*|response|explanation)|did you (?:say|recommend|"
    r"advise|suggest|give|mention|provide|describe|explain|propose))\b",
    re.IGNORECASE,
)


def _features(index, question):
    # Each term contributes at most once per turn, regardless of repetition.
    matches = defaultdict(dict)
    for entry in index.features(question)["terms"]:
        token = entry["token"]
        expr = 'body:"' + token.replace('"', '""') + '"'
        for (row,) in index.book.db.execute(
            "SELECT rowid FROM lexical_messages WHERE lexical_messages MATCH ?", (expr,)
        ):
            exchange, pos, _ = index.message_keys[row]
            matches[exchange, pos][token] = entry["idf"]
    return matches


def _priority(items):
    """Favor independent topics, and then additional occurrences on distinct dates."""
    covered, dates = set(), set()
    pending = list(items)
    while pending:
        def gain(item):
            score, sid, pos, _, keywords, cost = item
            new = sum(w for t, w in keywords.items() if t not in covered)
            novelty = 0.2 if sid not in dates else 0
            utility = score * (1 + novelty) + 0.8 * new
            # Allow long, strong evidence while preferring shorter equivalents.
            return (utility / (1 + cost / 4000) ** 0.45, -sid, -pos)
        idx = max(range(len(pending)), key=lambda i: gain(pending[i]))
        _, sid, pos, lead, keywords, _ = pending.pop(idx)
        accepted = yield sid, pos, lead
        if accepted:
            dates.add(sid)
            covered.update(keywords)


class EvidenceIndex:
    """Own one immutable, caller-authorized history. Dispose with close()."""

    def __init__(self, sessions, dates):
        if len(dates) != len(sessions) or not all(isinstance(x, str) for x in dates):
            raise ValueError("expected one date per session")
        self.sessions = [_turns(s) for s in sessions]
        self.dates = list(dates)
        self.positions = []
        self.sizes = {}
        exchanges, keys = [], []
        for sid, messages in enumerate(self.sessions):
            for pos, turn in enumerate(messages):
                if not turn["content"].strip():
                    continue
                self.sizes[sid, pos] = 1 + _size(turn)
                if turn["role"] == "user" or not self.positions or self.positions[-1][0][0] != sid:
                    exchanges.append([])
                    self.positions.append([])
                    keys.append(dates[sid])
                exchanges[-1].append(turn)
                self.positions[-1].append((sid, pos))
        self.exchanges = exchanges
        self.index = SessionMemory(exchanges, keys) if exchanges else None
        self.closed = False

    def close(self):
        if self.index is not None:
            self.index.close()
            self.index = None
        self.sessions.clear()
        self.exchanges.clear()
        self.closed = True

    def search(self, question, max_bytes=58000):
        if self.closed:
            raise RuntimeError("history is closed")
        if not isinstance(question, str) or not question.strip():
            raise ValueError("expected a question")
        if type(max_bytes) is not int or max_bytes < 2:
            raise ValueError("max_bytes must fit []")
        if self.index is None:
            return []
        matches = _features(self.index, question)
        prior = {i: 3 / rank for rank, i in enumerate(self.index.native(question), 1)}
        overview = bool(_OVERVIEW.search(question))
        quote = bool(_PAST_REPLY.search(question))
        users, replies = [], []
        for i, turns in enumerate(self.exchanges):
            root = matches[i, 0]
            root_sum = sum(root.values())
            peak = max(sum(matches[i, p].values()) for p in range(len(turns)))
            for j, turn in enumerate(turns):
                sid, pos = self.positions[i][j]
                lead = self.positions[i][0][1] if turns[0]["role"] == "user" else pos
                here = matches[i, j]
                if turn["role"] == "user":
                    score = root_sum + 0.25 * peak + prior.get(i, 0)
                    users.append((score, sid, pos, pos, root, self.sizes[sid, pos]))
                else:
                    # Treat shared terminology and the question that elicited a reply
                    # as evidence against incidental mentions in long responses.
                    shared = sum(w for t, w in here.items() if t in root)
                    score = sum(here.values()) + prior.get(i, 0)
                    if lead != pos:
                        score += 1.15 * root_sum + 0.4 * shared
                    replies.append((score, sid, pos, lead, {**root, **here}, self.sizes[sid, pos]))
        selected = defaultdict(set)
        used = 2

        def admit(sid, pos, lead, budget):
            nonlocal used
            fresh = {lead, pos}.difference(selected.get(sid, set()))
            if not fresh:
                return True
            extra = sum(self.sizes[sid, p] for p in fresh)
            if sid not in selected:
                extra += _size({"date": self.dates[sid], "turns": []}) - 1 + int(bool(selected))
            if used + extra > budget:
                return False
            selected[sid].update(fresh)
            used += extra
            return True

        def fill(items, bound):
            gen = _priority(items)
            decision = None
            while used + 32 < bound:
                try:
                    sid, pos, lead = gen.send(decision)
                except StopIteration:
                    break
                decision = admit(sid, pos, lead, bound)

        # A retrospective needs the answer side of exchanges. A question
        # about a personal fact usually benefits more from many dated statements.
        reserve = 0.30 if overview else (0.45 if quote else 0.90)
        fill(users, int(reserve * max_bytes))
        fill(replies, max_bytes)
        fill(users, max_bytes)

        def chronology(sid):
            d = datetime.fromisoformat(timestamp(self.dates[sid], sid))
            return (d if d.tzinfo is not None else d.replace(tzinfo=timezone.utc)), sid

        result = [
            {"date": self.dates[sid], "turns": [self.sessions[sid][p] for p in sorted(selected[sid])]}
            for sid in sorted(selected, key=chronology)
        ]
        if _size(result) != used or used > max_bytes:
            raise RuntimeError("inconsistent context size")
        return result


def build_context(question, sessions, dates, max_bytes=58000):
    index = EvidenceIndex(sessions, dates)
    try:
        return index.search(question, max_bytes)
    finally:
        index.close()
