"""Source-local calendar arithmetic for dated chat excerpts.

A mention need not describe a real event. Keep the original text, speaker
and enclosing context for verification. Positions count Unicode code points.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
import re

_WEEK = "monday tuesday wednesday thursday friday saturday sunday".split()
_NUM = "zero one two three four five six seven eight nine ten eleven twelve".split()
_DAYS = {
    "the day before yesterday": -2, "the day after tomorrow": 2,
    "yesterday": -1, "today": 0, "tomorrow": 1,
}
_COUNT = r"(?:(?:[0-9]{1,5}|" + "|".join(_NUM) + r"|a) (?:days?|weeks?))"
_MENTION = re.compile(
    r"(?<![\w+-])(?:" + "|".join(_DAYS)
    + r"|(?:last|next) (?:" + "|".join(_WEEK) + r")"
    + r"|in " + _COUNT + r"|" + _COUNT + r" ago)(?!\w)", re.I,
)
_STAMP = re.compile(
    r"(\d{4})/(\d{2})/(\d{2}) \(([a-zA-Z]{3})\) "
    r"(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d)?(?: UTC)?"
)


def local_day(stamp: str) -> date:
    """Respect the written civil date, including when an offset is present."""
    if not isinstance(stamp, str):
        raise TypeError("expected a source timestamp string")
    match = _STAMP.fullmatch(stamp)
    if match:
        day = date(*map(int, match.groups()[:3]))
        if _WEEK[day.weekday()][:3] != match[4].lower():
            raise ValueError("weekday does not match date")
        return day
    if not re.match(r"^\d{4}-\d\d-\d\d(?:$|[T ])", stamp):
        raise ValueError("unsupported timestamp")
    return datetime.fromisoformat(stamp.removesuffix("Z") + ("+00:00" if stamp.endswith("Z") else "")).date()


@dataclass(frozen=True)
class Mention:
    start: int
    end: int
    day: date


def _offset(phrase, day):
    if phrase in _DAYS:
        return _DAYS[phrase]
    parts = phrase.split()
    if parts[0] in ("last", "next"):
        direction = 1 if parts[0] == "next" else -1
        distance = direction * (_WEEK.index(parts[1]) - day.weekday())
        return direction * (distance % 7 or 7)
    future = parts[0] == "in"
    count, unit = parts[1:] if future else parts[:2]
    if count in _NUM:
        number = _NUM.index(count)
    else:
        number = 1 if count == "a" else int(count)
    return (1 if future else -1) * number * (7 if unit.startswith("week") else 1)


def mentions(text: str, source_day: date) -> list[Mention]:
    """Return hypotheses for common English relative dates, in source order.

    Last/next weekdays mean the strictly previous/following occurrence.
    Ignore dates outside the calendar. No attempt to interpret quotation,
    tense, negation, frequency or truth is made here.
    """
    if type(source_day) is not date or not isinstance(text, str):
        raise TypeError("expected text and a civil date")
    result = []
    for match in _MENTION.finditer(text):
        try:
            day = source_day + timedelta(days=_offset(match[0].lower(), source_day))
        except OverflowError:
            continue
        result.append(Mention(match.start(), match.end(), day))
    return result


def annotate(history: list[dict], as_of: str, *, limit: int = 128) -> list:
    """Return [session, turn, start, end, ISO day, days before as_of] hints.

    Indices are zero-based in the supplied excerpt. Only user statements
    receive hints. Invalid timestamps cannot silently acquire a default date.
    """
    if type(limit) is not int or limit < 0:
        raise ValueError("expected a nonnegative limit")
    today = local_day(as_of)
    hints = []
    for i, session in enumerate(history):
        source = local_day(session["date"])
        for j, turn in enumerate(session["turns"]):
            if turn["role"] != "user":
                continue
            for point in mentions(turn["content"], source):
                if len(hints) >= limit:
                    return hints
                hints.append([i, j, point.start, point.end, point.day.isoformat(), (today - point.day).days])
    return hints
