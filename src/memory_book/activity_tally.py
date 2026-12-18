"""Audit first-person reports of one activity across dated chat sessions.

The caller supplies the literal past and base verb phrases. This helper counts
documented active dates. It also totals explicit daily frequencies where
possible. Offsets refer to the original user turn and exclude trailing spaces.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
import re

from .calendar_evidence import local_day
from .calendar_ranges import spans

_NUMBER = "zero one two three four five six seven eight nine ten eleven twelve".split()
_FREQUENCY = re.compile(r"(?:once|twice|(?:[0-9]{1,5}|" + "|".join(_NUMBER) + r") times?)", re.I)
_JOIN = re.compile(r",? +(?:and|but) +(?=i )", re.I)
_SENTENCE = re.compile(r"[^.!?\n]+[.!?]?")
_QUOTED = re.compile(r'"[^"\n]*"|“[^”\n]*”')
_DAY_PART = re.compile(
    r"(?:,? +)(?:(?:before|after|around|at) (?:breakfast|lunch|dinner|dawn|dusk|noon|sunset|sunrise)"
    r"|(?:in the )?(?:morning|afternoon|evening)|at (?:[01]?\d|2[0-3]):[0-5]\d(?: ?[ap]m)?)$"
)
_ATTRIBUTED = re.compile(r"""["“”‘`]|^\s*>|(?<!\w)'(?=\w)""", re.M)


@dataclass(frozen=True)
class Citation:
    session: int
    turn: int
    start: int
    end: int
    event_day: str | None
    times: int | None
    status: str


@dataclass(frozen=True)
class Tally:
    day_count: int | None
    occurrences: int | None
    confirmed_days: tuple[str, ...]
    citations: tuple[Citation, ...]


def _quantity(text):
    if not text:
        return None
    if text in ("once", "twice"):
        return 1 if text == "once" else 2
    n = text.split()[0]
    return int(n) if n.isdigit() else _NUMBER.index(n)


