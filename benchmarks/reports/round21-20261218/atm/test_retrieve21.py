import unittest

import numpy as np

from retrieve21 import signals


class CandidateTests(unittest.TestCase):
    def test_event_day(self):
        t = [f"Type: image\nTimestamp: 2025-04-0{day} 09:00\nLecture slides"
             for day in (1, 2, 2, 2, 3, 3, 3, 3)]
        s = signals(t, ["List slides from the first day"], ["Home"]*8,
                    np.asarray([[0, 0, 0, 0, 0, 0, 1, 2]]))
        self.assertEqual(np.flatnonzero(s[4, 0]).tolist(), [1, 2, 3])

    def test_time_boundary(self):
        t = [f"Type: image\nTimestamp: 2025-04-{day:02d} 09:00" for day in (2, 3, 4, 8, 9)]
        s = signals(t, ["How many days in Exampletown?"], ["Exampletown"]*5,
                    np.asarray([[2, 3, 1, 0, 0]]))
        self.assertEqual(np.flatnonzero(s[5, 0]).tolist(), [0, 2, 3, 4])

    def test_email_anchor(self):
        t = ["Timestamp: 2026-01-01 19:20\nInvitation from Aster",
             "Type: image\nTimestamp: 2026-01-04 09:00",
             "Type: image\nTimestamp: 2026-01-05 09:00"]
        s = signals(t, ["List photos with Aster"], [""]*3, np.ones((1, 3)))
        self.assertEqual(s[0, 0].tolist(), [1, 1, 0])

    def test_multiple_queries_are_independent(self):
        t = ["Type: video\nTimestamp: 2025-05-01 11:10\nPoster",
             "Type: image\nTimestamp: 2025-05-01 11:10\nPass"]
        x = ["Which videos did I take that day?", "Where was I?"]
        b = np.asarray([[1, 0], [0, 1]])
        pair = signals(t, x, [""]*2, b)
        for i in range(2):
            single = signals(t, [x[i]], [""]*2, b[i:i+1])
            self.assertTrue(np.array_equal(pair[:, i], single[:, 0]))


if __name__ == "__main__":
    unittest.main()
