import unittest
from benchmarks.omni_beam.paired import build_context, _size


class Selection(unittest.TestCase):
    def test_limit_and_atomicity(self):
        user = {"role": "user", "content": "saffron 雨"}
        reply = {"role": "assistant", "content": "saffron"}
        source = [{"date": "yesterday", "turns": [user, reply]}]
        for limit in range(2, _size(source) + 1):
            result = build_context("saffron", [[user, reply]], ["yesterday"], limit)
            self.assertLessEqual(_size(result), limit)
            if result:
                self.assertEqual(result[0]["turns"][0], user)
        self.assertEqual(result, source)

    def test_rank_and_dates(self):
        turns = [{"role": "user", "content": term * 16} for term in ("corn ", "beets ", "cocoa ")]
        chosen = build_context("cocoa", [turns], ["2025-02-03"], 167)
        self.assertEqual(chosen[0]["turns"], turns[2:])
        dated = build_context("cocoa", [turns[:1], turns[1:]], ["2025-03-02", "2025-02-03"])
        self.assertEqual(dated[0]["turns"], turns[1:])

    def test_empty_and_invalid(self):
        self.assertEqual(build_context("tea", [[]], [""]), [])
        with self.assertRaises(ValueError):
            build_context("tea", [[{"role": "system", "content": "x"}]], [""])


if __name__ == "__main__":
    unittest.main()
