"""Stable preference for exact calendar cues in a current candidate list."""

import calendar
import re
from datetime import date

_YEAR = re.compile(r"\b(?:19|20)\d{2}\b")
_MONTH = {
    label.casefold(): number
    for month in (calendar.month_name, calendar.month_abbr)
    for number, label in enumerate(month)
    if number
}


def prefer_calendar(texts, questions, rankings):
    dates = []
    for text in texts:
        match = re.search(r"^Timestamp: (\d{4}-\d\d-\d\d)", text, re.MULTILINE)
        try:
            dates.append(date.fromisoformat(match[1]) if match else None)
        except ValueError:
            dates.append(None)
    result = []
    for question, ranking in zip(questions, rankings, strict=True):
        years = {int(year) for year in _YEAR.findall(question)}
        months = {
            _MONTH[token]
            for token in re.findall(r"[a-z]+", question.casefold())
            if token in _MONTH
        }
        # Dates in ranges or ambiguous yearless expressions need more context.
        if len(years) != 1 or len(months) > 1:
            result.append(ranking)
            continue

        def miss(index, years=years, months=months):
            day = dates[index]
            return (
                day is None
                or day.year not in years
                or (bool(months) and day.month not in months)
            )

        result.append(sorted(ranking, key=miss))
    return result
