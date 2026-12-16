"""Authored checks, with no release text or downloaded data."""

import unittest

from calendar_rank import prefer_calendar


class CalendarTests(unittest.TestCase):
    def setUp(self):
        self.items = [
            "Timestamp: 2017-05-10 11:20:23",
            "Type: image\nTimestamp: 2018-06-10 12:21:13+00:00",
            "Timestamp: 2018-05-14 11:20:20",
            "Timestamp: 2018-02-31",
            "No time",
        ]
        self.row = [0, 1, 2, 3, 4]

    def reorder(self, text):
        return prefer_calendar(self.items, [text], [self.row])[0]

    def test_year(self):
        self.assertEqual(self.reorder("Who visited in 2018?"), [1, 2, 0, 3, 4])

    def test_year_and_month(self):
        self.assertEqual(self.reorder("What changed in May 2018?"), [2, 0, 1, 3, 4])

    def test_ambiguous_cues_are_unchanged(self):
        for query in ("last year", "2017 to 2018", "May and June 2018"):
            self.assertEqual(self.reorder(query), self.row)

    def test_no_new_candidates_or_input_mutation(self):
        inputs = [[0, 2, 4]]
        self.assertEqual(prefer_calendar(self.items, ["2018"], inputs), [[2, 0, 4]])
        self.assertEqual(inputs, [[0, 2, 4]])
