"""Synthetic regression tests. All names, dates, counts and actions are invented."""

from unittest import TestCase, main
from memory_book.activity_tally import tally


def session(day, *lines):
    return {"date": day, "turns": [dict(role="user", content=line) for line in lines]}


def walk(rows, **options):
    return tally(rows, "walked the dog", "walk the dog", as_of="2028-03-02", **options)


class DayCountTests(TestCase):
    def test_iso_and_spelled_dates_agree(self):
        rows = [session("2028-03-01", "I walked the dog twice on February 29, 2028."),
                session("2028-03-02", "I walked the dog twice on 2028-02-29.")]
        result = walk(rows)
        self.assertEqual((result.day_count, result.occurrences), (1, 2))
        self.assertEqual(len(result.citations), 2)

    def test_partial_month_does_not_claim_a_day(self):
        for phrase in ("last month", "February 2028", "this week"):
            rows = [session("2028-03-02", "I walked the dog twice " + phrase + ".")]
            result = walk(rows)
            self.assertIsNone(result.day_count)
            self.assertIsNone(result.occurrences)

    def test_separate_claims_retain_each_span(self):
        first = "I walked the dog once yesterday"
        second = "I walked the dog twice today."
        text = "  " + first + ", and " + second
        result = walk([session("2028-03-02", text)])
        self.assertEqual((result.day_count, result.occurrences), (2, 3))
        self.assertEqual([text[c.start:c.end] for c in result.citations], [first, second])

    def test_conditionals_questions_and_shared_date_remain_uncertain(self):
        for text in ("What if I walked the dog once yesterday and I walked the dog twice today?",
                     "Suppose I got up and I walked the dog once yesterday.",
                     "I walked the dog once and I walked the dog twice today."):
            result = walk([session("2028-03-02", text)])
            self.assertIsNone(result.occurrences)

    def test_four_sessions_repeat_a_day_and_reuse_a_count(self):
        rows = [
            session("2028-02-28", "I walked the dog twice today."),
            session("2028-02-29", "Yesterday, I walked the dog twice."),
            session("2028-03-01", "I walked the dog twice yesterday."),
            session("2028-03-02", "Today, I walked the dog once!"),
        ]
        result = walk(rows)
        self.assertEqual(result.confirmed_days, ("2028-02-28", "2028-02-29", "2028-03-02"))
        self.assertEqual((result.day_count, result.occurrences), (3, 5))
        self.assertEqual(len(result.citations), 4)

    def test_update_uses_source_day_even_when_sessions_arrive_reversed(self):
        rows = [
            session("2028-03-02", "Correction: I didn't walk the dog two days ago."),
            session("2028-03-01", "I walked the dog once today."),
            session("2028-02-29", "I walked the dog 3 times today."),
        ]
        result = walk(rows)
        self.assertEqual((result.day_count, result.occurrences), (1, 1))
        self.assertEqual([c.status for c in result.citations],
                         ["correction", "report", "superseded"])

    def test_same_day_correction_cannot_win_by_position(self):
        a = session("2028-03-02", "I walked the dog today.")
        b = session("2028-03-02", "Correction: I did not walk the dog today.")
        for rows in ([a, b], [b, a]):
            result = walk(rows)
            self.assertIsNone(result.day_count)
            self.assertIsNone(result.occurrences)
            self.assertTrue(all(c.status == "conflict" for c in result.citations))

    def test_positive_conflict_identifies_the_day_but_leaves_count_open(self):
        rows = [session("2028-03-01", "I walked the dog three times today."),
                session("2028-03-02", "I walked the dog once yesterday.")]
        result = walk(rows)
        self.assertEqual((result.day_count, result.occurrences), (1, None))

    def test_undated_and_multiple_dates_are_unresolved(self):
        for line in ("I walked the dog.", "I walked the dog yesterday and today.",
                     "I walked the dog twice this week.", "I walked the dog on 2028-02-30."):
            with self.subTest(line=line):
                result = walk([session("2028-03-02", line)])
                self.assertEqual((result.day_count, result.occurrences), (None, None))
                self.assertEqual(result.citations[0].status, "unresolved")

    def test_only_direct_user_reports(self):
        row = session("2028-03-02", "Tomorrow I will walk the dog.",
                      "If I walked the dog yesterday, that would help.",
                      'He said "I walked the dog today."',
                      "He said 'Ready. I walked the dog yesterday.'",
                      "Did I walk the dog today?", "I walked the dog tomorrow.",
                      "> I walked the dog today.")
        row["turns"].append(dict(role="assistant", content="I walked the dog once today."))
        result = walk([row])
        self.assertEqual((result.day_count, result.occurrences, result.citations), (None, None, ()))

    def test_negation_differs_from_no_evidence(self):
        empty = walk([])
        self.assertEqual((empty.day_count, empty.occurrences), (None, None))
        negative = walk([session("2028-03-02", "I didn’t walk the dog yesterday.")])
        self.assertEqual((negative.day_count, negative.occurrences), (0, 0))

    def test_source_offsets_and_undercount_guard(self):
        text = "🚲 Okay.   I walked the dog today!\n Yesterday, I walked the dog once."
        result = walk([session("2028-03-02", text)])
        self.assertEqual((result.day_count, result.occurrences), (2, None))
        self.assertEqual([text[c.start:c.end] for c in result.citations],
                         ["I walked the dog today!", "Yesterday, I walked the dog once."])

    def test_written_dates_scope_and_cutoff(self):
        rows = [
            session("2028-02-29T00:01:00+12:00", "I walked the dog twice today."),
            session("2028-03-02", "On 2028-02-28, I walked the dog once."),
            session("2028-03-03", "I walked the dog twice yesterday."),
        ]
        result = walk(rows, since="2028-02-29")
        self.assertEqual((result.day_count, result.occurrences), (1, 2))
        self.assertEqual(result.confirmed_days, ("2028-02-29",))

    def test_different_times_of_day_do_not_imply_a_total(self):
        row = session("2028-03-02", "I walked the dog once today at 09:00.",
                      "I walked the dog once today at 13:00.")
        result = walk([row])
        self.assertEqual((result.day_count, result.occurrences), (1, None))
        self.assertTrue(all(c.status == "conflict" for c in result.citations))

    def test_scoped_denial_is_not_an_inactive_day(self):
        result = walk([session("2028-03-02", "I did not walk the dog yesterday after dusk.")])
        self.assertEqual((result.day_count, result.occurrences), (None, None))

    def test_quoted_period_does_not_leak_into_count_and_offsets_survive(self):
        text = 'Mina said “Fine. I walked the dog once yesterday.”. I walked the dog today!'
        result = walk([session("2028-03-02", text)])
        self.assertEqual(result.confirmed_days, ("2028-03-02",))
        citation, = result.citations
        self.assertEqual(text[citation.start:citation.end], "I walked the dog today!")

    def test_input_errors(self):
        with self.assertRaises(ValueError):
            walk([], since="2028-03-03")
        with self.assertRaises(ValueError):
            tally([], ".*", "run", as_of="2028-03-02")
        with self.assertRaises(ValueError):
            walk([session("invalid", "I walked the dog today.")])
        with self.assertRaises(TypeError):
            walk([session("2028-03-01", None)])


if __name__ == "__main__":
    main()
