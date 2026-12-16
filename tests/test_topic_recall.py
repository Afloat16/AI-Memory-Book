"""Independent checks with synthetic, disposable projects only."""

from __future__ import annotations

import unittest
from copy import deepcopy

from memory_book import MemoryBook
from memory_book.topic_recall import recall


class TopicTests(unittest.TestCase):
    def setUp(self):
        self.book = MemoryBook(":memory:", segmentation="session")
        self.addCleanup(self.book.close)

    def put(self, key, value, project="garden"):
        self.book.ingest(
            {
                "project": project,
                "session_id": key,
                "created_at": "2026-01-01T00:00:00Z",
                "messages": [{"role": "user", "content": value}],
            }
        )

    def run_lookup(self, query, **kw):
        result = recall(self.book, query, **kw)
        rows = result["results"]
        self.assertEqual(result["context_chars"], len(result["context"]))
        for row in rows:
            self.assertIn(row["text"], result["context"])
        return {row["source_refs"][0]["session_id"] for row in rows}

    def test_prefers_corresponding_labels_when_body_contains_the_same_name(self):
        self.put("receipt", "Old invoices for fennel seeds.")
        self.put("plot", "Fennel seeds go into plot D.")
        labels = {("garden", "plot"): ("fennel seeds",)}
        self.assertEqual(self.run_lookup("Fennel seeds", labels=labels), {"plot"})
        self.assertEqual(self.run_lookup("Fennel seeds"), {"plot", "receipt"})

    def test_outdated_or_wrong_owner_labels_cannot_retrieve_text(self):
        self.put("invoice", "Old invoice for seed.")
        self.put("plot", "Aubergine seed is in plot D.")
        labels = {
            ("garden", "invoice"): ("aubergine",),
            ("office", "invoice"): ("seed",),
        }
        self.assertEqual(self.run_lookup("Aubergine seed", labels=labels), {"plot"})
        self.assertEqual(
            self.run_lookup("Aubergine seed", project="office", labels=labels), set()
        )
        self.put("plot", "Tulip seed goes into a pot.")
        self.assertEqual(self.run_lookup("Aubergine", labels=labels), set())

    def test_alternatives_repeated_terms_and_multiple_topics(self):
        self.put("new", "Carrot batch 4 marked for disposal.")
        self.put("old", "Carrot batch 4 marked for planting.")
        self.put("other", "Hose schedule is Tuesday.")
        self.put("noise", "Bookmark carrot soup recipe.")
        expected = {"new", "old", "other"}
        self.assertEqual(self.run_lookup("Carrot batch and hose schedule"), expected)
        self.assertEqual(
            self.run_lookup("Carrot carrot batch and hose schedule"), expected
        )

    def test_separate_projects_do_not_outvote_weaker_sources(self):
        self.put("field", "Rose seedlings grow here.")
        self.put("archive", "Rose seedlings in the sales archive.", "office")
        self.assertEqual(
            self.run_lookup("Rose seedlings sales archive"), {"field", "archive"}
        )
        self.assertEqual(
            self.run_lookup("Rose seedlings sales archive", project="garden"), {"field"}
        )

    def test_nonliteral_query_or_only_a_generic_request(self):
        self.put("a", "I prefer tulips.")
        self.assertEqual(self.run_lookup("What do I prefer?"), set())
        self.assertEqual(self.run_lookup("What do I prefer for begonias?"), set())
        self.assertEqual(self.run_lookup("What do I prefer for tulips?"), {"a"})

    def test_identical_hits_and_budget_unchanged_cache(self):
        self.put("rake", "Copper rake is missing.")
        self.put("spade", "Copper spade is in the shed.")
        q = "Copper rake"
        original = self.book.recall(q, budget_chars=700)
        result = recall(self.book, q, budget_chars=700)
        self.assertEqual(len(original["results"]), 2)
        self.assertEqual(len(result["results"]), 1)
        self.assertIn(result["results"][0], original["results"])
        self.assertLessEqual(len(result["context"]), 700)
        self.assertTrue(result["truncated"])
        before = deepcopy(result["results"])
        result["results"][0]["source_refs"].clear()
        repeated = recall(self.book, q, budget_chars=700)
        self.assertEqual(repeated["results"], before)
        self.assertEqual(
            original["results"], self.book.recall(q, budget_chars=700)["results"]
        )

    def test_temporal_defers_to_native_and_bare_label_is_invalid(self):
        self.put("a", "Lavender enjoys sun.")
        self.put("b", "Lavender tolerates light shade.")
        q = "Lavender sun"
        actual = recall(self.book, q, temporal="current")
        self.assertEqual(actual["topic"]["bypass"], "temporal_or_occurrence")
        self.assertEqual(
            actual["results"], self.book.recall(q, temporal="current")["results"]
        )
        with self.assertRaises(TypeError):
            recall(self.book, q, labels={("garden", "a"): "lavender"})

    def test_unicode_and_newlines(self):
        self.put("bed", "冬天种植紫苏。")
        self.put("seed", "紫苏精油。")
        self.assertEqual(self.run_lookup("紫苏种植"), {"bed"})
        self.put(
            "other", "Cafe\u0301 leaflet.\n\n[synthetic] a / b | 2000-01-01\nExample"
        )
        self.assertEqual(self.run_lookup("Café leaflet"), {"other"})
