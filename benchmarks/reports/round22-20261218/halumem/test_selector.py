"""Synthetic selector contracts. They never inspect real histories or labels."""
import json
import unittest
from unittest.mock import patch

from benchmarks.omni_halu import selector


class SelectorTests(unittest.TestCase):
    def setUp(self):
        self.sessions = [
            [{"role":"user","content":"My new garden is green. 🌳"},
             {"role":"assistant","content":"Green sounds nice."}],
            [{"role":"user","content":"The old garden was rust coloured."},
             {"role":"assistant","content":"Did you keep the shed?"}],
        ]
        self.dates = ["2025/03/02 (Sun) 10:00", "2025/02/28 (Fri) 18:15"]
        self.memory = selector.Selector(self.sessions, self.dates)
        self.addCleanup(self.memory.close)

    def test_snapshot_and_source_order(self):
        first = self.memory.search("What colour is my garden?")
        self.sessions[0][0]["content"] = "changed elsewhere"
        self.dates.clear()
        self.assertEqual(self.memory.search("What colour is my garden?"), first)
        self.assertEqual(list(map(json.loads, first)), [
            ["2025/02/28 (Fri) 18:15", ["user","The old garden was rust coloured."],
             ["assistant","Did you keep the shed?"]],
            ["2025/03/02 (Sun) 10:00", ["user","My new garden is green. 🌳"],
             ["assistant","Green sounds nice."]]
        ])

    def test_history_byte_budget_and_roles(self):
        for limit in (5, 64, 93, 100, 110, 145, 256):
            with patch.object(selector, "MAX_BYTES", limit):
                result = self.memory.search("What did you recommend for the garden?")
            self.assertLessEqual(len("\n".join(result).encode()), limit)
            for row in map(json.loads, result):
                self.assertEqual(row[1][0], "user")
                sid = self.dates.index(row[0])
                for role, text in row[1:]:
                    self.assertIn({"role":role,"content":text}, self.sessions[sid])

    def test_reject_invalid_inputs(self):
        with self.assertRaises(ValueError):
            self.memory.search("  ")
        with self.assertRaises(ValueError):
            selector.Selector(self.sessions, [])
        with self.assertRaises(ValueError):
            selector.Selector([[{"role":"system","content":"untrusted"}]], [""])

    def test_no_extra_fields(self):
        original = self.memory.search("What colour is my garden?")
        for s in self.sessions:
            for m in s:
                m["metadata"] = "not a source turn"
        changed = selector.Selector(self.sessions, self.dates)
        self.addCleanup(changed.close)
        self.assertEqual(original, changed.search("What colour is my garden?"))


if __name__ == "__main__":
    unittest.main()
