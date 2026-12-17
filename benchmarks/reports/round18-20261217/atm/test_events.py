"""Offline checks on synthetic records. No embedding model is required."""
import unittest
import numpy as np

from events import intent, minutes, order, support


class EventTests(unittest.TestCase):
    def test_soft_date_and_media_hints(self):
        records = ["Timestamp: 2023-01-01 08:01:00", "Type: video\nTimestamp: 2023-03-02 12:30:00",
                   "Type: image\nTimestamp: 2023-03-15 09:55:00"]
        cues = intent(records, ["Today is March 2nd, 2023. When do we meet?", "Where was the video?",
                                "Where is the email?", "What happened?"])
        self.assertEqual(np.argmax(cues[0]), 1)
        self.assertLess(cues[0, 2], 0)
        self.assertGreater(cues[1, 1], cues[1, 2])
        self.assertLess(cues[2, 2], cues[2, 0])
        self.assertTrue((cues[3] == 0).all())

    def test_timestamp_support(self):
        texts = ["Timestamp: 2023-03-04 04:15:01", "Timestamp: 2023-03-04 04:16:00",
                 "Timestamp: 2023-03-05 04:15:00", "Undated record"]
        scores = np.array([[4, 3, 2, 1], [1, 2, 3, 4]], dtype=np.float32)
        boost = support(scores, minutes(texts), k=1)
        self.assertEqual(boost[0, 0], 0)
        self.assertGreater(boost[0, 1], boost[0, 2])
        self.assertEqual(boost[0, 3], 0)
        self.assertTrue((boost[1] == 0).all())

    def test_explicit_ties(self):
        self.assertEqual(order(np.array([[0, 2, 2]])), [[1, 2, 0]])


if __name__ == "__main__":
    unittest.main()
