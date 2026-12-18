"""Select complete messages from long support threads, preserving prior user statements."""

from collections import defaultdict
from datetime import datetime, timezone
import json

from benchmarks.session_retrieval import SessionMemory, timestamp
from benchmarks.thread_context import _scores, _turns


def _size(obj):
    return len(json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode())


def _selection(question, sessions, dates, max_bytes=58000):
    """Rank exchanges across sessions, then return intact dated messages in chronological order.

    A distinct index entry per exchange helps when very few long sessions
    each cover many topics. Almost all space is available to the user's own
    statements. Assistant replies compete for residual space. A reply and
    its prompting user message must fit together if there is such a prompt.
    """
    if not isinstance(question, str) or not question.strip():
        raise ValueError("expected a question")
    if len(sessions) != len(dates) or not all(isinstance(d, str) for d in dates):
        raise ValueError("one date per session is required")
    if type(max_bytes) is not int or max_bytes < 2:
        raise ValueError("max_bytes must fit []")
    sessions = [_turns(s) for s in sessions]
    exchanges, pointers, keys = [], [], []
    for sid, messages in enumerate(sessions):
        for pos, turn in enumerate(messages):
            if not turn["content"].strip():
                continue
            if turn["role"] == "user" or not pointers or pointers[-1][0][0] != sid:
                exchanges.append([])
                pointers.append([])
                keys.append(dates[sid])
            exchanges[-1].append(turn)
            pointers[-1].append((sid, pos))
    if not exchanges:
        return [], {}, [], [], []
    index = SessionMemory(exchanges, keys)
    try:
        weight = _scores(index, question)
        native = {i: 3 / rank for rank, i in enumerate(index.native(question), 1)}
    finally:
        index.close()

    users, replies = [], []
    for i, turns in enumerate(exchanges):
        root = weight.get((i, 0), 0)
        peak = max(weight.get((i, p), 0) for p in range(len(turns)))
        for j, turn in enumerate(turns):
            sid, pos = pointers[i][j]
            bonus = native.get(i, 0)
            if turn["role"] == "user":
                users.append((-(root + 0.25 * peak + bonus), sid, pos))
            else:
                pair = turns[0]["role"] == "user"
                score = weight.get((i, j), 0) + (0.7 * root if pair else 0) + bonus
                lead = pointers[i][0][1] if pair else pos
                replies.append((-score, sid, pos, lead))
    selected = defaultdict(set)
    used = 2

    def add(sid, positions, bound):
        nonlocal used
        fresh = set(positions).difference(selected.get(sid, set()))
        if not fresh:
            return
        added = sum(1 + _size(sessions[sid][pos]) for pos in fresh)
        if sid not in selected:
            added += _size({"date": dates[sid], "turns": []}) - 1 + int(bool(selected))
        if used + added <= bound:
            selected[sid].update(fresh)
            used += added

    for _, sid, pos in sorted(users):
        add(sid, [pos], max_bytes * 9 // 10 if selected else max_bytes)
    for _, sid, pos, lead in sorted(replies):
        add(sid, [lead, pos], max_bytes)
    for _, sid, pos in sorted(users):
        add(sid, [pos], max_bytes)

    def key(i):
        d = datetime.fromisoformat(timestamp(dates[i], i))
        return (d if d.tzinfo is not None else d.replace(tzinfo=timezone.utc)), i

    order = sorted(range(len(sessions)), key=key)
    return sessions, selected, order, sorted(users), sorted(replies)


def build_context(question, sessions, dates, max_bytes=58000):
    """Original complete-turn format retained for existing integrations."""
    sessions, selected, order, _, _ = _selection(question, sessions, dates, max_bytes)
    result = [
        {"date": dates[i], "turns": [sessions[i][p] for p in sorted(selected[i])]}
        for i in order if i in selected
    ]
    if _size(result) > max_bytes:
        raise RuntimeError("inconsistent context size")
    return result
