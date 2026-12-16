"""Offline tests. Never touch a remote even when testing current statuses."""

import unittest
from unittest.mock import patch

import submit


class SubmissionTests(unittest.TestCase):
    def setUp(self):
        self.row = submit.read_receipts()["coldstack"]
        self.current = {
            "html_url": self.row["url"],
            "user": {"login": "Afloat16"},
            "base": {
                "repo": {"full_name": self.row["repository_full_name"]},
                "ref": "main",
            },
            "head": {"sha": self.row["commit"], "label": self.row["head"]},
            "state": "open",
            "merged_at": None,
        }

    def test_offline_by_default(self):
        with (
            patch.object(submit, "urlopen", side_effect=AssertionError),
            patch("sys.argv", ["submit.py"]),
            patch("builtins.print") as out,
        ):
            submit.main()
            self.assertEqual(out.call_count, 4)

    def test_no_write_mode(self):
        with (
            patch.object(submit, "urlopen", side_effect=AssertionError),
            patch("sys.argv", ["submit.py", "--submit", "coldstack"]),
            patch("sys.stderr"),
            self.assertRaises(SystemExit) as result,
        ):
            submit.main()
        self.assertEqual(result.exception.code, 2)

    def test_status_is_live(self):
        self.assertEqual(submit.compare(self.row, self.current), "open")
        self.current["state"] = "closed"
        self.assertEqual(submit.compare(self.row, self.current), "closed")
        self.current["merged_at"] = "2026-12-20"
        self.assertEqual(submit.compare(self.row, self.current), "merged")

    def test_no_silent_head_changes(self):
        self.current["head"]["sha"] = "another"
        with self.assertRaises(ValueError):
            submit.compare(self.row, self.current)

    def test_no_wrong_author(self):
        self.current["user"]["login"] = "other"
        with self.assertRaises(ValueError):
            submit.compare(self.row, self.current)
