"""Synthetic source/budget contracts for the bounded boundary candidate."""

import unittest

import boundary_candidate as candidate
from memory_book.token_budget import TokenCounter


class BoundaryContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.counter = TokenCounter("cl100k_base")
        clauses = [
            "The service retains audit logs for inspection of ordinary business operations.",
            "The recipient shall keep records and protect confidential information.",
            "合同原文包含中文与 emoji 🧾，返回内容必须保持原始字符。",
            "The parties may terminate this agreement upon thirty days of written notice; obligations survive termination.",
        ]
        cls.text = "\n\n".join(clauses * 160)
        cls.index = candidate.source_index(cls.text, cls.counter)

    def test_zero_shift_is_original_packer(self):
        for question in ("What records must be retained?", "When does the agreement terminate?"):
            for budget in (1, 100, 500, 4096):
                with self.subTest(question=question, budget=budget):
                    expected = candidate.previous._windows(self.text, self.index[:2], question, 5, budget, self.counter)
                    actual = candidate.windows(self.text, self.index, question, 5, budget, self.counter, mode="sentence", max_shift=0)
                    self.assertEqual(expected, actual)

    def test_original_disjoint_spans_and_joined_budget(self):
        for mode in ("paragraph", "sentence"):
            for shift in (32, 64, 128):
                for k, budget in ((0, 4096), (5, 0), (1, 1), (5, 27), (5, 4096)):
                    with self.subTest(mode=mode, shift=shift, k=k, budget=budget):
                        spans = candidate.windows(self.text, self.index, "What audit records are retained?", k, budget, self.counter, mode=mode, max_shift=shift)
                        self.assertLessEqual(len(spans), k)
                        self.assertTrue(all(type(a) is int and type(b) is int and 0 <= a < b <= len(self.text) for a, b in spans))
                        ordered = sorted(spans)
                        self.assertTrue(all(b <= c for (_, b), (c, _) in zip(ordered, ordered[1:])))
                        self.assertLessEqual(self.counter.count("\n\n".join(self.text[a:b] for a, b in spans)), budget)

    def test_bounded_shift_keeps_anchor_and_uses_boundaries(self):
        start = candidate.aligned_start(100, 180, 0, 400, 160, (0, 80, 165, 240, 320, 400), 32)
        self.assertEqual(start, 80)
        self.assertLessEqual(abs(start - 100), 32)
        self.assertLessEqual(start, 180)
        self.assertLess(180, start + 160)
        self.assertEqual(candidate.aligned_start(100, 180, 100, 260, 160, (0, 80, 240, 400), 128), 100)

    def test_query_order_independence(self):
        def run(question):
            return candidate.windows(self.text, self.index, question, 5, 4096, self.counter, mode="sentence", max_shift=64)
        first = run("Which records are retained for audit?")
        run("When may either party terminate?")
        self.assertEqual(first, run("Which records are retained for audit?"))

    def test_empty_short_and_invalid_policies(self):
        for text in ("", " \n", "Exact source 🧾."):
            index = candidate.source_index(text, self.counter)
            spans = candidate.windows(text, index, "source", 5, 4096, self.counter, mode="paragraph", max_shift=32)
            self.assertEqual(spans, [(0, len(text))] if text.strip() else [])
        with self.assertRaises(ValueError):
            candidate.windows(self.text, self.index, "source", 5, 4096, self.counter, mode="unknown", max_shift=64)
        with self.assertRaises(ValueError):
            candidate.windows(self.text, self.index, "source", 5, 4096, self.counter, mode="sentence", max_shift=999)


if __name__ == "__main__":
    unittest.main(verbosity=2)
