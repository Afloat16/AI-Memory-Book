"""Conservative ordering of civil-date evidence from one user's chat history.

Dates describe the text. A dated clause may be a plan, denial or quotation.
The caller identifies which mention, if any, supplies the date of an event.
"""
from __future__ import annotations

from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta
import re

from .calendar_evidence import local_day, mentions

_MONTHS = "january february march april may june july august september october november december".split()
# A malformed day must not quietly turn into a valid month.
_STAMP = re.compile(
    r"(?<![\w+./-])(?P<iso>[0-9]{4}-[0-9]{2}(?:-[0-9]{2})?)(?![\w/-]|\.[0-9])"
    r"|(?<![0-9])(?P<cn>[0-9]{4}年[0-9]{1,2}月(?:[0-9]{1,2}[日号])?)(?![0-9])"
    r"|(?<!\w)(?P<month>" + "|".join(_MONTHS) + r") +(?:(?P<day>[0-9]{1,2}),? +)?"
    r"(?P<year>[0-9]{4})(?![\w/-])"
    r"|(?<!\w)(?P<delta>last|this|next) +(?P<unit>week|month|year)(?!\w| +of\b)"
    r"|(?P<period>[上本这下](?:个?月|周)|去年|今年|明年)(?![一二三四五六七八九十日天0-9]|的第)"
    r"|(?P<relative>前天|昨天|今天|明天|后天)", re.I,
)
_DAY = {"前天": -2, "昨天": -1, "今天": 0, "明天": 1, "后天": 2}
_SHIFT = {"last": -1, "this": 0, "next": 1, "上": -1, "本": 0, "这": 0, "下": 1,
          "去": -1, "今": 0, "明": 1}


@dataclass(frozen=True)
class Window:
    """Closed interval in the speaker's local calendar."""
    first: date
    last: date

    def __post_init__(self):
        if type(self.first) is not date or type(self.last) is not date:
            raise TypeError("expected two civil dates")
        if self.first > self.last:
            raise ValueError("inverted date interval")

    def distance_to(self, other: Window) -> tuple[int, int]:
        """Smallest and largest possible signed days from here to other."""
        return (other.first - self.last).days, (other.last - self.first).days

    def relation(self, other: Window) -> str:
        """Report strict order only when every possible date agrees."""
        low, high = self.distance_to(other)
        if low > 0:
            return "before"
        if high < 0:
            return "after"
        if low == high == 0:
            return "same_day"
        return "overlap"


@dataclass(frozen=True)
class Reference:
    session: int
    turn: int
    start: int
    end: int
    window: Window


def _stamp(year: int, month: int, day: int | None = None) -> Window:
    if day is not None:
        point = date(year, month, day)
        return Window(point, point)
    first = date(year, month, 1)
    return Window(first, first.replace(day=monthrange(year, month)[1]))


def _parse(match, anchor: date) -> Window:
    if match["iso"] or match["cn"]:
        return _stamp(*[int(part) for part in re.findall("[0-9]+", match[0])])
    if match["month"]:
        return _stamp(int(match["year"]), _MONTHS.index(match["month"].lower()) + 1,
                      int(match["day"]) if match["day"] else None)
    if match["relative"]:
        point = anchor + timedelta(days=_DAY[match[0]])
        return Window(point, point)
    if match["period"]:
        shift = _SHIFT[match[0][0]]
        unit = {"月": "month", "周": "week", "年": "year"}[match[0][-1]]
    else:
        shift, unit = _SHIFT[match["delta"].lower()], match["unit"].lower()
    if unit == "week":
        first = anchor + timedelta(days=7 * shift - anchor.weekday())
        return Window(first, first + timedelta(days=6))
    if unit == "year":
        year = anchor.year + shift
        return Window(date(year, 1, 1), date(year, 12, 31))
    year, offset = divmod(anchor.year * 12 + anchor.month - 1 + shift, 12)
    return _stamp(year, offset + 1)


def spans(text: str, anchor: date) -> list[tuple[int, int, Window]]:
    """Return (start, end, window) in source order for a single turn."""
    found = [(m.start, m.end, Window(m.day, m.day)) for m in mentions(text, anchor)]
    for match in _STAMP.finditer(text):
        try:
            window = _parse(match, anchor)
        except (ValueError, OverflowError):
            continue
        found.append((match.start(), match.end(), window))
    return sorted(found, key=lambda item: item[0])


def references(history: list[dict], *, limit: int = 128) -> list[Reference]:
    """Extract user date hints in source order, retaining exact text positions.

    Week boundaries are Monday through Sunday. An incomplete period remains
    a range even when it is mentioned before its last day.
    """
    if type(limit) is not int or limit < 0:
        raise ValueError("expected a nonnegative limit")
    result = []
    for i, session in enumerate(history):
        anchor = local_day(session["date"])
        for j, turn in enumerate(session["turns"]):
            if len(result) == limit:
                return result
            if turn["role"] != "user":
                continue
            text = turn["content"]
            for start, end, window in spans(text, anchor):
                result.append(Reference(i, j, start, end, window))
                if len(result) == limit:
                    return result
    return result
