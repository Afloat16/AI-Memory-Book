"""Chronological, intact turns for speaker-prefixed conversation stores."""

from collections import Counter, defaultdict
import math
import re

from benchmarks.session_retrieval import EXTRA_STOP, SessionMemory, timestamp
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


_PERSONAL = re.compile(r"\b(?:I|me|my|mine|we|our|ours|myself|ourselves)\b", re.I)
_PREFERENCE = re.compile(
    r"\b(?:love|enjoy|prefer|practice|hope|want|dislike|avoid|learning|believe|"
    r"interested|plan|favorite|favourite|always|usually|hate|never|dream|value)\w*\b", re.I)
_INFERENCE = re.compile(
    r"\b(?:would|could|likely|probably|might|seem|think|imagine|feel|opinion|"
    r"recommend|enjoy|prefer|interest|support|guess|infer|suggest|agree)\w*\b", re.I)
_GENERIC = frozenset("did does has was have can could would might which seem like likely "
                     "why think will said say tell know example might".split())
def _words(text, names):
    """Limited prefix matching connects related forms without a model."""
    return frozenset(t[:5] for t in terms(text, query=True)
                     if len(t) > 2 and t not in names and t not in _GENERIC and t not in EXTRA_STOP)


def _candidates(query, sessions, selected):
    keys = {}
    for sid, turns in enumerate(sessions):
        for pos, turn in enumerate(turns):
            name, sep, body = turn["content"].partition(": ")
            if turn["role"] != "user" or not sep or not name.strip():
                raise ValueError("expected attributed user dialogue")
            keys[sid, pos] = (name.strip().casefold(), body)
    speakers = {name for name, _ in keys.values()}
    names = {t for name in speakers for t in terms(name)}
    targets = {name for name in speakers
               if re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", query.casefold())}
    infer = bool(_INFERENCE.search(query))
    # Separate the intent to infer a preference from concrete topic clues.
    focused = _PREFERENCE.sub(" ", _INFERENCE.sub(" ", query))
    clues = _words(focused, names) or _words(query, names)
    tokens = {k: _words(body, names) for k, (_, body) in keys.items()}
    df = Counter(t for words in tokens.values() for t in words)
    rarity = {t: math.log((len(keys) + 1) / n) for t, n in df.items()}
    direct = {k: sum(rarity[t] for t in sorted(words & clues)) for k, words in tokens.items()}

    # Expand only from high-overlap utterances and their local exchanges.
    # Count an associated word at most once per source utterance.
    links, linked = Counter(), set()
    for _, sid, pos in sorted((-s, *k) for k, s in direct.items() if s > 0)[:16]:
        for j in (pos - 1, pos, pos + 1):
            key = sid, j
            if key not in linked and key in tokens and (j == pos or not targets or keys[key][0] in targets):
                linked.add(key)
                links.update(tokens[key] - clues)
    associations = {t: rarity[t] * min(c, 3) / math.sqrt(df[t])
                    for t, c in links.items() if 1 < df[t] <= max(3, len(keys) * 0.1)}

    for (sid, pos), (speaker, body) in keys.items():
        if pos in selected.get(sid, ()):
            continue
        nearby = max((weight * direct.get((sid, pos + offset), 0.0)
                      for offset, weight in ((-2, .35), (-1, .8), (1, .7), (2, .35))), default=0.0)
        topical = sum(associations.get(t, 0) for t in sorted(tokens[sid, pos]))
        score = direct[sid, pos] + nearby + min(4.0, topical)
        addressed = not targets or speaker in targets
        own = bool(_PERSONAL.search(body))
        direct_question = body.rstrip().endswith(("?", "？"))
        if addressed:
            score += (1.25 if targets else 0) + (1.25 if own else 0)
            if own and infer:
                score += 2.0 + 1.5 * bool(_PREFERENCE.search(body))
        elif infer:
            score *= 0.5
        if direct_question and not own:
            score *= 0.6
        # Include informative fragments that refer back to a separate session.
        if addressed and own and _REPORT.search(body):
            score += 0.45
        if addressed and "[image: " in body:
            score += 0.35
        if score > 0:
            yield (-score, sid, pos)


_REPORT = re.compile(r"\b(?:went|got|had|made|played|visited|started|used|did|read|saw|took|met|bought|had|tried|attended|finished|learned|worked|joined|found|gave)\b", re.I)
_BROAD = re.compile(
    r"\b(?:both|each|together|similar\w*|different|common|share\w*|activities|name all|how many|"
    r"which [a-z]+s|what (?:types|kinds|things|[a-z]+s) |ways|examples|several|list|interests|hobbies)\b", re.I,
)


def build_dialogue(query, sessions, dates, top_k, max_bytes=45000):
    """Return complete speaker-prefixed turns within a shared history budget.

    Anchor lexical matches, then recover linked exchanges and the speakers'
    own reports. Ellipses mark omissions within a dated session.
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
            if pos in present:
                continue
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
        broad = _INFERENCE.search(query) or _BROAD.search(query)
        # Give broad questions space to connect personal facts across dates.
        limit = max_bytes if broad else min(max_bytes, 43800)
        expanded = _expand(ranked, sessions, selected)
        fill(expanded, min(limit, 29000 if broad else 35500))
        if used < limit:
            follow = sorted(_candidates(query, sessions, selected))
            fill(follow, limit)
            fill(expanded, limit)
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
