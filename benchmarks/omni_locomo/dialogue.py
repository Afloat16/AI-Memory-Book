"""Chronological, intact turns for speaker-prefixed conversation stores."""

from collections import Counter, defaultdict
import math

from benchmarks.session_retrieval import SessionMemory, timestamp
from memory_book.text import terms


def _weights(memory, query):
    """Reweight Porter matches by frequency across turns in the whole archive."""
    weights = defaultdict(float)
    for feature in memory.features(query)["terms"]:
        expression = 'body:"' + feature["token"].replace('"', '""') + '"'
        hits = [row for row, in memory.book.db.execute(
            "SELECT rowid FROM lexical_messages WHERE lexical_messages MATCH ?", (expression,)
        )]
        idf = math.log((len(memory.message_keys) + 1) / (len(hits) + 0.5))
        for row in hits:
            sid, pos, _ = memory.message_keys[row]
            weights[sid, pos] += idf
    return weights


def _rank(query, sessions, dates):
    memory = SessionMemory(sessions, dates)
    try:
        user = _weights(memory, query)
        prior = {sid: 1.5 / (1 + rank) for rank, sid in enumerate(memory.native(query))}
    finally:
        memory.close()
    scores = []
    for sid, session in enumerate(sessions):
        def nearby(index):
            return user.get((sid, index), 0.0)
        peak = max((nearby(i) for i in range(len(session))), default=0)
        for pos in range(len(session)):
            close = max(nearby(pos - 1), nearby(pos + 1))
            farther = max(nearby(pos - 2), nearby(pos + 2))
            weight = (nearby(pos) + 0.75 * close + 0.35 * farther
                      + 0.12 * peak + prior.get(sid, 0))
            scores.append((-weight, sid, pos))
    return sorted(scores)


def _expand(ranked, sessions, selected):
    """Link repeated topics across sessions and keep question/answer pairs."""
    names = {}
    bodies = {}
    vocabulary = {}
    freq = Counter()
    for _, sid, pos in ranked:
        key = (sid, pos)
        message = sessions[sid][pos]["content"]
        name, _, body = message.partition(": ")
        names[key] = name
        bodies[key] = body
        words = frozenset(t for t in terms(body, query=True) if len(t) >= 3)
        vocabulary[key] = words
        freq.update(words)

    # Center the expansion on a small set of strong turns. Clip very frequent
    # terms and highlight concepts recurring in multiple independent turns.
    n = len(ranked)
    anchors = Counter()
    for _, sid, pos in ranked[:24]:
        anchors.update(vocabulary[sid, pos])
    weights = {
        t: min(3, count) * math.log((n + 1) / freq[t]) / 4
        for t, count in anchors.items() if 1 < freq[t] <= max(2, n // 10)
    }
    extended = []
    for score, sid, pos in ranked:
        if pos in selected.get(sid, ()):
            continue
        key = sid, pos
        association = sum(weights.get(t, 0.0) for t in sorted(vocabulary[key]))
        pair = 0
        for adj in (pos - 1, pos + 1):
            if adj in selected.get(sid, ()) and names[key] != names[sid, adj]:
                first = bodies[sid, min(pos, adj)].rstrip()
                pair = max(pair, 2.5 if first.endswith(("?", "？")) else 0.45)
        extended.append((score - pair - min(5.0, association), sid, pos))
    return sorted(extended)


def build_dialogue(query, sessions, dates, top_k, max_bytes=45000):
    """Return complete speaker-prefixed turns within a shared history budget.

    The first pass anchors up to 20,000 bytes. The second uses residual space
    for linked exchanges. Ellipses mark omissions within a dated session.
    """
    if len(sessions) != len(dates) or not query.strip():
        raise ValueError("missing date or query")
    if type(top_k) is not int or top_k < 1 or type(max_bytes) is not int or max_bytes < 1:
        raise ValueError("expected a positive limit")
    if any(m["role"] != "user" for session in sessions for m in session):
        raise ValueError("shared conversations require speaker-prefixed user turns")
    if not any(sessions):
        return []
    selected = defaultdict(set)
    used = 0

    def fill(order, limit):
        nonlocal used
        for _, sid, pos in order:
            present = selected.get(sid, set())
            cost = len(sessions[sid][pos]["content"].encode()) + 1
            if not present:
                if len(selected) >= top_k:
                    continue
                cost += len(dates[sid].encode()) + int(bool(selected))
            else:
                # Each omitted region needs one ellipsis plus LF. Closing
                # a region later recovers four bytes.
                cost += 4 * (1 - int(pos - 1 in present) - int(pos + 1 in present))
            if used + cost <= limit:
                selected[sid].add(pos)
                used += cost

    ranked = _rank(query, sessions, dates)
    fill(ranked, min(20000, max_bytes))
    if max_bytes > 20000:
        fill(_expand(ranked, sessions, selected), max_bytes)
    result = []
    for sid in sorted(selected, key=lambda i: (timestamp(dates[i], i), i)):
        lines = [dates[sid]]
        previous = None
        for pos in sorted(selected[sid]):
            if previous is not None and pos > previous + 1:
                lines.append("…")
            lines.append(sessions[sid][pos]["content"])
            previous = pos
        result.append("\n".join(lines))
    if len("\n".join(result).encode()) != used or used > max_bytes:
        raise RuntimeError("dialogue byte accounting failed")
    return result
