"""Count people explicitly named in a speaker's reports of a shared activity.

The caller supplies an authorized transcript with a stable speaker field on
each user turn and a small, explicit directory of name variants. Nothing
here performs access control or infers an identity from a display name.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
import re
from unicodedata import normalize

from memory_book.calendar_evidence import local_day
from memory_book.calendar_ranges import spans

_SENTENCE = re.compile(r"[^.!?\n]+[.!?]?")
_QUOTED = re.compile(r'"[^"\n]*"|“[^”\n]*”')
_UNSAFE = re.compile(r"""["“”‘`]|^\s*>|(?<!\w)'(?=\w)""", re.M)
_SEP = re.compile(r",? +and +| *, *| +& +")
_SKIP = frozenset(("i", "me", "you", "us", "him", "her", "them", "we", "myself"))


@dataclass(frozen=True)
class Source:
    session: int
    turn: int
    start: int
    end: int
    person: str | None
    day: str | None
    status: str


@dataclass(frozen=True)
class Companions:
    people: tuple[str, ...]
    person_days: tuple[tuple[str, str], ...]
    citations: tuple[Source, ...]
    certain: bool

    @property
    def count(self) -> int | None:
        return len(self.people) if self.certain else None


def _clean(text):
    return " ".join(normalize("NFC", text).casefold().replace("’", "'").split())


def _directory(aliases):
    ids = {}
    for name, person in aliases.items():
        if not isinstance(person, str) or not person.strip() or not isinstance(name, str):
            raise ValueError("expected text names and person IDs")
        key = _clean(name)
        if (not key or key in _SKIP or _SEP.search(key) or not any(c.isalpha() for c in key)
                or any(c.isnumeric() for c in key) or re.search(r"\b(?:or|and)\b|&", key)
                or any(ch in key for ch in ".?!,\n") or ids.setdefault(key, person) != person):
            raise ValueError("ambiguous or invalid name")
    if not ids:
        raise ValueError("expected a nonempty name directory")
    return ids


def _strip_date(text, anchor):
    points = spans(text, anchor)
    if len(points) == 1:
        start, end, interval = points[0]
        day = interval.first if interval.first == interval.last else None
        if start >= 3 and text[start-3:start] == "on " and (start == 3 or text[start-4] == " "):
            start -= 3
        if start == 0:
            return text[end:].lstrip(", "), day
        if end == len(text):
            return text[:start].rstrip(", "), day
    return text, None


def _literal(phrase):
    if not isinstance(phrase, str) or not re.fullmatch(r"[a-zA-Z]+(?:[ '-][a-zA-Z]+)*", phrase):
        raise ValueError("expected literal English action phrases")
    result = _clean(phrase)
    if re.search(r"\b(?:not|never|no|if|or|maybe|might|would|could|should)\b|n't\b", result):
        raise ValueError("expected affirmative action phrases")
    return result


def _actions(past, base, equivalents, introductions):
    if isinstance(equivalents, str) or isinstance(introductions, str):
        raise ValueError("use sequences of phrase pairs and introductions")
    verbs = set()
    for pair in ((past, base), *equivalents):
        if not isinstance(pair, (tuple, list)) or len(pair) != 2:
            raise ValueError("expected a (past, base) pair")
        verbs.add(tuple(map(_literal, pair)))
    return verbs, set(map(_literal, introductions))


def _candidates(line, verbs, introductions):
    """Return every literal parse. Never disambiguate by taking the first one."""
    for past, base in verbs:
        for action, negative in ((past, False), ("did not " + base, True), ("didn't " + base, True)):
            prefix = "i " + action + " with "
            if line.startswith(prefix):
                yield line[len(prefix):], negative
            suffix = " and i " + action
            if line.endswith(suffix):
                yield line[:-len(suffix)].rstrip(","), negative
            joined = " and we " + action
            if line.startswith("i ") and line.endswith(joined):
                head = line[:-len(joined)].rstrip(",")
                matched = False
                for phrase in introductions:
                    beginning = "i " + phrase + " "
                    if head.startswith(beginning):
                        matched = True
                        yield head[len(beginning):], negative
                if not matched:
                    # "We" alone does not say who participated. Suppress
                    # a partial numeric answer, even alongside valid reports.
                    yield "", False


