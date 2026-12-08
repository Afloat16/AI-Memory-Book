"""Independent regressions for source-term scoring and snapshot replay."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.public_memory import authenticated_ranges
from memory_book import MemoryBook
from memory_book.evidence_pack import recall


class CompleteTurnReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "book.db"
        self.book = MemoryBook(self.path)
        self.addCleanup(self.book.close)

    @staticmethod
    def source(sid, content):
        return {"project": "review", "session_id": sid,
                "created_at": "2026-01-02T00:00:00Z",
                "messages": [{"role": "user", "content": content}]}

    def test_source_word_frequency_can_overrule_opposing_candidate_order(self):
        # The two sources have the same length and the same unique words, but
        # opposite frequencies. A deduplicating tokenizer erases this signal.
        self.book.ingest(self.source("weak", "beacon " + "schedule " * 10))
        self.book.ingest(self.source("strong", "beacon " * 10 + "schedule "))
        native_recall = self.book.recall

        def weak_first(*args, **kwargs):
            result = native_recall(*args, **kwargs)
            result["results"].sort(key=lambda hit: hit["source_refs"][0]["session_id"] != "weak")
            self.assertEqual(len(result["results"]), 2)
            self.assertEqual(result["results"][0]["source_refs"][0]["session_id"], "weak")
            return result

        # Only the upstream candidate order is controlled. Source retrieval,
        # tokenization, scoring, packing and provenance use their real code.
        with patch.object(self.book, "recall", side_effect=weak_first):
            result = recall(self.book, "beacon", project="review", limit=1,
                            budget_chars=600, page_prior=0)
        self.assertEqual(result["results"][0]["source_refs"][0]["session_id"], "strong")
        self.assertEqual(result["results"][0]["text"].count("beacon"), 10)
        authenticated_ranges(self.book, result)

    def test_revision_changed_after_candidates_replays_before_source_reads(self):
        self.book.ingest(self.source("policy", "The beacon retention is seven days."))
        native_recall = self.book.recall
        observations = []
        old_ids = set()

        def replace_after_first_candidate_snapshot(*args, **kwargs):
            result = native_recall(*args, **kwargs)
            observations.append(result["revision"])
            if len(observations) == 1:
                old_ids.update(hit["id"] for hit in result["results"])
                # A real second connection replaces the source after candidate
                # selection but before the packer's source-read transaction.
                with MemoryBook(self.path) as writer:
                    writer.ingest(self.source("policy", "The beacon retention is nineteen days."))
            return result

        with patch.object(self.book, "recall", side_effect=replace_after_first_candidate_snapshot):
            result = recall(self.book, "beacon retention", project="review", budget_chars=600)
        self.assertEqual(len(observations), 2)
        self.assertLess(observations[0], observations[1])
        self.assertEqual(result["revision"], observations[1])
        self.assertIn("nineteen days", result["context"])
        self.assertNotIn("seven days", result["context"])
        self.assertFalse(old_ids.intersection(hit["id"] for hit in result["results"]))
        self.assertFalse(self.book.db.in_transaction)
        authenticated_ranges(self.book, result)


if __name__ == "__main__":
    unittest.main()
