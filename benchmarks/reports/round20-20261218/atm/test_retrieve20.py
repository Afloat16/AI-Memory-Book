"""Synthetic checks for temporal event and association features."""
import unittest

import numpy as np

from retrieve20 import calendar_scores


def record(day, text, kind="image"):
    return f"Type: {kind}\nTimestamp: 2025-03-{day:02} 09:00\nCaption: {text}"


class Itinerary(unittest.TestCase):
    def test_bad_alignment(self):
        with self.assertRaises(ValueError):
            calendar_scores(["alpha"], ["question"], [])
        with self.assertRaises(ValueError):
            calendar_scores(["alpha"], [None], ["city"])

    def test_year_anchors_and_event_boundaries(self):
        texts = [
            record(9, "FOAM annual conference"),
            record(13, "presentation screen"),
            record(14, "presentation screen"),
            record(23, "flight receipt"),
            record(24, "flight receipt"),
        ]
        queries = ["FOAM 2025 slides", "FOAM 2024 slides"]
        signals = calendar_scores(texts, queries, ["local"] * 3 + ["abroad"] * 2)
        self.assertGreater(signals[5, 0, 1], 1)
        self.assertEqual(signals[5, 0, 2], 0)
        self.assertEqual(signals[6, 0, 3], 1)
        self.assertEqual(signals[6, 0, 4], 0)
        self.assertFalse(signals[5, 1].any())
        self.assertFalse(signals[6, 1].any())
        self.assertFalse(signals[2, 1].any())

    def test_rare_alias_improves_same_day_context(self):
        texts = [record(4, "Quokka"), record(4, "soup"), record(6, "soup")]
        signal = calendar_scores(texts, ["lunch near Quokka"], [""] * 3)
        self.assertGreater(signal[0, 0, 1], signal[0, 0, 2])
        np.testing.assert_array_equal(signal[4, 0], [1, 1, 0])

    def test_dual_media_request_softens_video_bias(self):
        texts = [record(9, "shore"), record(9, "shore", "video")]
        signals = calendar_scores(texts, ["show videos", "show photos and videos"], [""] * 2)
        np.testing.assert_array_equal(signals[7], [[0, 0], [0, 1]])
        np.testing.assert_array_equal(signals[8], [[0, 1], [0, 0]])

    def test_weak_associations_stay_off(self):
        # Two instances are needed. The corpus frequency threshold also matters.
        texts = [record(5, "Mika driving"), record(5, "Mika playing with kitten")]
        texts.extend([record(9, "garden")] * 30)
        signals = calendar_scores(texts, ["Mika and her photos"], [""] * len(texts))
        self.assertFalse(signals[9].any())
        texts[0] = record(5, "Mika playing with kitten")
        signals = calendar_scores(texts, ["Mika and her photos", "Mika photos"], [""] * len(texts))
        self.assertTrue(signals[9, 0].any())
        self.assertFalse(signals[9, 1].any())


if __name__ == "__main__":
    unittest.main()
