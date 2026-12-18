"""Compact lookup is optional and may only drop visible redundant snippets."""

import unittest

from memory_book.topic_catalog import TopicCatalog


def source(sid, text, date=None):
    return {
        "project": "lab",
        "session_id": sid,
        "created_at": date,
        "messages": [{"role": "user", "content": text}],
    }


class CompactCatalogTests(unittest.TestCase):
    def setUp(self):
        self.book = TopicCatalog("lab")
        self.addCleanup(self.book.close)

    def lookup(self, query, **options):
        return self.book.recall(query, current=True, compact=True, **options)

    def test_single_literal_redirect_is_optional_reversible_and_atomic(self):
        entry = source("idx", "yard_key means Red Cedar")
        query = "How tall is YARD_KEY?"
        self.book.ingest(entry, topic="yard_key", role="index", redirect_to="Red_Cedar")
        self.assertEqual(query, self.lookup(query)["lookup_query"])
        self.book.ingest(source("tree", "Red Cedar is tall."), topic="Red Cedar")
        self.assertIn("yard_key means", self.book.recall(query)["context"])
        self.assertEqual("How tall is Red Cedar?", self.lookup(query)["lookup_query"])
        self.assertIn("Red Cedar is tall", self.lookup(query)["context"])
        for other in ("yard_key.txt", "my_yard_key", "yard_key:old"):
            self.assertEqual(other, self.lookup(other)["lookup_query"])
        with self.assertRaises(ValueError):
            self.book.ingest(entry, role="index", topic="yard_key", redirect_to="*")
        self.assertIn("Red Cedar", self.lookup(query)["lookup_query"])
        self.book.ingest(source("idx2", "yard_key means Pine"), role="index",
                         topic="yard_key", redirect_to="Pine")
        self.assertEqual(query, self.lookup(query)["lookup_query"])
        self.book.forget("idx2")
        self.assertIn("Red Cedar", self.lookup(query)["lookup_query"])
        self.book.ingest(entry, role="index", topic="yard_key")
        self.assertEqual(query, self.lookup(query)["lookup_query"])

    def test_compaction_needs_visible_corroboration_and_keeps_raw_history(self):
        self.book.ingest(source("a", "Parade rehearsal schedule is daily."), topic="Parade")
        self.book.ingest(source("b", "Parade artists have daily rehearsals in the park.",
                                "2025-06-10"), topic="Parade")
        query = "Parade rehearsal schedule"
        before = self.book.records()
        direct = self.book.recall(query, current=True)
        self.assertIn("[undated]", direct["context"])
        compact = self.lookup(query)
        self.assertEqual(1, len(compact["overlap_sources"]))
        removed, witness = next(iter(compact["overlap_sources"].items()))
        self.assertIn(witness, [r["id"] for r in compact["results"]])
        self.assertEqual("field_value_overlap", compact["catalog_exclusions"][removed])
        self.assertIn("field_value_overlap", compact["catalog_exclusions"].values())
        self.assertIn("daily rehearsals", compact["context"])
        self.assertNotIn("[undated]", compact["context"])
        self.assertEqual(len(compact["context"]), compact["context_chars"])
        self.assertEqual(before, self.book.records())
        self.assertIn("[undated]", self.lookup(query, limit=1)["context"])
        self.book.forget("b")
        self.assertIn("[undated]", self.lookup(query)["context"])

    def test_conflicts_negation_and_different_subjects_stay_visible(self):
        self.book.ingest(source("a", "Parade rehearsal schedule is daily."), topic="Parade")
        for text, topic in [
            ("Parade has weekly rehearsals at the gym.", "Parade"),
            ("Parade has no daily rehearsals at the gym.", "Parade"),
            ("Parade artists have daily rehearsals in the park.", "Circus"),
            ("Parade artists have daily banquets in the park.", "Parade"),
        ]:
            with self.subTest(text=text, topic=topic):
                self.book.ingest(source("b", text, "2025-06-10"), topic=topic)
                answer = self.lookup("Parade rehearsal schedule")
                self.assertIn("[undated]", answer["context"])
                self.assertNotIn("field_value_overlap", answer["catalog_exclusions"].values())

    def test_requires_scoped_current_and_explicit_index_metadata(self):
        with self.assertRaises(ValueError):
            self.book.recall("Red Cedar", compact=True)
        with self.assertRaises(ValueError):
            self.lookup("Red Cedar", scoped=False)
        with self.assertRaises(ValueError):
            self.book.ingest(source("a", "cedar"), topic="cedar", redirect_to="Red Cedar")

    def test_metadata_round_trip_and_unrouted_duplicate(self):
        self.book.ingest(source("s", "Elm is tall."), topic="Elm")
        self.book.ingest(source("i", "Pointer"), topic="tree", role="index", redirect_to="Elm")
        self.assertEqual(self.book.source("i")["catalog"]["redirect_to"], "Elm")
        exports = {r["session_id"]: r["catalog"] for r in self.book.records()}
        self.assertNotIn("redirect_to", exports["s"])
        self.assertEqual("Elm", exports["i"]["redirect_to"])
        self.book.ingest(source("j", "Other"), topic="tree", role="index")
        self.assertEqual("tree", self.lookup("tree")["lookup_query"])
        self.book.forget("j")
        self.assertEqual("Elm", self.lookup("tree")["lookup_query"])
        self.book.ingest(source("i", "Pointer"), topic="tree", role="index")
        self.assertNotIn("redirect_to", self.book.source("i")["catalog"])
        self.assertEqual("tree", self.lookup("tree")["lookup_query"])
        with self.assertRaises(TypeError):
            self.book.recall("tree", compact="false")
