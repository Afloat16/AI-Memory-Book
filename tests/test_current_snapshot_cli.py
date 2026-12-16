"""The opt-in CLI must expose the same evidence as the Python API."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

from memory_book import MemoryBook
from memory_book.cli import main
from memory_book.current_snapshot import recall


class SnapshotCLI(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.db = Path(root.name) / "archive.db"
        self.query = "Which mode is selected for Summit?"
        self.args = ["--db", str(self.db), "recall", self.query]

    def invoke(self, *flags, code=0):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(main([*self.args, *flags]), code, err.getvalue())
        return out.getvalue(), err.getvalue()

    def test_invalid_request_does_not_open_or_migrate_a_database(self):
        for flags in ([], ["--project", "  "], ["--project", "ops", "--semantic"],
                      ["--project", "ops", "--temporal", "relevance"],
                      ["--project", "ops", "--budget-tokens", "80"]):
            with self.subTest(flags=flags):
                _, err = self.invoke("--current-snapshot", *flags, code=2)
                self.assertIn("--current-snapshot", err)
                self.assertFalse(self.db.exists())

    def test_json_and_text_doors_are_consistent_and_history_is_untouched(self):
        with MemoryBook(self.db) as book:
            for day, mode in enumerate(["blue", "red"], 1):
                book.ingest(dict(project="ops", session_id=mode, created_at=f"2026-01-0{day}",
                                 messages=[dict(role="user", content=f"Summit mode is {mode}.")]))
            expected = recall(book, self.query, project="ops")
        flags = ["--project", "ops", "--current-snapshot"]
        text, warnings = self.invoke(*flags)
        self.assertEqual(text, expected["context"] + "\n")
        self.assertNotIn("blue", text)
        self.assertIn("red", text)
        self.assertIn("snapshot omitted", warnings)
        detail = json.loads(self.invoke(*flags, "--json")[0])
        self.assertEqual(detail["context"], expected["context"])
        self.assertEqual(list(detail["snapshot_exclusions"].values()), ["older_declaration"])
        ordinary = json.loads(self.invoke("--project", "ops", "--json")[0])
        self.assertIn("blue", ordinary["context"])
        self.assertNotIn("literal_anchor", ordinary)