def _phrase(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z]+(?:[ '-][A-Za-z]+)*", value):
        raise ValueError("expected a literal English activity phrase")
    return re.escape(value.casefold())


def _extract(sentence, source_day, positive, negative):
    """Recognize one direct assertion with a single leading or trailing date."""
    if sentence.endswith("?"):
        return None
    text = " ".join(sentence.rstrip(".!").casefold().replace("’", "'").split())
    correction = text.startswith("correction:")
    if correction:
        text = text[len("correction:"):].strip()
    # A time of day can qualify a dated occurrence. A denial restricted
    # to part of a day cannot establish inactivity for that entire day.
    qualified = _DAY_PART.search(text)
    if qualified:
        text = text[:qualified.start()]
    when = []
    for start, end, span in spans(text, source_day):
        # Keep ambiguous weeks or months unresolved. Never turn them
        # into observations on their first day.
        if start >= 3 and text[start-3:start] == "on " and (start == 3 or text[start-4] == " "):
            start -= 3
        when.append((start, end, span.first if span.first == span.last else None))
    event_day = None
    if len(when) == 1:
        first, last, event_day = when[0]
        if first == 0:
            text = text[last:].lstrip(", ")
        elif last == len(text):
            text = text[:first].rstrip(", ")
        else:
            event_day = None
    if len(when) > 1 and not text.startswith("i "):
        text = text[min(when)[1]:].lstrip(", ")
    pos, neg = positive.match(text), negative.match(text)
    if not (pos or neg):
        return None
    suffix = text[(pos or neg).end():].strip()
    if (event_day is None or (qualified and neg)
            or (suffix and (neg or not _FREQUENCY.fullmatch(suffix)))):
        return "unresolved", None, None, None
    if event_day > source_day:
        return None
    qty = 0 if neg else _quantity(suffix)
    if qualified and qty == 0:
        return "unresolved", None, None, None
    scope = qualified.group().strip(", ") if qualified else None
    return ("correction" if correction else "report"), event_day, qty, scope


def _claims(text, masked, source_day, positive, negative):
    for match in _SENTENCE.finditer(masked):
        if text[match.start():match.end()] != match.group():
            continue
        sentence = match.group().strip()
        offset = match.start() + len(match.group()) - len(match.group().lstrip())
        parsed = _extract(sentence, source_day, positive, negative)
        if parsed is None:
            continue
        # Only split repeated, independently dated first-person clauses.
        # Do not turn part of a question or conditional into a report.
        joins = list(_JOIN.finditer(sentence))
        if joins and parsed[0] == "unresolved":
            starts = [0] + [p.end() for p in joins]
            ends = [p.start() for p in joins] + [len(sentence)]
            parts = [(a, b, _extract(sentence[a:b], source_day, positive, negative))
                     for a, b in zip(starts, ends)]
            if all(item and item[0] == "report" for _, _, item in parts):
                for a, b, item in parts:
                    yield offset + a, offset + b, item
                continue
        yield offset, offset + len(sentence), parsed


def tally(history, past, base, *, as_of, since=None):
    """Return observed active days and optional explicit daily-frequency sum.

    Provide one authorized person's dated user/assistant history. Choose
    matching verb phrases, e.g. past='took the ferry', base='take the ferry'.
    The date interval [since, as_of] includes both endpoints. Civil dates
    follow the source timestamp as written. Questions and quoted sentences
    are skipped. With no supported reports both totals remain unknown.
    """
    last = local_day(as_of)
    first = date.min if since is None else local_day(since)
    if first > last:
        raise ValueError("since is later than as_of")
    positive = re.compile("i " + _phrase(past) + r"(?![\w'-])")
    negative = re.compile(r"i (?:did not|didn't) " + _phrase(base) + r"(?![\w'-])")
    groups = defaultdict(list)
    citations = []
    unresolved = False
    for sid, session in enumerate(history):
        source_day = local_day(session["date"])
        if source_day > last:
            continue
        for pos, turn in enumerate(session["turns"]):
            if turn["role"] != "user":
                continue
            text = turn["content"]
            if not isinstance(text, str):
                raise TypeError("user content must be text")
            # Mask paired quotes before sentence splitting. Unbalanced or
            # unsupported quotation forms suppress the entire message.
            masked = _QUOTED.sub(lambda m: "■" * len(m.group()), text)
            if _ATTRIBUTED.search(masked):
                continue
            for start, end, found in _claims(text, masked, source_day, positive, negative):
                kind, day, qty, scope = found
                offsets = (sid, pos, start, end)
                if day is None:
                    unresolved = True
                    citations.append(Citation(*offsets, None, None, kind))
                elif first <= day <= last:
                    groups[day].append((source_day, kind, qty, offsets, scope))

    days = []
    amount = 0
    exact = True
    for event_day, records in sorted(groups.items()):
        # Only a correction from a later source day can supersede an earlier
        # assertion. Within one day we do not infer chronology from list order.
        cutoff = max((d for d, kind, _, _, _ in records if kind == "correction"), default=date.min)
        active = {q for d, _, q, _, _ in records if d >= cutoff}
        negative_conflict = 0 in active and len(active) > 1
        quantities = active - {None}
        scopes = {scope for d, _, _, _, scope in records if d >= cutoff}
        # Two reports for different parts of one day may overlap. The day
        # is still supported, but an occurrence total requires review.
        amount_conflict = len(quantities) > 1 or len(scopes) > 1
        stamp = event_day.isoformat()
        for d, kind, qty, offsets, _ in records:
            status = ("superseded" if d < cutoff else
                      "conflict" if negative_conflict or amount_conflict else kind)
            citations.append(Citation(*offsets, stamp, qty, status))
        if negative_conflict:
            unresolved = True
        elif 0 not in active:
            days.append(stamp)
            if len(quantities) == 1 and not amount_conflict:
                amount += next(iter(quantities))
            else:
                exact = False
    complete = bool(groups) and not unresolved
    return Tally(len(days) if complete else None, amount if complete and exact else None,
                 tuple(days), tuple(sorted(citations, key=lambda c: (c.session, c.turn, c.start))))
