"""Invented speaker and preference probes for supplemental retrieval."""

import unittest

from supplement import supplement, build_dialogue


def msg(name, text):
    return dict(role="user", content=f"{name}: {text}")


class SpeakerTests(unittest.TestCase):
    def setUp(self):
        self.date = "2026/02/01 (Sun) 09:10"
        self.original = self.date + "\nJay: Good morning!"

    def test_named_speaker_reverses_preference_selection(self):
        archive = [[msg("Ada", "I love baking rolls."), msg("Jay", "I avoid baking pies.")]]
        for name, expected, other in (("Jay", "pies", "rolls"), ("Ada", "rolls", "pies")):
            row = supplement(f"Would {name} enjoy baking?", archive, [self.date], self.original, 110)
            self.assertTrue(row.startswith(self.original))
            self.assertIn(expected, row)
            self.assertNotIn(other, row)

    def test_query_clue_connects_to_own_reply(self):
        archive = [[msg("Ada", "I enjoy going to the rink."), msg("Jay", "Would you try glazing?"),
                    msg("Ada", "I prefer matte finishes.")]]
        base = self.original + "\nJay: Would you try glazing?"
        row = supplement("Would Ada enjoy glazing?", archive, [self.date], base, 111)
        self.assertIn("matte finishes", row)
        self.assertNotIn("rink", row)
        self.assertEqual(row.count("glazing"), 1)

    def test_exact_line_deduplication_keeps_other_date(self):
        archive = [[msg("Jay", "Good morning!")], [msg("Jay", "Good morning!")]]
        dates = [self.date, "2026-04-02"]
        out = supplement("Jay morning?", archive, dates, self.original)
        self.assertEqual(out.count("Good morning!"), 2)
        self.assertIn("2026-04-02", out)
        self.assertEqual(supplement("Jay morning?", archive, dates, out), out)

    def test_unrelated_question_and_empty_budget(self):
        sessions = [[msg("Lee", "The rink is white.")]]
        self.assertEqual(supplement("Cobalt?", sessions, [self.date], self.original), self.original)
        self.assertEqual(supplement("Lee rink?", sessions, [self.date], self.original, 0), self.original)
        self.assertRaises(ValueError, supplement, "Lee?", sessions, [self.date], self.original, 5001)
        self.assertRaises(ValueError, supplement, "Lee?", sessions, [], self.original)

    def test_attribution_metadata_and_multibyte_cost(self):
        history = [[dict(msg("Jay", "I love 🏮."), unrelated="secret")]]
        out = supplement("Jay?", history, [self.date], self.original)
        limit = len(out.encode()) - len(self.original.encode())
        self.assertIn("🏮", out)
        self.assertNotIn("secret", out)
        self.assertEqual(supplement("Jay?", history, [self.date], self.original, limit - 1),
                         self.original)
        self.assertEqual(supplement("Jay?", history, [self.date], self.original, limit), out)

    def test_archive_with_full_context_preserves_ordinary_output(self):
        archive = [[msg("Jay", "Good morning!")]]
        self.assertEqual(build_dialogue("Jay?", archive, [self.date], 1), [self.original])

    def test_long_history_bound_and_truncation(self):
        turns = [msg("Ada", f"I enjoy 🎵 number {i}. " + "mango " * 9) for i in range(700)]
        out = supplement("Would Ada enjoy music?", [turns], [self.date], self.original)
        self.assertTrue(out.startswith(self.original))
        self.assertGreater(len(out), len(self.original))
        self.assertLessEqual(len(out.encode()) - len(self.original.encode()), 5000)
        originals = {t["content"] for t in turns}
        self.assertTrue(all(line in originals for line in out.splitlines() if line.startswith("Ada:")))


if __name__ == "__main__":
    unittest.main()
