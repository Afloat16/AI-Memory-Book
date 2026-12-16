import unittest

from memory_book.current_snapshot import recall
from memory_book import MemoryBook
from memory_book.text import estimate_tokens


class CurrentSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.book = MemoryBook(":memory:", segmentation="session")
        self.addCleanup(self.book.close)

    def put(self, sid, text, day=1, reply=None, project="team"):
        messages = [{"role": "user", "content": text}]
        if reply:
            messages.append({"role": "assistant", "content": reply})
        self.book.ingest(dict(project=project, session_id=sid,
                              created_at=f"2025-04-{day:02d}", messages=messages))

    def read(self, query, **options):
        return recall(self.book, query, project="team", **options)

    def test_latest_with_stable_citations_and_unchanged_archive(self):
        self.put("b", "The Barn mode is yellow.", 3)
        self.put("a", "The Barn mode is green.")
        self.put("c", "The Barn key is violet.", 2)
        query = "What is the Barn mode?"
        before = self.book.recall(query, project="team")
        self.assertIn("green", before["context"])
        result = self.read(query)
        self.assertEqual(result["results"], [h for h in before["results"] if "green" not in h["text"]])
        self.assertIn("yellow", result["context"])
        self.assertIn("violet", result["context"])
        self.assertEqual(result["context_chars"], len(result["context"]))
        self.assertEqual(result["estimated_tokens"], estimate_tokens(result["context"]))
        self.assertTrue(result["truncated"])
        self.assertEqual(self.book.recall(query, project="team")["context"], before["context"])
        self.assertTrue(self.book.delete_session("team", "b"))
        self.assertIn("green", self.read(query)["context"])

    def test_numeric_binding_and_restatement(self):
        self.put("a", "Relay channel is 17")
        self.put("b", "Relay runs on channel 23.", 2)
        self.put("c", "Relay runs on channel 23.", 3)
        result = self.read("Which channel does Relay use?")
        self.assertEqual([h["source_refs"][0]["session_id"] for h in result["results"]], ["c"])

    def test_keep_equal_time_conflicts_collapse_identical_copy(self):
        self.put("a", "Dock tier is copper.")
        self.put("b", "Dock tier is copper.")
        self.put("c", "Dock tier is silver.")
        result = self.read("Which tier is assigned to Dock?")
        self.assertEqual(result["context"].count("copper"), 1)
        self.assertIn("silver", result["context"])

    def test_keep_distinct_scopes_and_multiline_statements(self):
        self.put("a", "Hall west level is hazel.", 1)
        self.put("b", "Hall east level is black.", 2)
        self.put("c", "Hall east level is peach.\nCheck in person.", 3)
        result = self.read("What level is Hall using?")
        self.assertEqual(len(result["results"]), 3)

    def test_bypass_history_comparisons_occurrences_and_explicit_relevance(self):
        self.put("a", "Orchard gate is shut.", 1)
        self.put("b", "Orchard gate is open.", 2)
        for query in ("What was the Orchard gate?", "Previous Orchard gate",
                      "Compare Orchard gate settings", "Every occurrence of Orchard gate"):
            with self.subTest(query=query):
                self.assertEqual(self.read(query)["context"], self.book.recall(query, project="team")["context"])
        self.assertIn("shut", self.read("Orchard gate", temporal="relevance")["context"])

    def test_missing_name_still_abstains_in_past_tense(self):
        self.put("a", "Orchard motor is ready.")
        result = self.read("When was the Halcyon motor serviced?")
        self.assertEqual(result["context"], "")
        self.assertEqual(result["literal_anchor"]["missing"], ["halcyon"])

    def test_missing_or_partial_settings_are_never_joined(self):
        self.put("a", "Barge color is ultramarine.")
        self.put("b", "Barge color is " + "ochre" * 103 + ".", 2)
        result = self.read("What color is Barge?")
        self.assertIn("ultramarine", result["context"])
        self.assertIn("ochre", result["context"])

    def test_no_coalescing_across_projects(self):
        self.put("x", "Orchard gate is shut.")
        self.put("y", "Orchard gate is open.", 2, project="other")
        self.assertIn("shut", self.read("Orchard gate")["context"])
        self.assertEqual(len(recall(self.book, "Orchard gate")["results"]), 2)

    def test_retire_transition_only_with_independent_complete_version(self):
        self.put("a", "Canopy 5.6 superseded 5.5 on 2025-03-18.")
        self.put("b", "Canopy version is 5.6.1.", 2)
        query = "Which Canopy version is deployed?"
        self.assertIn("5.5", self.read(query)["context"])
        self.put("c", "The release of Canopy is 5.6.", 3)
        result = self.read(query)
        self.assertNotIn("5.5", result["context"])
        self.assertIn("5.6.", result["context"])
        self.assertIn("5.5", self.read("What did Canopy supersede?")["context"])

    def test_keep_echo_until_other_user_evidence_exists(self):
        query = "Which harbor serves Indigo?"
        self.put("a", query, 3, reply="Reserved for freight.")
        self.put("b", "Where is Indigo?", 2, reply="See the map.")
        self.assertIn("Reserved", self.read(query)["context"])
        self.put("c", "Indigo uses Port Avalon as harbor.")
        result = self.read(query)
        self.assertIn("Avalon", result["context"])
        self.assertIn("map", result["context"])
        self.assertNotIn("Reserved", result["context"])

    def test_never_filter_away_the_only_mention_of_a_requested_name(self):
        self.put("a", "Forest captain is Aster.")
        self.put("b", "Forest captain is Basil.", 2)
        result = self.read("Is Aster the Forest captain?")
        self.assertIn("Aster", result["context"])
        self.assertIn("Basil", result["context"])


if __name__ == "__main__":
    unittest.main()
