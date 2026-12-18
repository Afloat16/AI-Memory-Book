"""Synthetic coverage and source-coordinate invariants."""
from unittest import TestCase
from .evaluate_sources import annotations, positions


class SourceAuditTests(TestCase):
    def test_discards_response_fields_and_duplicate_ids(self):
        probes = repr({"test": [
            {"answer": "synthetic", "rubric": ["ignored"],
             "source_chat_ids": {"old": [0, 1], "new": [1, 2]}},
            {"ideal_response": "synthetic"},
        ]})
        self.assertEqual(list(annotations(probes)), [("test", {0, 1, 2}), ("test", set())])

    def test_rejects_string_ids_without_guessing(self):
        with self.assertRaises(ValueError):
            list(annotations(repr({"test": [{"source_chat_ids": ["1"]}]})))

    def test_boundaries_and_opaque_labels(self):
        def raw(ids, days):
            return {"plan-1": [{"turns": [[dict(id=i, time_anchor=d) for i, d in zip(ids, days)]]}]}

        chat = [raw([50, 99, 23, 86], [None, "A", "A", "B"]), raw([19], ["B"])]
        self.assertEqual(positions(chat), {(0, 0): 50, (0, 1): 99, (0, 2): 23,
                                           (1, 0): 86, (2, 0): 19})
