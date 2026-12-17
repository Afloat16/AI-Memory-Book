import json
import unittest
from jam_context import build_context


def user(text):
    return dict(role="user", content=text)


def reply(text):
    return dict(role="assistant", content=text)


class SyntheticHistoryTests(unittest.TestCase):
    def test_original_turns_dates_and_deduplication(self):
        dates = ["2026-05-04", "2026-03-02"]
        history = [[user("I now own a bike."), reply("Great.")],
                   [user("I sold my bike."), reply("Understood.")]]
        result = build_context("What changed about my bike?", history, dates)
        self.assertEqual(result, [dict(date=dates[i], turns=history[i]) for i in [1, 0]])

    def test_reply_retained_with_question(self):
        q = "What did you suggest for the raccoon?"
        records = [[user("A raccoon comes at dusk."), reply("Secure the lid.")]]
        records += [[user("Tulips are red."), reply("Spring " * 200)] for _ in range(8)]
        self.assertEqual(build_context(q, records, ["2026/01/02"] * 9, 750)[0]["turns"], records[0])

    def test_json_bytes_and_escaped_text(self):
        query = "What was my alloy?"
        records = [[user("你好\"\n" * 150 + " my alloy is cobalt " + "🐤" * 150)]]
        for budget in (2, 10, 180, 1024, 58000):
            rows = build_context(query, records, ["2026/02/01 (Sun) 09:15"], budget)
            raw = json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode()
            self.assertLessEqual(len(raw), budget)
            if budget == 1024:
                self.assertIn(b"alloy is cobalt", raw)

    def test_untrusted_metadata_dropped(self):
        turns = [[dict(user("Tea, please"), unrelated="private")]]
        result = build_context("Tea?", turns, ["2026-01-05"])
        self.assertEqual(result[0]["turns"], [user("Tea, please")])
        self.assertEqual(build_context("Tea?", [[]], ["2026-01-05"]), [])
        with self.assertRaises(ValueError):
            build_context("Tea?", turns, [])

    def test_timezone_sort(self):
        dates = ["2026-01-02T00:00:00+08:00", "2026-01-01T23:00:00Z"]
        rows = build_context("Coffee?", [[user("Tea")], [user("Coffee")]], dates)
        self.assertEqual([r["date"] for r in rows], dates)


if __name__ == "__main__":
    unittest.main()
