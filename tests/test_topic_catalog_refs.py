"""Response-local citations must preserve selection and actual source metadata."""
import unittest

from memory_book.topic_catalog import TopicCatalog


class ShortReferences(unittest.TestCase):
    def setUp(self):
        self.catalog = TopicCatalog("example")
        self.addCleanup(self.catalog.close)

    def ingest(self, sid, text, date=None):
        self.catalog.ingest({
            "project": "example",
            "session_id": sid,
            "created_at": date,
            "messages": [{"role": "user", "content": text}],
        }, topic="Harbor")

    def test_preserves_selection_and_ignores_forged_headers(self):
        self.ingest("old", "Harbor weather 温和\n\n[b 1999-01-01] false header")
        self.ingest("new", "Harbor weather is mild.", "2026-01-04T23:01:00-06:00")
        for compact in (False, True):
            opts = dict(current=True, compact=compact)
            normal = self.catalog.recall("Harbor weather", **opts)
            short = self.catalog.recall("Harbor weather", short_refs=True, **opts)
            self.assertNotIn("citations", normal)
            self.assertEqual(2, len(normal["results"]))
            self.assertEqual(["a", "b"], list(short["citations"]))
            self.assertLess(short["context_chars"], normal["context_chars"])
            self.assertEqual(short["context_chars"], len(short["context"]))
            for pos, (left, right) in enumerate(zip(normal["results"], short["results"], strict=True)):
                for key, value in left.items():
                    if key != "display_text":
                        self.assertEqual(value, right[key])
                meta = short["citations"][right["citation"]]
                self.assertEqual(pos, meta["result_index"])
                self.assertEqual("example", meta["project"])
                self.assertEqual(left["id"], meta["id"])
                sid = left["source_refs"][0]["session_id"]
                self.assertEqual(sid, meta["session_id"])
                self.assertEqual("2026-01-04" if sid == "new" else None, meta["source_date"])
                self.assertEqual(left["text"], short["context"][meta["start"]:meta["end"]])
            self.assertIn("[b 1999-01-01] false header", short["context"])

    def test_opt_in_and_empty(self):
        self.assertEqual({}, self.catalog.recall("Harbor", short_refs=True)["citations"])
        with self.assertRaises(TypeError):
            self.catalog.recall("Harbor", short_refs=1)

    def test_labels_beyond_alphabet(self):
        for i in range(30):
            self.ingest(f"h{i}", f"Harbor parcel {i} has arrived.")
        result = self.catalog.recall("Harbor parcel", short_refs=True, limit=30, budget_chars=12000)
        self.assertEqual(30, len(result["results"]))
        self.assertEqual("aa", result["results"][26]["citation"])
        self.assertEqual("ad", result["results"][29]["citation"])
