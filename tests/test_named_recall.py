import unittest

from memory_book import MemoryBook
from memory_book.named_recall import recall


class NamedRecallTests(unittest.TestCase):
    def setUp(self):
        self.book = MemoryBook(":memory:")
        self.addCleanup(self.book.close)
        self.labels = {}

    def add(self, key, text, *labels, project="garden", task="north", role="user"):
        self.book.ingest({
            "session_id": key, "project": project, "task_id": task,
            "messages": [{"role": role, "content": text}],
        })
        self.labels[project, key] = labels

    def hits(self, query, **options):
        return recall(self.book, query, project="garden",
                      labels=self.labels, **options)["results"]

    def ids(self, query, **options):
        return [r["source_refs"][0]["session_id"] for r in self.hits(query, **options)]

    def test_authorized_scope_and_roles(self):
        self.add("1", "Harvest day")
        self.add("2", "Harvest evening", task="south")
        self.add("3", "Harvest yields", project="orchard")
        self.add("4", "Harvest delayed", role="assistant")
        self.assertEqual(self.ids("harvest", task_id="north"), ["1"])
        self.assertEqual(self.ids("harvest"), ["1", "2"])
        self.assertEqual(self.ids("harvest", task_id="absent"), [])

    def test_alias_evidence_and_multiple_subjects(self):
        self.add("1", "Citrus blood orange", "blood orange", "phantom")
        self.add("2", "Blood test")
        self.add("3", "Watering drip line", "drip line")
        self.assertEqual(self.ids("Blood orange and drip line"), ["1", "3"])
        self.assertFalse(self.hits("phantom"))
        self.assertFalse(self.hits("line"))
        self.assertEqual(self.hits("drip line")[0]["score"], 1.0)

    def test_exact_precedes_edits(self):
        self.add("1", "Orchid glasshouse")
        for term in ("orhid", "orchhid", "orhcid"):
            self.assertEqual(self.hits(term)[0]["score"], 0.5)
        self.assertFalse(self.hits("orchis"))
        self.add("2", "Orhid shipment")
        self.assertEqual(self.ids("Orhid"), ["2"])
        self.add("3", "box small")
        self.assertFalse(self.hits("boox"))
        self.add("4", "line42 north")
        self.assertFalse(self.hits("line4"))

    def test_identifier_and_status(self):
        self.add("1", "winter_hours weekday-only notice")
        self.add("2", "winter_hours was replaced by a new sign")
        self.add("3", "winter_hours undecided")
        self.assertEqual(self.ids("winter hours"), ["1"])
        self.assertEqual(self.ids("weekday only"), ["1"])
        self.assertEqual(self.ids("winter"), [])

    def test_replacement_deletion_and_stale_labels(self):
        self.add("memo", "Tools pruning shears", "shears")
        self.assertEqual(self.ids("shears"), ["memo"])
        self.add("memo", "Tools spade", "shears")
        self.assertFalse(self.hits("shears"))
        self.book.delete_session("garden", "memo")
        self.assertFalse(self.hits("Tools"))

    def test_ties_limit_and_validation(self):
        self.add("a", "Lime trees")
        self.add("b", "Lime flowers")
        self.assertEqual(self.ids("lime", limit=1), ["a"])
        self.assertEqual(self.ids("lime", limit=0), [])
        self.assertEqual(self.ids("  "), [])
        for value in (-1, True):
            with self.assertRaises(ValueError):
                self.hits("lime", limit=value)
        with self.assertRaises(ValueError):
            recall(self.book, "lime", project="")
        self.labels["garden", "a"] = "trees"
        with self.assertRaises(TypeError):
            self.hits("trees")
