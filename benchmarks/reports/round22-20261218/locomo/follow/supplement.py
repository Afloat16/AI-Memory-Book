"""Optional dated source additions for speaker-prefixed conversation histories."""

from collections import Counter, defaultdict
import math
import re

from benchmarks.omni_locomo.dialogue import build_dialogue as base_dialogue
from benchmarks.session_retrieval import EXTRA_STOP, timestamp
from memory_book.text import terms

_PERSONAL = re.compile(r"\b(?:I|me|my|mine|we|our|ours|myself|ourselves)\b", re.I)
_PREFERENCE = re.compile(
    r"\b(?:love|enjoy|prefer|practice|hope|want|dislike|avoid|learning|believe|"
    r"interested|plan|favorite|favourite|always|usually|hate|never|dream|value)\w*\b", re.I)
_INFERENCE = re.compile(
    r"\b(?:would|could|likely|probably|might|seem|think|imagine|feel|opinion|"
    r"recommend|enjoy|prefer|interest|support|guess|infer|suggest|agree)\w*\b", re.I)
_GENERIC = frozenset("did does has was have can could would might which seem like likely "
                     "why think will said say tell know example might".split())
_HEADING = "\n\nFurther dated excerpts from the same conversations"


def _words(text, names):
    """Limited prefix matching connects related forms without a model."""
    return frozenset(t[:5] for t in terms(text, query=True)
                     if len(t) > 2 and t not in names and t not in _GENERIC and t not in EXTRA_STOP)


def _visible(history, dates):
    sections = defaultdict(list)
    stamps = set(dates)
    current = None
    for line in history.splitlines():
        if line in stamps:
            current = line
        elif current is not None:
            sections[current].append(line.rstrip())
    return {date: "\n" + "\n".join(body) + "\n" for date, body in sections.items()}


def _candidates(query, sessions, dates, visible):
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
        content = sessions[sid][pos]["content"].rstrip()
        if "\n" + content + "\n" in visible.get(dates[sid], ""):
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
        if score > 0:
            yield (-score, sid, pos)


def supplement(query, sessions, dates, history, extra_bytes=5000):
    """Keep the original compact history as an exact prefix and add whole turns."""
    if type(extra_bytes) is not int or not 0 <= extra_bytes <= 5000:
        raise ValueError("expected an additional budget between 0 and 5000 bytes")
    if len(dates) != len(sessions) or not query.strip():
        raise ValueError("missing date or question")
    if not extra_bytes:
        return history
    visible = _visible(history, dates)
    seen = set()
    selected = defaultdict(set)
    used = len(_HEADING.encode())
    for _, sid, pos in sorted(_candidates(query, sessions, dates, visible)):
        content = sessions[sid][pos]["content"]
        key = dates[sid], content.rstrip()
        if key in seen:
            continue
        positions = selected.get(sid, set())
        charge = 1 + len(content.encode())
        if positions:
            charge += 4 * (1 - int(pos - 1 in positions) - int(pos + 1 in positions))
        else:
            charge += 1 + len(dates[sid].encode())
        if used + charge <= extra_bytes:
            selected[sid].add(pos)
            seen.add(key)
            used += charge
    if not selected:
        return history
    lines = [_HEADING]
    for sid in sorted(selected, key=lambda i: (timestamp(dates[i], i), i)):
        lines.append(dates[sid])
        last = None
        for pos in sorted(selected[sid]):
            if last is not None and pos > last + 1:
                lines.append("…")
            lines.append(sessions[sid][pos]["content"])
            last = pos
    tail = "\n".join(lines)
    if len(tail.encode()) != used or used > extra_bytes:
        raise RuntimeError("source addition exceeded budget")
    return history + tail


def build_dialogue(query, sessions, dates, top_k):
    """Return the original history plus optional support for shared search.

    Use the supplement only when the session limit admits the full archive.
    The caller concatenates the returned blocks with LF, as in shared search.
    """
    original = base_dialogue(query, sessions, dates, top_k)
    if not original or top_k < len(sessions):
        return original
    history = "\n".join(original).strip()
    return [supplement(query, sessions, dates, history)]
