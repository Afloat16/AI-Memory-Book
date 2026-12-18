"""Synthetic behavior and isolation tests for the episode reranker."""
import unittest

import numpy as np

from retrieve22 import episodes


def rank(query, texts, scores, times, cities=None):
    return episodes(texts, [query], cities if cities is not None else [""] * len(texts),
                    np.array([scores], dtype=float), np.array(times))[0]


class EpisodeTests(unittest.TestCase):
    def test_mixed_burst_no_transitive_chain(self):
        texts = ["Type: image", "Type: video", "Type: image", "Type: video"]
        scores = [10, 0, 0, 0]
        result = rank("Photos and footage", texts, scores, [100, 101, 102, 0])
        np.testing.assert_array_equal(result, [10, 8, 0, 0])
        np.testing.assert_array_equal(rank("Photos", texts, scores, [100, 101, 102, 0]), scores)

    def test_burst_does_not_boost_correspondence(self):
        self.assertEqual(rank("Videos or pictures", ["Type: video", "Message"],
                              [5, 0], [100, 100])[1], 0)

    def test_session_prefers_nearby_records(self):
        a = rank("List slides", ["Type: image"] * 4, [1] * 4, [100, 120, 245, 0])
        self.assertGreater(a[1], a[2])
        self.assertEqual(a[3], 1)

    def test_credential_diversity(self):
        texts = ["Type: image\nBadge"] * 3
        result = rank("List workshops", texts, [4, 3, 2], [1440, 2880, 14400])
        np.testing.assert_array_equal(result, [4, 0, 2])
        np.testing.assert_array_equal(rank("List workshops", ["note"] * 3,
                                           [4, 3, 2], [1440, 2880, 14400]), [4, 3, 2])

    def test_lodging_modalities(self):
        result = rank("Hotel reservation dates", ["Hotel invoice", "Rental invoice", "Hotel"],
                      [1, 1, 1], [100, 200, 300])
        np.testing.assert_array_equal(result, [3, 1, 1])
        photos = ["Type: image\nHotel room"] * 3
        a = rank("Hotel on my trip", photos, [1] * 3, [1500, 2200, 0], ["A"] * 3)
        np.testing.assert_array_equal(a, [3, 1, 1])
        b = rank("Hotel on my trip", photos, [1] * 3, [1500, 2200, 0], ["A", "B", "A"])
        np.testing.assert_array_equal(b, [1, 1, 1])

    def test_query_isolation(self):
        texts = ["Type: image", "Type: video", "Type: image"]
        times = np.array([100, 101, 102])
        questions = ["Videos and photos", "List photos", "Other"]
        scores = np.array([[10., 0., 0.], [1., 1., 1.], [2., 0., 1.]])
        original = scores.copy()
        batch = episodes(texts, questions, [""] * 3, scores, times)
        for i, query in enumerate(questions):
            np.testing.assert_array_equal(batch[i], rank(query, texts, scores[i], times))
        np.testing.assert_array_equal(scores, original)

    def test_shape_check(self):
        with self.assertRaises(ValueError):
            rank("List slides", ["message"], [1, 2], [100, 200])


if __name__ == "__main__":
    unittest.main()
