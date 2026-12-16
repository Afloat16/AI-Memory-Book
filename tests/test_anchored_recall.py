import unittest

from memory_book import MemoryBook
from memory_book.anchored_recall import anchors, recall


class AnchoredRecallTests(unittest.TestCase):
    def setUp(self):
        self.book = MemoryBook(":memory:", segmentation="session")
        self.addCleanup(self.book.close)
        self.put("a", "Marlowe stores the velvet ribbon in a cedar cabinet.")
        self.put("b", "Bexley stores the velvet ribbon in a maple cabinet.")
        self.put("c", "MARLOWE journals are filed in the north wing.", project="other")

    def put(self, identity, text, project="records"):
        self.book.ingest(dict(project=project, session_id=identity,
                              messages=[dict(role="user", content=text)]))

    def test_does_not_remove_source_identity(self):
        question = "Where does Marlowe store the velvet ribbon?"
        original = self.book.recall(question, project="records")
        self.assertGreater(len(original["results"]), 1)
        filtered = recall(self.book, question, project="records")
        self.assertEqual(filtered["results"], [h for h in original["results"]
                                             if "Marlowe" in h["text"]])
        self.assertIn("cedar", filtered["context"])
        self.assertNotIn("maple", filtered["context"])
        self.assertEqual(filtered["context_chars"], len(filtered["context"]))
        self.assertEqual(self.book.recall(question, project="records")["context"],
                         original["context"])

    def test_missing_named_anchor_abstains_without_cross_project_lookup(self):
        question = "Where does Avalon store the velvet ribbon?"
        self.put("other_avalon", "Avalon stores the velvet ribbon in an oak cabinet.", project="other")
        self.assertTrue(self.book.recall(question, project="records")["results"])
        actual = recall(self.book, question, project="records")
        self.assertEqual(actual["results"], [])
        self.assertEqual(actual["context"], "")
        self.assertEqual(actual["literal_anchor"]["missing"], ["avalon"])
        self.assertTrue(recall(self.book, question, project="other")["context"])

    def test_more_than_one_name_retains_indirect_evidence(self):
        question = "Compare Marlowe and Bexley velvet ribbon storage"
        native = self.book.recall(question, project="records")
        self.assertEqual(recall(self.book, question, project="records")["context"], native["context"])

    def test_initial_generic_capital_and_casefold(self):
        self.assertEqual(anchors("Where is the velvet ribbon?"), ())
        self.assertEqual(anchors("Where is MARLOWE?"), ("marlowe",))
        self.assertEqual(anchors("HTTPServer configuration"), ("httpserver",))
        self.assertEqual(anchors("Tell me about Marlowe and Marlowe"), ("marlowe",))
        self.assertTrue(recall(self.book, "Where does MARLOWE store the velvet ribbon?", project="records")["context"])

    def test_no_anchors_preserves_original(self):
        question = "velvet ribbon cabinet"
        self.assertEqual(recall(self.book, question, project="records")["context"],
                         self.book.recall(question, project="records")["context"])

    def test_substring_does_not_count(self):
        self.assertEqual(recall(self.book, "Where does Marlow store velvet ribbon?", project="records")["results"], [])

    def test_occurrence_bypass(self):
        query = "List every occurrence of Marlowe velvet ribbon"
        native = self.book.recall(query, project="records")
        self.assertTrue(native["temporal"]["preserve_occurrences"])
        self.assertEqual(recall(self.book, query, project="records")["context"], native["context"])


if __name__ == "__main__":
    unittest.main()
