"""Small offline unit tests, no benchmark download or model required."""

import unittest

import numpy as np

import retrieve19 as rank


class TextOnly(unittest.TestCase):
    def test_fields_rejected(self):
        with self.assertRaises(TypeError):
            rank.rank(["text"], [{"question": "text", "id": 0}], None)
        with self.assertRaises(TypeError):
            rank.rank([{"id": 0}], ["text"], None)

    def test_soft_modality(self):
        texts = ["Timestamp: 2024-01-01", "Type: image", "Type: video"]
        signals = rank.modality(texts, ["photo", "video", "receipt", "no cue"])
        np.testing.assert_equal(signals, [[0, 1, 0], [0, 0, 2], [0, -1, -1], [0, 0, 0]])

    def test_rare_coverage_and_saturation(self):
        texts = ["red tulip", "red tulips tulips", "red other", "other"]
        q = "remember tulips"
        values = rank.coverage(texts, [q, "red", "help me", q + " tulips"])
        np.testing.assert_equal(values[0], values[3])
        np.testing.assert_equal(values[2], np.zeros(4))
        self.assertGreater(values[0, 0], values[1, 0])
        self.assertGreater(values[0, 1], values[0, 0])
        self.assertLess(values[0, 1], 2 * values[0, 0])
        np.testing.assert_equal(rank.coverage(texts, [q])[0], values[0])

    def test_activity_synonyms_count_once_and_media_is_a_soft_bonus(self):
        texts = ["bed and breakfast", "Type: image\nA dinner", "Type: video\nTaxi", "Fares"]
        hits = rank.topics(texts, ["Meal collection", "cab driver", "album", "taxidermy"])
        np.testing.assert_array_equal(hits, [
            [1.25, 2.25, 1, 0],
            [0, 0, 1.25, 0],
            [0, 1, 1, 0],
            [0, 0, 0, 0],
        ])

    def test_reranking_keeps_selected_set(self):
        scores = np.array([[8., 7., 6., 5., 4., 3., 2., 1., .8, .6, .3, .1]], dtype=np.float32)
        times = np.array([100, 101, 102, 0, 0, 0, 0, 0, 0, 0, 103, 0])
        votes = rank.support(scores, times, k=3, width=30)
        initial = rank.order(scores + 1.75 * votes)[0]
        result = rank.select(scores, times)[0]
        self.assertEqual(set(initial[:10]), set(result[:10]))
        self.assertEqual(initial[10:], result[10:])
        self.assertIn(10, result[:10])
        self.assertNotEqual(initial, result)
        self.assertEqual(rank.select(scores, np.zeros_like(times)), [list(range(12))])


if __name__ == "__main__":
    unittest.main()
