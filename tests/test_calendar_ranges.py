from calendar import monthrange
from datetime import date, datetime, timedelta
import unittest

from memory_book.calendar_evidence import annotate
from memory_book.calendar_ranges import Window, references


def chat(text, day="2024-03-01"):
    return {"date": day, "turns": [{"role": "user", "content": text}]}


def extract(text, day="2024-03-01"):
    return [row.window for row in references([chat(text, day)])]


class CalendarRanges(unittest.TestCase):
    def test_four_session_order_differs_from_report_order(self):
        history = [chat("I left yesterday.", "2024-03-03"),
                   chat("I checked in last month.", "2024-03-05"),
                   chat("I landed on March 1, 2024.", "2024-03-06"),
                   chat("A correction on 2024-03-02.", "2024-03-07")]
        a, b, c, d = [row.window for row in references(history)]
        self.assertEqual(b.relation(c), "before")
        self.assertEqual(c.relation(a), "before")
        self.assertEqual(a.relation(d), "same_day")
        self.assertEqual(a.distance_to(b), (-30, -2))
        self.assertEqual(b.distance_to(a), (2, 30))
        self.assertEqual(len(annotate(history, "2024-03-07")), 1)

    def test_overlapping_evidence_keeps_uncertainty(self):
        a, b, c = extract("last month, this week, and yesterday")
        self.assertEqual(a.relation(b), "overlap")
        self.assertEqual(b.relation(a), "overlap")
        self.assertEqual(c.relation(b), "overlap")
        self.assertEqual(a.relation(a), "overlap")
        self.assertEqual(c.distance_to(a), (-28, 0))

    def test_cross_language_and_source_offsets(self):
        content = "🪴 2024年2月29日，昨天。February 29, 2024, 2024-02-29 and yesterday."
        archive = [chat("unrelated"), chat(content, "2024-03-01T00:05:00+12:00")]
        archive[1]["turns"].insert(0, {"role": "assistant", "content": "明天"})
        rows = references(archive)
        self.assertEqual([content[r.start:r.end] for r in rows],
                         ["2024年2月29日", "昨天", "February 29, 2024", "2024-02-29", "yesterday"])
        self.assertEqual({(r.session, r.turn) for r in rows}, {(1, 1)})
        self.assertEqual(len({r.window for r in rows}), 1)
        self.assertEqual(rows[0].window.first, date(2024, 2, 29))

    def test_months_hold_across_full_gregorian_cycle(self):
        for year in range(1800, 2200):
            for month in range(1, 13):
                first = date(year, month, 1)
                last = date(year, month, monthrange(year, month)[1])
                prior, current, upcoming = extract("last month, this month, next month", first.isoformat())
                self.assertEqual(current, Window(first, last))
                self.assertEqual(prior.last, first - timedelta(days=1))
                self.assertEqual(upcoming.first, last + timedelta(days=1))

    def test_calendar_week_and_year_boundaries(self):
        history = "last week, THIS week, next week, last year, this year, next year"
        words = "上周，本周，下周，去年，今年，明年"
        for shift in range(7):
            d = date(2021, 1, 1) + timedelta(days=shift)
            result = extract(history, d.isoformat())
            self.assertEqual(result, extract(words, d.isoformat()))
            prev, now, later, before, year, future = result
            self.assertEqual(now.first.weekday(), 0)
            self.assertEqual(now.last.weekday(), 6)
            self.assertLessEqual(now.first, d)
            self.assertGreaterEqual(now.last, d)
            self.assertEqual(prev.distance_to(later), (8, 20))
            self.assertEqual((before.last, year.last, future.first),
                             (date(2020, 12, 31), date(2021, 12, 31), date(2022, 1, 1)))

    def test_no_month_fallback_on_invalid_date(self):
        text = ("2023-02-29 2024-13 2024-02- 2024-02-30 2024-01-2 February 30, 2024 "
                "2023年2月29日 2024年4月31号 2024年5月2 0000-03 last week of April 上周三 周日")
        self.assertEqual(extract(text), [])
        self.assertEqual(extract("last year, last week, last month, 前天", "0001-01-01"), [])
        self.assertEqual(extract("next year, next week, next month, 后天", "9999-12-31"), [])

    def test_incomplete_month_and_day(self):
        results = extract("2024-02, 2024年2月, 上个月, February 2024, 2024年2月1号")
        self.assertEqual(len(results), 5)
        self.assertEqual(len(set(results[:-1])), 1)
        self.assertEqual(results[-1].relation(results[0]), "overlap")
        self.assertEqual(results[-1].first, date(2024, 2, 1))

    def test_bad_bounds_and_quota(self):
        archive = [chat("this month today"), chat("tomorrow")]
        self.assertEqual(references(archive, limit=1), references(archive)[:1])
        self.assertEqual(references(archive, limit=0), [])
        for limit in (False, -1, 1.5):
            with self.assertRaises(ValueError):
                references(archive, limit=limit)
        with self.assertRaises(ValueError):
            Window(date.max, date.min)
        with self.assertRaises(TypeError):
            Window(datetime.now(), date.max)
        with self.assertRaises(ValueError):
            references([chat("last week", "unknown")])

    def test_comparison_bounds_by_enumeration(self):
        start = date(2024, 2, 25)
        offsets = [(i, j) for i in range(7) for j in range(i, 7)]
        for a, b in offsets:
            for c, d in offsets:
                x = Window(start + timedelta(days=a), start + timedelta(days=b))
                y = Window(start + timedelta(days=c), start + timedelta(days=d))
                deltas = [j-i for i in range(a, b+1) for j in range(c, d+1)]
                self.assertEqual(x.distance_to(y), (min(deltas), max(deltas)))
                self.assertEqual(x.relation(y) == "before", all(z > 0 for z in deltas))
                self.assertEqual(x.relation(y) == "after", all(z < 0 for z in deltas))
                self.assertEqual(x.relation(y) == "same_day", set(deltas) == {0})
