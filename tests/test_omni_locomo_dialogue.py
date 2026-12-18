"""Invented archives only. No benchmark annotations or model use."""

import unittest

from benchmarks.omni_locomo.dialogue import _expand, build_dialogue


def msg(speaker, body):
    return {"role": "user", "content": f"{speaker}: {body}"}


class SharedTests(unittest.TestCase):
    def test_anchor_subset_and_recovery(self):
        sessions = [[msg("Jay", f"Dispatch {i} reported for warehouse lane {j}. " + "🌻" * 18),
                     msg("Ada", f"Here is parcel {j} for station {i}. " + "green " * 16)]
                    for i in range(12) for j in range(13)]
        dates = [f"2026-05-{i % 28 + 1:02d}" for i in range(len(sessions))]
        def selected(limit):
            output = "\n".join(build_dialogue("Which parcel went to which station?",
                                               sessions, dates, 2000, limit))
            self.assertLessEqual(len(output.encode()), limit)
            return {line for line in output.splitlines() if line.startswith(("Jay:", "Ada:"))}
        narrow, wide = selected(20000), selected(45000)
        self.assertTrue(narrow < wide)

    def test_speaker_pair_before_unrelated(self):
        turns = [msg("Jay", "Is this fine?"), msg("Ada", "Yes."), msg("Jay", "Blue.")]
        order = _expand([(-2, 0, 0), (-1, 0, 2), (0, 0, 1)], [turns], {0: {0}})
        self.assertEqual(order[0][1:], (0, 1))

    def test_topic_across_sessions(self):
        turns = [[msg("Jay", "Bonsai repotting")], [msg("Ada", "Bonsai pruning")],
                 [msg("Jay", "Trout fishing")]]
        order = _expand([(-3, 0, 0), (-0.1, 2, 0), (0, 1, 0)], turns, {0: {0}})
        self.assertEqual(order[0][1:], (1, 0))

    def test_order_caption_and_budget(self):
        sessions = [[msg("Jay", "Blue.")], [msg("Ada", "Here [image: blue box]")]]
        dates = ["2026-02-01", "2026-01-02"]
        output = build_dialogue("color", sessions, dates, 2)
        self.assertEqual(output, ["2026-01-02\nAda: Here [image: blue box]", "2026-02-01\nJay: Blue."])
        self.assertEqual(build_dialogue("color", sessions, dates, 2, 4), [])
        self.assertEqual(len(build_dialogue("color", sessions, dates, 1)), 1)

    def test_input_validation(self):
        self.assertRaises(ValueError, build_dialogue, "box", [[]], [], 1)
        self.assertRaises(ValueError, build_dialogue, "box", [], [], -1)
        self.assertRaises(ValueError, build_dialogue, "box", [[{"role": "assistant"}]], [""], 1)


if __name__ == "__main__":
    unittest.main()
