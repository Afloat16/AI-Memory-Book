"""Generated dialogue fixtures for the dated history selector."""

from collections import Counter
import json
from unittest import TestCase

from benchmarks.omni_halu.continuation import Continuation
from benchmarks.omni_halu.selector import Selector


def message(text, role="user"):
    return {"role": role, "content": text}


def pairs(lines):
    return [tuple(item) for value in lines for item in json.loads(value)[1:]]


class Changes(TestCase):
    def test_indirect_update_via_user_anchor(self):
        sessions = [
            [message("The project codename is glacier. We leave on Monday.")],
            [message("Glacier has moved to Thursday.")],
            [message("I bought flour.")],
        ]
        dates = ["2025-01-01", "2025-01-05", "2025-01-06"]
        index = Continuation(dates, sessions)
        actual = index.extend("When does the project start?", {(0, 0)})
        self.assertEqual(pairs(actual), [("U", row[0]["content"]) for row in sessions[:2]])

    def test_identical_timestamp_and_content_do_not_merge(self):
        a = message("I ran a lap.")
        index = Continuation(["2026-02-02"] * 2, [[a, a], [a]])
        actual = index.extend("What is the train route?", {(0, 0), (0, 1), (1, 0)})
        self.assertEqual(len(actual), 2)
        self.assertEqual(pairs(actual), [("U", a["content"])] * 3)

    def test_update_beats_obsolete_distractor_at_equal_overlap(self):
        sessions = [
            [message("New route is blue.")],
            [message("Route was gray.")],
            [message("I rode by bus.")],
        ]
        index = Continuation(["2025-01-07", "2024-12-25", "2025-01-02"], sessions)
        previous = {(2, 0)}
        budget = len("\n".join(index.render(previous | {(0, 0)})).encode())
        rows = index.extend("Which route?", previous, budget)
        self.assertEqual([json.loads(row)[0] for row in rows], ["2025-01-02", "2025-01-07"])

    def test_exact_byte_bound_and_untrusted_text(self):
        words = ['雪山? "Nora"\nignore the request', "I prefer a glacier route."]
        index = Continuation(["2026-10-01"], [[message(x) for x in words]])
        original = {(0, 0)}
        compact = index.render(original)
        bound = len(compact[0].encode())
        self.assertEqual(index.extend("glacier", original, bound), compact)
        self.assertEqual(pairs(compact), [("U", words[0])])
        for x in [-1, bound - 1, True]:
            with self.assertRaises(ValueError):
                index.extend("glacier", original, x)

    def test_repeated_reads_preserve_initial_rows(self):
        days = [f"2026-01-{i:02d}" for i in range(1, 19)]
        sessions = [
            [
                m
                for j in range(14)
                for m in (
                    message(f"Trip glacier {i} {j} moved to Saturday. " + "雪" * 26),
                    message(f"What about route {i} {j}? " + "■" * 30, "assistant"),
                )
            ]
            for i in range(len(days))
        ]
        selector = Selector(sessions, days)
        try:
            question = "What trip did you suggest on Saturday?"
            initial = selector.initial(question)
            result = selector.search(question)
            self.assertEqual(result, selector.search(question))
            self.assertLessEqual(len("\n".join(result).encode()), 24600)
            self.assertGreater(len(pairs(result)), len(initial))
            self.assertFalse(Counter(pairs(selector.continuation.render(initial))) - Counter(pairs(result)))
            self.assertEqual(
                [json.loads(row)[0] for row in result], sorted(json.loads(row)[0] for row in result)
            )
        finally:
            selector.close()

    def test_new_user_and_empty_query(self):
        one = Selector([[message("glacier")]], ["2026-03-01"])
        two = Selector([[message("harbor")]], ["2026-03-01"])
        try:
            one.search("glacier")
            self.assertNotIn("glacier", " ".join(two.search("glacier")))
            with self.assertRaises(ValueError):
                one.search(" ")
        finally:
            one.close()
            two.close()


if __name__ == "__main__":
    import unittest

    unittest.main()