def _assertions(body, anchor, verbs, introductions):
    masked = _QUOTED.sub(lambda m: " " * len(m.group()), body)
    if _UNSAFE.search(masked):
        return
    for m in _SENTENCE.finditer(masked):
        if m.group().endswith("?") or m.group() != body[m.start():m.end()]:
            continue
        original = m.group().strip()
        start = m.start() + len(m.group()) - len(m.group().lstrip())
        line = _clean(original.rstrip(".!"))
        correction = line.startswith("correction:")
        if correction:
            line = line[len("correction:"):].strip()
        line, day = _strip_date(line, anchor)
        if day is not None and day > anchor:
            continue
        parses = set(_candidates(line, verbs, introductions))
        if not parses:
            continue
        phrase, negative = parses.pop() if len(parses) == 1 else ("", False)
        yield (start, start + len(original)), day, phrase, negative, correction


def companions(history, speaker, past, base, aliases, *, as_of, since=None,
               equivalents=(), introductions=()):
    """Identify named companions on confirmed dates within inclusive bounds.

    Use literal English action phrases, e.g. 'played chess' and 'play chess'.
    Supply additional equivalent (past, base) pairs via equivalents.
    For "I met Jo and we played chess" pass introductions=("met",).
    The caller must ensure each introduction asserts co-presence and
    that "we" refers to the named party. No verb forms are guessed.
    aliases maps each surface name to a stable contact ID. Entries need
    date and turns. Turns require role, speaker and content. No answer is
    inferred from an assistant message, another speaker or an anonymous
    turn. Review citations and unsupported language before relying on counts.
    """
    ids = _directory(aliases)
    if not isinstance(speaker, str) or not speaker.strip():
        raise ValueError("expected an explicit speaker ID")
    verbs, introductions = _actions(past, base, equivalents, introductions)
    first = date.min if since is None else local_day(since)
    last = local_day(as_of)
    if first > last:
        raise ValueError("inverted date interval")
    records = defaultdict(list)
    citations = []
    incomplete = False
    for i, session in enumerate(history):
        anchor = local_day(session["date"])
        if anchor > last:
            continue
        for j, turn in enumerate(session["turns"]):
            if turn["role"] != "user" or turn.get("speaker") != speaker:
                continue
            assertions = _assertions(turn["content"], anchor, verbs, introductions)
            for offsets, day, phrase, neg, fix in assertions:
                if day is not None and not first <= day <= last:
                    continue
                names = _SEP.split(phrase)
                people = {ids.get(n) for n in names}
                pos = (i, j, *offsets)
                # A group denial need not deny each individual's attendance.
                if day is None or None in people or speaker in people or (neg and len(names) > 1):
                    incomplete = True
                    citations.append(Source(*pos, None, day.isoformat() if day else None, "unresolved"))
                    continue
                for person in people:
                    records[day.isoformat(), person].append((anchor, neg, fix, pos))

    verified = []
    for key, entries in sorted(records.items()):
        day, person = key
        cutoff = max((d for d, _, fix, _ in entries if fix), default=date.min)
        active = {n for d, n, _, _ in entries if d >= cutoff}
        if len(active) > 1:
            incomplete = True
        elif active == {False}:
            verified.append(key)
        for d, neg, fix, pos in entries:
            status = ("superseded" if d < cutoff else "conflict" if len(active) > 1
                      else "denied" if neg else "confirmed")
            citations.append(Source(*pos, person, day, status))
    citations.sort(key=lambda x: (x.session, x.turn, x.start, x.person or ""))
    return Companions(tuple(sorted({person for _, person in verified})),
                      tuple(verified), tuple(citations), bool(verified) and not incomplete)
