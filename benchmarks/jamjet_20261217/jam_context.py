"""Build dated evidence from public interfaces, without labels or session IDs.

Caller supplies one authorized history, already reduced to original messages.
Use ensure_ascii=False, separators=(',', ':') to reproduce the byte bound.
"""
import json
import re
from collections import defaultdict
from datetime import datetime, timezone

from benchmarks.session_retrieval import SessionMemory, timestamp
from memory_book.text import terms

_ASSISTANT = re.compile(
    r"\b(?:you|your|assistant|reply|suggest(?:ed|ions?)?|"
    r"recommend(?:ed|ations?)?|advice|advised|suggesting)\b", re.I
)


def _size(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())


def _related(memory, question):
    """Use each term's rarity in the authorized archive and local turn order."""
    scores = defaultdict(float)
    for item in memory.features(question)["terms"]:
        phrase = 'body:"' + item["token"].replace('"', '""') + '"'
        cursor = memory.book.db.execute(
            "SELECT rowid FROM lexical_messages WHERE lexical_messages MATCH ?", (phrase,)
        )
        for (rowid,) in cursor:
            session, position, role = memory.message_keys[rowid]
            scores[session, position] += item["idf"]
    return scores


def _shorten(content, budget, keywords):
    """Return an explicitly marked contiguous excerpt centered near query terms."""
    if budget < 180:
        return ""
    spans = list(re.finditer(r"\w+", content, re.UNICODE))
    hits = [m.start() for m in spans if m.group().casefold() in keywords]
    center = 0
    if hits:
        start = 0
        best = 0
        for end, pos in enumerate(hits):
            while pos - hits[start] > budget // 3:
                start += 1
            if end - start + 1 > best:
                center = (hits[start] + pos) // 2
                best = end - start + 1
    lo, hi = 0, min(len(content), budget)
    result = ""
    while lo <= hi:
        length = (lo + hi) // 2
        a = min(max(0, center - length // 2), len(content) - length)
        b = a + length
        segment = ("[…] " if a else "") + content[a:b] + (" […]" if b < len(content) else "")
        if _size(segment) <= budget:
            result = segment
            lo = length + 1
        else:
            hi = length - 1
    return result


def build_context(question, sessions, dates, max_bytes=58000):
    """Return chronological records, preserving original roles and source dates."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("expected a question")
    if type(max_bytes) is not int or max_bytes < 2:
        raise ValueError("max_bytes must fit an empty JSON list")
    if len(dates) != len(sessions) or not all(isinstance(d, str) for d in dates):
        raise ValueError("expected one source date per session")
    records = []
    for session in sessions:
        turns = []
        for turn in session:
            role, content = turn["role"], turn["content"]
            if role not in ("user", "assistant") or not isinstance(content, str):
                raise ValueError("expected user/assistant messages with text content")
            if content.strip():
                turns.append({"role": role, "content": content})
        records.append(turns)
    if not any(records):
        return []
    memory = SessionMemory(records, dates)
    try:
        native = memory.native(question)
        matches = _related(memory, question)
    finally:
        memory.close()
    # Preserve the historical native top-20 shortlist before using more history.
    ordered = list(dict.fromkeys(native + list(range(len(records)))))
    rank = {sid: i for i, sid in enumerate(ordered)}
    keywords = {s.casefold() for s in terms(question, query=True)}
    users, assistants = [], []
    for sid in ordered:
        for pos, turn in enumerate(records[sid]):
            local = matches.get((sid, pos), 0.0)
            previous = matches.get((sid, pos - 1), 0.0)
            following = matches.get((sid, pos + 1), 0.0)
            key = (sid, pos)
            if turn["role"] == "user":
                users.append((key, local + 0.25 * (previous + following)))
            else:
                assistants.append((key, local + 0.85 * previous + 0.3 * following))

    def priority(pair):
        (sid, pos), relevance = pair
        return (rank[sid] >= 20, -relevance - 6 / (1 + rank[sid]), rank[sid], pos)

    users.sort(key=priority)
    assistants.sort(key=priority)
    selected = defaultdict(dict)
    used = 2

    def add(key, ceiling, clip=False):
        nonlocal used
        sid, pos = key
        if pos in selected.get(sid, {}):
            return
        # Empty array brackets are already included in the enclosing object.
        overhead = 1 if sid in selected else (
            _size({"date": dates[sid], "turns": []}) + int(bool(selected))
        )
        room = ceiling - used - overhead
        if room < 20:
            return
        turn = records[sid][pos]
        cost = _size(turn)
        if cost > room:
            if not clip:
                return
            body_room = room - _size({"role": turn["role"], "content": ""}) + 2
            body = _shorten(turn["content"], body_room, keywords)
            if not body:
                return
            turn = {"role": turn["role"], "content": body}
            cost = _size(turn)
        if cost <= room:
            selected[sid][pos] = turn
            used += overhead + cost

    # Reserve space for full assistant replies. Give the strongest user
    # evidence from each shortlisted session a chance before filling it.
    wants_reply = bool(_ASSISTANT.search(question))
    user_limit = int(max_bytes * (0.50 if wants_reply else 0.72))
    leaders = {}
    for key, _ in users:
        leaders.setdefault(key[0], key)
    for sid in ordered[:20]:
        if sid in leaders:
            add(leaders[sid], user_limit, clip=(rank[sid] == 0))
    for key, _ in users:
        if rank[key[0]] < 20:
            add(key, user_limit)
    for index, (key, value) in enumerate(assistants):
        sid, pos = key
        if rank[sid] < 20 and (value > 0 or rank[sid] < 2):
            if pos and records[sid][pos - 1]["role"] == "user":
                add((sid, pos - 1), max_bytes)
            add(key, max_bytes, clip=(index == 0 and wants_reply))
    for key, _ in users + assistants:
        add(key, max_bytes)
    if used == 2 or max_bytes - used > 256:
        for key, _ in sorted(users + assistants, key=priority):
            add(key, max_bytes, clip=True)
            if max_bytes - used < 180:
                break
    def chronological(item):
        sid = item[0]
        value = datetime.fromisoformat(timestamp(dates[sid], sid))
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value, sid

    result = [
        {"date": dates[sid], "turns": [turns[i] for i in sorted(turns)]}
        for sid, turns in sorted(selected.items(), key=chronological)
    ]
    if _size(result) > max_bytes:
        raise RuntimeError("context byte budget exceeded")
    return result
