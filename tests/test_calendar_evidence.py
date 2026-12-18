"""Fresh synthetic dates, independent of benchmark examples."""
from datetime import date, timedelta
import unittest

from memory_book.calendar_evidence import annotate, local_day, mentions


class CalendarEvidence(unittest.TestCase):
    def test_local_date_is_not_utc(self):
        self.assertEqual(local_day("2024-01-01T00:30:00+14:00"), date(2024, 1, 1))
        self.assertEqual(local_day("2024-02-29T23:45:00Z"), date(2024, 2, 29))
        self.assertEqual(local_day("2024/02/29 (Thu) 23:45 UTC"), date(2024, 2, 29))

    def test_invalid(self):
        for value in ("2024/02/29 (Fri) 23:45", "2023-02-29", "2020/01/01",
                      "2024/02/29 (Thu) 24:00", "last Friday", "2030-11"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                local_day(value)
        with self.assertRaises(TypeError):
            local_day(None)
        with self.assertRaises(TypeError):
            mentions("yesterday", "2024-01-01")

    def test_forward_backward_and_leap(self):
        ref = date(2024, 3, 1)
        text = "🌱 YESTERDAY, two weeks ago, in 9 days, the day before yesterday."
        found = mentions(text, ref)
        self.assertEqual([text[m.start:m.end] for m in found],
                         ["YESTERDAY", "two weeks ago", "in 9 days", "the day before yesterday"])
        self.assertEqual([m.day.isoformat() for m in found],
                         ["2024-02-29", "2024-02-16", "2024-03-10", "2024-02-28"])

    def test_weekday_across_centuries(self):
        weekdays = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
        for year in range(1800, 2200):
            ref = date(year, 3, 1)
            for j, day in enumerate(weekdays):
                for sign, step in (("last", -1), ("next", 1)):
                    candidates = [ref + timedelta(days=step*n) for n in range(1, 8)]
                    expected, = [d for d in candidates if d.weekday() == j]
                    actual, = mentions(f"{sign} {day}", ref)
                    self.assertEqual(actual.day, expected)

    def test_recency_is_relative_to_speaker(self):
        turns = [{"role": "user", "content": "🚂 yesterday"},
                 {"role": "assistant", "content": "yesterday"}]
        archive = [{"date": d, "turns": turns} for d in ("2023-12-31", "2024-01-03")]
        rows = annotate(archive, "2024-01-01")
        self.assertEqual(rows, [[0, 0, 2, 11, "2023-12-30", 2], [1, 0, 2, 11, "2024-01-02", -1]])
        self.assertEqual(annotate(archive, "2024-01-01", limit=1), rows[:1])
        self.assertEqual(annotate(archive, "2024-01-01", limit=0), [])
        with self.assertRaises(ValueError):
            annotate(archive, "2024-01-01", limit=False)

    def test_overflow_and_unsupported(self):
        self.assertFalse(mentions("yesterday", date.min))
        self.assertFalse(mentions("tomorrow", date.max))
        self.assertFalse(mentions("last month, last year, 300000 days ago, todays", date.today()))
        self.assertFalse(mentions("yesterdays, -3 weeks ago", date(2020, 2, 1)))
