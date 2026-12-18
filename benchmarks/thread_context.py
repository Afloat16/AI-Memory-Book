"""Select dated, intact turns for a reader from one authorized conversation archive.

Only question, roles, message text and source dates enter retrieval. The budget
measures compact JSON encoded as UTF-8 with ensure_ascii=False. Use select_turns
when the caller also needs original position pairs for downstream citations.
"""

from collections import defaultdict
from datetime import datetime, timezone
import json
import re

from benchmarks.session_retrieval import SessionMemory, timestamp

_REPLY = re.compile(
    r"\b(?:you|your|assistant|reply|response|suggest(?:ed|ions?)?|"
    r"recommend(?:ed|ations?)?|advice|advised|suggesting)\b|你(?:说|提|建|推)|助手",
    re.IGNORECASE,
)


def _size(obj):
    return len(json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode())


def _turns(session):
    result = []
    for item in session:
        role, body = item["role"], item["content"]
        if role not in ("user", "assistant") or not isinstance(body, str):
            raise ValueError("expected user and assistant turns with text content")
        result.append({"role": role, "content": body})
    return result


def _scores(memory, question):
    """Use each query term once per turn, with archive-level rarity."""
    weights = defaultdict(float)
    for feature in memory.features(question)["terms"]:
        expression = 'body:"' + feature["token"].replace('"', '""') + '"'
        for (row,) in memory.book.db.execute(
            "SELECT rowid FROM lexical_messages WHERE lexical_messages MATCH ?", (expression,)
        ):
            sid, pos, _ = memory.message_keys[row]
            weights[sid, pos] += feature["idf"]
    return weights


def _priorities(records, dates, question):
    memory = SessionMemory(records, dates)
    try:
        native = memory.native(question)
        match = _scores(memory, question)
    finally:
        memory.close()
    prior = {sid: 6 / (i + 1) for i, sid in enumerate(native)}
    users, replies = [], []
    for sid, session in enumerate(records):
        # Carry evidence through the user side of the thread even when the
        # intervening assistant reply is long or unrelated to the follow-up.
        positions = [i for i, m in enumerate(session) if m["role"] == "user"]
        peak = max((match.get((sid, i), 0) for i in positions), default=0)
        for j, pos in enumerate(positions):
            neighbors = positions[max(0, j - 1):j] + positions[j + 1:j + 2]
            follow = max((match.get((sid, n), 0) for n in neighbors), default=0)
            adjacent = max(match.get((sid, pos + delta), 0) for delta in (-1, 1))
            score = (match.get((sid, pos), 0) + 0.5 * follow + 0.25 * adjacent
                     + 0.5 * peak + prior.get(sid, 0))
            users.append((-score, sid, pos))
        for pos, item in enumerate(session):
            if item["role"] == "assistant":
                score = (match.get((sid, pos), 0) + 0.85 * match.get((sid, pos - 1), 0)
                         + 0.3 * match.get((sid, pos + 1), 0) + prior.get(sid, 0))
                replies.append((-score, sid, pos))
    return sorted(users), sorted(replies)


def select_turns(question, sessions, dates, max_bytes=58000):
    """Return (session index, original turn index) pairs in reader order.

    Empty messages never count. A message exceeding the available budget is
    skipped in full. The caller must scope and authorize sessions before use.
    """
    if not isinstance(question, str) or not question.strip():
        raise ValueError("expected a question")
    if type(max_bytes) is not int or max_bytes < 2:
        raise ValueError("expected enough bytes for an empty list")
    if len(dates) != len(sessions) or not all(isinstance(d, str) for d in dates):
        raise ValueError("expected one text date per session")
    records = [_turns(session) for session in sessions]
    source = [[i for i, m in enumerate(row) if m["content"].strip()] for row in records]
    compact = [[row[i] for i in idx] for row, idx in zip(records, source)]
    if not any(compact):
        return []
    users, replies = _priorities(compact, dates, question)
    selected = defaultdict(set)
    used = 2

    def add(sid, positions, limit):
        nonlocal used
        present = selected.get(sid, set())
        fresh = [i for i in positions if i not in present]
        if not fresh:
            return
        extra = sum(_size(compact[sid][i]) + 1 for i in fresh)
        if not present:
            extra += _size({"date": dates[sid], "turns": []}) - 1 + int(bool(selected))
        if used + extra <= limit:
            selected[sid].update(fresh)
            used += extra

    # Preserve a broad set of user statements. Assistant-directed questions
    # keep half the space for replies. Admit a reply with its adjacent prompt
    # atomically so a detached piece of advice cannot masquerade as a fact.
    limit = int(max_bytes * (0.5 if _REPLY.search(question) else 0.9))
    for _, sid, pos in users:
        add(sid, (pos,), limit)
    for _, sid, pos in replies:
        pair = pos > 0 and compact[sid][pos - 1]["role"] == "user"
        add(sid, (pos - 1, pos) if pair else (pos,), max_bytes)
    for _, sid, pos in users:
        add(sid, (pos,), max_bytes)

    def chronology(sid):
        parsed = datetime.fromisoformat(timestamp(dates[sid], sid))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed, sid

    return [(sid, source[sid][i]) for sid in sorted(selected, key=chronology)
            for i in sorted(selected[sid])]


def build_context(question, sessions, dates, max_bytes=58000):
    """Return a compact dated history with only source dates, roles and text."""
    indices = select_turns(question, sessions, dates, max_bytes)
    result = []
    previous = None
    for sid, pos in indices:
        if sid != previous:
            result.append({"date": dates[sid], "turns": []})
            previous = sid
        turn = sessions[sid][pos]
        result[-1]["turns"].append({"role": turn["role"], "content": turn["content"]})
    if _size(result) > max_bytes:
        raise RuntimeError("context byte budget exceeded")
    return result
