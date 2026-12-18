"""Synthetic contiguous-source tests for the optional expanded selector."""
import unittest

from benchmarks.omni_beam.archive import build_context
from benchmarks.omni_beam.paired import build_context as legacy, _size


def turn(text, role="user"):
    return {"role": role, "content": text}


class Archive(unittest.TestCase):
    def test_clipped_replies_keep_their_parent_and_long_user(self):
        rows = [[turn("The courier reached Cedar House at 11:25."),
                 turn("before " * 1000 + "Cedar House old gate " + "after " * 1000, "assistant")]]
        out = build_context("Cedar House", rows, ["2023-08-01"], 3200)
        self.assertEqual(out[0]["turns"][0], [1, "user", rows[0][0]["content"]])
        _, role, body = out[0]["turns"][1]
        self.assertEqual(role, "assistant_excerpt")
        self.assertIn("Cedar House", body)
        self.assertIn(body.strip("…"), rows[0][1]["content"])
        self.assertLessEqual(_size(out), 3200)

    def test_frozen_exchanges_remain_exact_and_in_order(self):
        rows = []
        for sid in range(4):
            thread = []
            for pos in range(24):
                question = f"Anchor {sid}-{pos}. " + "🪴 山茶花 " * 15
                thread.extend([turn(question), turn(f"About {sid}-{pos} " + "text " * 380, "assistant")])
            rows.append(thread)
        dates = [f"2025-01-0{n}" for n in (4, 3, 2, 1)]
        old = legacy("Anchor 1-16", rows, dates)
        new = build_context("Anchor 1-16", rows, dates)
        self.assertLessEqual(_size(new), 70000)
        self.assertEqual([b["date"] for b in new], sorted(b["date"] for b in new))
        old_set = {(b["date"], t["role"], t["content"]) for b in old for t in b["turns"]}
        new_set = {(b["date"], role, text) for b in new for i, role, text in b["turns"]}
        self.assertLess(old_set, new_set)
        for group in new:
            turns = group["turns"]
            numbers = [t[0] for t in turns]
            self.assertEqual(numbers, sorted(set(numbers)))
            for pos, role, body in turns:
                if role.startswith("assistant"):
                    self.assertIn(pos-1, numbers)
                orig = rows[dates.index(group["date"])][pos-1]["content"]
                if role == "assistant_excerpt":
                    self.assertIn(body.strip("…"), orig)
                else:
                    self.assertEqual(body, orig)

    def test_small_quota_does_not_split_user_statement(self):
        record = turn("🚴" * 60)
        self.assertEqual(build_context("bike", [[record]], [""], 120), [])
        for limit in (-1, 0, 1, True):
            with self.assertRaises(ValueError):
                build_context("bike", [[record]], [""], limit)

    def test_duplicate_text_different_dates(self):
        row = [turn("I checked the gate today.")]
        dates = ["2026-05-06", "2026-05-07"]
        self.assertEqual([r["date"] for r in build_context("gate", [row, row], dates)], dates)

    def test_roles_and_dates_checked(self):
        with self.assertRaises(ValueError):
            build_context("tea", [[turn("tea", "system")]], ["2021-10-01"])
        with self.assertRaises(ValueError):
            build_context("tea", [[turn("tea")]], [])
        self.assertEqual(build_context("tea", [[], []], ["", ""]), [])


if __name__ == "__main__":
    unittest.main()
