"""Generated fixtures for BEAM session boundaries. No live data access."""
from unittest import TestCase
from .beam_data import dated_sessions


class SessionTests(TestCase):
    def test_prefix_repeated_dates_and_returns(self):
        turns = [dict(time_anchor=d, content=str(i))
                 for i, d in enumerate([None, None, "A", "A", "", "B", None, "A"])]
        groups = list(dated_sessions(turns))
        self.assertEqual([len(g) for g in groups], [5, 2, 1])
        self.assertEqual([msg for g in groups for msg in g], turns)

    def test_no_fabricated_dates(self):
        self.assertEqual(list(dated_sessions([])), [])
        with self.assertRaises(ValueError):
            list(dated_sessions([{"time_anchor": None}]))
