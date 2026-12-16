import tempfile
import unittest
from pathlib import Path

from benchmarks.current_evidence import CurrentEvidence


class CurrentEvidenceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.index = CurrentEvidence(self.root)
        self.addCleanup(self.index.close)

    def test_replacement_retraction_and_reopen(self):
        self.index.decision("dispatch", "Use magenta")
        self.index.decision("dispatch", "Use silver")
        text, _ = self.index.search("dispatch", "rule")
        self.assertIn("silver", text)
        self.assertNotIn("magenta", text)
        other = CurrentEvidence(self.root)
        self.addCleanup(other.close)
        self.assertEqual(other.search("dispatch", "rule")[0], text)
        self.index.decision("dispatch", None)
        self.assertEqual(other.search("dispatch", "rule"), ("", []))

    def test_sources_require_an_unchanged_file(self):
        p = self.root / "facts.md"
        p.write_text("\n  alpha\nbeta\n", encoding="utf8")
        self.index.sync_note(p.name)
        self.assertEqual(self.index.search("alpha", "note")[1],
                         [(p.name, 2, 3, "alpha\nbeta")])
        p.write_text("gamma", encoding="utf8")
        self.assertEqual(self.index.search("alpha", "note"), ("", []))
        self.index.sync_note(p.name)
        self.assertIn("gamma", self.index.search("gamma", "note")[0])
        p.unlink()
        self.index.sync_note(p.name)
        self.assertEqual(self.index.search("gamma", "note"), ("", []))

    def test_sources_and_limits_are_independent(self):
        for key in ["blue.md", "red.md"]:
            (self.root / key).write_text("archive " + key, encoding="utf8")
            self.index.sync_note(key)
        self.index.decision("archive", "retain forever")
        self.assertEqual(len(self.index.search("archive", "note")[1]), 1)
        self.assertEqual(len(self.index.search("archive", "note", limit=2)[1]), 2)
        self.assertNotIn("forever", self.index.search("archive", "note")[0])
        self.assertNotIn(".md", self.index.search("archive", "rule")[0])

    def test_invalid_sources_and_empty_replacement(self):
        for path in ("../away.md", "log.db", "/root.md", "a/../b.md"):
            with self.assertRaises(ValueError):
                self.index.sync_note(path)
        self.index.decision("dispatch", "green")
        with self.assertRaises(ValueError):
            self.index.decision("dispatch", "  ")
        self.assertIn("green", self.index.search("dispatch", "rule")[0])

    def _competing_notes(self):
        for key, text in [
            ("first.md", "winter quartz delivery schedule quartz quartz quartz"),
            ("second.md", "winter quartz delivery schedule: collect at noon"),
        ]:
            (self.root / key).write_text(text, encoding="utf8")
            self.index.sync_note(key)
        query = "winter quartz delivery schedule"
        ranked = self.index.search(query, "note", limit=2)[1]
        self.assertEqual(len(ranked), 2)
        return query, ranked[0], ranked[1]

    def test_invalidated_top_note_does_not_starve_next_valid_note(self):
        query, first, second = self._competing_notes()
        (self.root / first[0]).write_text("A changed unsynced source.", encoding="utf8")
        self.assertEqual(self.index.search(query, "note")[1], [second])
        (self.root / second[0]).unlink()
        self.assertEqual(self.index.search(query, "note"), ("", []))

    def test_invalid_utf8_is_not_evidence(self):
        query, first, second = self._competing_notes()
        (self.root / first[0]).write_bytes(b"\xff")
        self.assertEqual(self.index.search(query, "note")[1], [second])

    def test_symlink_after_sync_is_not_evidence(self):
        query, first, second = self._competing_notes()
        original = self.root / first[0]
        original.unlink()
        try:
            original.symlink_to(self.root / second[0])
        except (OSError, NotImplementedError) as error:
            self.skipTest(f"symlink unavailable on this host: {error}")
        self.assertEqual(self.index.search(query, "note")[1], [second])

    def test_healthy_first_page_does_not_overfetch(self):
        from unittest.mock import patch
        query, first, _ = self._competing_notes()
        with patch.object(self.index.book, "recall", wraps=self.index.book.recall) as spy:
            self.assertEqual(self.index.search(query, "note")[1], [first])
            self.assertEqual(spy.call_count, 1)
