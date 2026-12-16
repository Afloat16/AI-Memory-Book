"""Offline, synthetic tests. Run with unittest discover in this directory."""
import io
import unittest
from unittest.mock import patch

import release
from run import project, validate
from worker import encode, measure


class PublicProjection(unittest.TestCase):
    def test_allowlist(self):
        row = dict(episode_id=77, domain="withheld-domain", task="withheld-task",
                   success=True, task_type="withheld-task-type",
                   trajectory=[dict(turn_idx=72, action="open", observation="ready",
                                    extra="withheld")],
                   qa_pairs=[dict(question_uuid="withheld-id", question="ask",
                                  answer="withheld-answer", type="withheld-type")])
        self.assertEqual(project(row), ([("open", "ready")], ["ask"]))

    def test_nul_and_null(self):
        self.assertEqual(len({encode(None), encode(""), encode("null"),
                              encode("\x00"), encode("\\0")}), 5)
        self.assertNotIn("\x00", encode("a\x00b"))

    def test_integrity(self):
        with patch.object(release, "urlopen", return_value=io.BytesIO(b"[]")), \
             patch.object(release, "N_BYTES", 2):
            with self.assertRaisesRegex(ValueError, "Unexpected AMA-Bench"):
                release.fetch()

    def test_duplicate_ids(self):
        rows = []
        for i in range(208):
            count = 71 + int(i < 176)
            rows.append(dict(episode_id=i, num_turns=count, trajectory=[{}]*count,
                             qa_pairs=[dict(question_uuid=f"{i}-{j}", question="ask")
                                       for j in range(12)]))
        validate(rows)
        rows[0]["qa_pairs"][0]["question_uuid"] = "1-0"
        with self.assertRaisesRegex(ValueError, "duplicate question"):
            validate(rows)
        rows[0]["episode_id"] = 1
        with self.assertRaisesRegex(ValueError, "episode"):
            validate(rows)

    def test_isolation_and_repeatability(self):
        data = ([("open", "giraffe\x00yellow"), (None, "closed")], ["giraffe"])
        first = measure(data)
        second = measure(([("open", "green")], ["giraffe"]))
        self.assertGreater(first[2][0][3], 0)
        self.assertEqual(second[2][0][1:], (0, 0, 0))
        self.assertEqual(first[3], measure(data)[3])


if __name__ == "__main__":
    unittest.main()
