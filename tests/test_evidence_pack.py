from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from memory_book import MemoryBook
from memory_book.evidence_pack import recall
from benchmarks.public_memory import authenticated_ranges


class CompleteTurnPackingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.book = MemoryBook(Path(self.temp.name) / "book.db", max_page_chars=900)

    def tearDown(self):
        self.book.close()
        self.temp.cleanup()

    def ingest(self, project, sid, messages):
        return self.book.ingest({"project": project, "session_id": sid,
                                 "created_at": "2026-01-02T00:00:00Z",
                                 "messages": [{"role": "user", "content": x} for x in messages]})

    def test_complete_unicode_evidence_and_source_coordinates_survive_packing(self):
        text = "Mira's preferred delivery is 城市自行车 🚲 because it avoids traffic."
        self.ingest("p", "s", ["Mira introduced the delivery problem.", text,
                                 "The delivery meeting concluded after lunch."])
        result = recall(self.book, "What delivery does Mira prefer?", project="p", budget_chars=600)
        self.assertIn(text, result["context"])
        self.assertLessEqual(len(result["context"]), 600)
        returned, _ = authenticated_ranges(self.book, result)
        self.assertIn(("s", 1), returned)
        for hit in result["results"]:
            page = self.book.read(hit["id"], project="p")
            for a, b in hit["excerpt_spans"]:
                self.assertIn(page["content"][a:b], hit["text"])

    def test_budget_includes_citations_and_result_count_is_bounded(self):
        for i in range(8):
            self.ingest("p", f"s{i}", [f"Mira tested the delivery route number {i}."])
        for budget in (0, 1, 90, 250, 700, 2400):
            with self.subTest(budget=budget):
                result = recall(self.book, "Mira delivery route", project="p", budget_chars=budget, limit=2)
                self.assertLessEqual(len(result["context"]), budget)
                self.assertLessEqual(len(result["results"]), 2)
                authenticated_ranges(self.book, result)

    def test_project_isolation_before_and_after_candidate_expansion(self):
        self.ingest("owner", "s", ["Delivery code owner-only is AMBER."])
        self.ingest("other", "s", ["Delivery code foreign-secret is RUBY."])
        result = recall(self.book, "Delivery code", project="owner")
        self.assertIn("AMBER", result["context"])
        self.assertNotIn("RUBY", result["context"])
        self.assertTrue(all(ref["project"] == "owner" for hit in result["results"] for ref in hit["source_refs"]))

    def test_long_unbroken_turn_uses_authenticated_excerpt_fallback(self):
        self.ingest("p", "s", ["Nebula retention is fourteen days. " * 50])
        result = recall(self.book, "Nebula retention", project="p", budget_chars=300)
        self.assertIn(result["packing"]["fallback"],
                      {"no_complete_turn_fits", "top_candidate_has_split_turn"})
        self.assertTrue(result["results"])
        authenticated_ranges(self.book, result)

    def test_complete_noise_cannot_displace_top_ranked_long_source_evidence(self):
        self.ingest("p", "long", ["The beacon access code is QUARTZ-NEEDLE. "
                                    + "Background discussion. " * 100])
        self.ingest("p", "short", ["A beacon visitor asked about the weather."])
        baseline = self.book.recall("beacon access code", project="p", budget_chars=700,
                                    limit=2, temporal="relevance", use_cache=False)
        result = recall(self.book, "beacon access code", project="p", budget_chars=700, limit=2)
        self.assertIn("QUARTZ-NEEDLE", baseline["context"])
        self.assertEqual(result["context"], baseline["context"])
        self.assertEqual(result["packing"]["fallback"], "top_candidate_has_split_turn")
        authenticated_ranges(self.book, result)

    def test_temporal_override_is_not_silently_ignored(self):
        self.ingest("p", "s", ["Delivery changed to bicycle."])
        with self.assertRaisesRegex(ValueError, "relevance only"):
            recall(self.book, "current delivery", project="p", temporal="current")
        with self.assertRaisesRegex(ValueError, "exact project"):
            recall(self.book, "delivery", project="")

    def test_query_terms_near_end_of_long_turn_are_ranked(self):
        # More than 64 distinct source words precede the relevant statement.
        prefix = " ".join(f"word{i}" for i in range(85))
        relevant = prefix + "\nThe lighthouse colour is violet."
        self.ingest("p", "long", [relevant])
        self.ingest("p", "noise", ["A lighthouse visitor asked about weather."])
        result = recall(self.book, "lighthouse colour violet", project="p", budget_chars=1600, limit=1)
        self.assertIn("colour is violet", result["context"])
        self.assertNotIn("visitor asked", result["context"])


if __name__ == "__main__":
    unittest.main()
