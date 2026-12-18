"""Preserve complete paired evidence, then fill source gaps across the conversation."""

from collections import defaultdict

from memory_book.text import excerpt, query_terms
from .paired import _selection, _size


MAX_BYTES = 70000
INITIAL = 58000


def build_context(question, sessions, dates, max_bytes=MAX_BYTES):
    """Return dated groups of [original one-based position, role, text].

    The previous selector makes the initial decisions. Additional context
    always comes from the same authorized conversation. A reply may have a
    bounded contiguous excerpt, labeled separately. Parent user statements
    remain complete. A row never spans session boundaries.
    """
    if type(max_bytes) is not int or max_bytes < 2:
        raise ValueError("max_bytes must fit []")
    rows, selected, order, users, replies = _selection(question, sessions, dates, min(INITIAL, max_bytes))
    if not rows:
        return []
    used = 2
    chosen = defaultdict(dict)
    terms = query_terms(question)

    def add(sid, pos, limit, shorten=0):
        nonlocal used
        if pos in chosen.get(sid, {}):
            return True
        message = rows[sid][pos]
        role, body = message["role"], message["content"]
        if shorten and len(body) > shorten:
            if role != "assistant":
                raise ValueError("cannot clip user evidence")
            body = excerpt(body, question, shorten, prepared_terms=terms)[0]
            role = "assistant_excerpt"
        value = [pos + 1, role, body]
        extra = _size(value) + 1
        if sid not in chosen:
            extra += _size({"date": dates[sid], "turns": []}) - 1 + bool(chosen)
        if used + extra > limit:
            return False
        chosen[sid][pos] = value
        used += extra
        return True

    for sid in order:
        for pos in sorted(selected.get(sid, ())):
            if not add(sid, pos, max_bytes):
                raise RuntimeError("paired history does not fit the compact schema")

    # First consider the nearest earlier and later user statements around
    # high-scoring personal reports. This can recover pronouns and corrections.
    priorities = {(s, p): -score for score, s, p in users}
    original_priority = dict(priorities)
    by_session = defaultdict(list)
    for sid, pos in sorted(priorities):
        by_session[sid].append(pos)
    for sid, points in by_session.items():
        for j, pos in enumerate(points):
            for neighbor in points[max(j - 1, 0):j] + points[j + 1:j + 2]:
                if neighbor in selected.get(sid, ()):
                    priorities[sid, pos] += 0.3 * max(0, original_priority[sid, neighbor])
    interleaved = sorted(priorities, key=lambda k: (-priorities[k], k))
    personal_limit = used + (max_bytes - used) * 3 // 5
    for sid, pos in interleaved:
        if pos not in selected.get(sid, ()):
            add(sid, pos, personal_limit)
    # Include a range of relevant answers, before filling remaining space
    # with additional matches. Always retain the original prompting user.
    expanded = set()
    for diversify in (True, False):
        for score, sid, pos, parent in replies:
            if used > max_bytes - 55:
                break
            if pos in chosen.get(sid, {}) or (diversify and sid in expanded):
                continue
            if parent != pos and parent not in chosen.get(sid, {}):
                continue
            if add(sid, pos, max_bytes, 1100 if diversify else 880):
                expanded.add(sid)
    for sid, pos in interleaved:
        if used > max_bytes - 24:
            break
        add(sid, pos, max_bytes)
    result = [{"date": dates[sid], "turns": [chosen[sid][i] for i in sorted(chosen[sid])]}
              for sid in order if sid in chosen]
    if _size(result) != used or used > max_bytes:
        raise RuntimeError("inconsistent context size")
    return result
