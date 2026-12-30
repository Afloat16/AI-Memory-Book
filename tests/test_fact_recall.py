import unittest

from memory_book import MemoryBook
from memory_book.fact_recall import recall
from memory_book.text import estimate_tokens


class FactRecallTests(unittest.TestCase):
    def setUp(self):
        self.book = MemoryBook(":memory:")
        self.addCleanup(self.book.close)

    def put(self, sid, text, day=1, project="ops", reply=None):
        messages = [{"role": "user", "content": text}]
        if reply:
            messages.append({"role": "assistant", "content": reply})
        self.book.ingest({"project": project, "session_id": sid, "messages": messages,
                          "created_at": f"2026-03-{day:02d}"})

    def read(self, query, **options):
        return recall(self.book, query, project="ops", **options)

    def test_updates_across_spellings_preserve_native_provenance(self):
        self.put("v3", "Ocean Palm lead is now Beth Akers.", 3)
        self.put("v1", "Ocean Palm lead: Mila Peach.")
        self.put("v2", "Ocean Palm lead = Dorothy Lake.", 2)
        self.put("near", "Ocean Pine lead is John Frost.", 4)
        self.put("other", "Ocean Palm lead = Eric Pine.", 5, "sales")
        query = "Who is the Ocean Palm lead?"
        before = self.book.recall(query, project="ops")
        result = self.read(query)
        self.assertEqual(result["results"], [
            h for h in before["results"] if h["source_refs"][0]["session_id"] == "v3"])
        self.assertIn("Beth Akers", result["context"])
        self.assertEqual(result["context_chars"], len(result["context"]))
        self.assertEqual(result["estimated_tokens"], estimate_tokens(result["context"]))
        self.assertEqual(before["context"], self.book.recall(query, project="ops")["context"])
        self.assertEqual(result["context"], self.read(query)["context"])
        self.assertTrue(self.read(query)["cache_hit"])
        self.assertTrue(self.book.delete_session("ops", "v3"))
        self.assertIn("Dorothy Lake", self.read(query)["context"])
        self.assertIn("Mila Peach", self.read(query, session="v1")["context"])

    def test_ties_are_atomic_and_equal_values_collapse(self):
        self.put("a", "Quarry lead: Harriet King.")
        self.put("b", "Quarry lead = Harriet King.")
        self.put("c", "Quarry lead: Will Craft.")
        query = "Who is the Quarry lead?"
        full = self.read(query)
        self.assertEqual(len(full["results"]), 2)
        self.assertIn("Will Craft", full["context"])
        self.assertEqual(full["context"].count("Harriet King"), 1)
        for options in ({"limit": 1}, {"budget_chars": full["context_chars"] - 1}):
            result = self.read(query, **options)
            self.assertEqual(result["context"], "")
            self.assertEqual(result["fact_selection"]["status"], "partial_conflict")

    def test_small_caps_never_return_a_shorter_stale_value(self):
        self.put("old", "Quarry owner: Jo.")
        self.put("new", "Quarry owner: Maria Alexandra De La Rosa.", 2)
        query = "Who is the Quarry owner?"
        new = self.read(query, limit=1)
        self.assertIn("Maria Alexandra", new["context"])
        size = new["context_chars"]
        self.assertEqual(self.read(query, budget_chars=size)["context"], new["context"])
        self.assertEqual(self.read(query, budget_chars=size - 1)["context"], "")
        self.assertEqual(self.read(query, budget_chars=0)["results"], [])

    def test_literal_phrase_and_identifier_require_whole_evidence(self):
        self.put("a", "Ivory Point owner = Bea Tate.")
        self.put("b", "Moss Bay owner = Dale Lee.")
        self.put("c", "cache.layer.local owner = Zoe Key.")
        for subject in ("Ivory Bay", '"moss point"', "cache.layer", "cache_layer"):
            with self.subTest(subject=subject):
                self.assertEqual(self.read(f"Who is the {subject} owner?")["context"], "")
        self.assertIn("Zoe Key", self.read("Who is the cache.layer.local owner?")["context"])
        query = "Who owns Ivory Point and Moss Bay?"
        self.assertIn("Dale Lee", self.read(query)["context"])
        self.assertIn("Bea Tate", self.read(query)["context"])
        self.assertEqual(self.read(query, limit=1)["context"], "")

    def test_different_scopes_and_non_declarations_survive(self):
        self.put("a", "Cedar west gate: green lane.")
        self.put("b", "Cedar east gate: gold lane.", 2)
        self.put("c", "Cedar west gate is not red.", 3)
        self.put("d", "Cedar west gate: maybe purple.", 4)
        self.put("e", "Cedar west gate: blue lane.\nCheck at noon.", 5)
        self.put("f", "Cedar west gate: orange lane.", 6, reply="Suggestion only.")
        result = self.read("Which Cedar gate?", limit=10)
        self.assertEqual(len(result["results"]), 6)
        self.assertIn("green lane", result["context"])
        self.assertIn("gold lane", result["context"])

    def test_chinese_assignments(self):
        self.put("v1", "档案位置：南库。")
        self.put("v2", "档案位置改为北库。", 2)
        result = self.read("档案位置是什么？")
        self.assertIn("北库", result["context"])
        self.assertNotIn("南库", result["context"])
        self.assertIn("南库", self.read("历史档案位置")["context"])

    def test_history_relevance_and_unscoped_bypass(self):
        self.put("v1", "Tide room: north wing.")
        self.put("v2", "Tide room: south wing.", 2)
        for query, options in (("Previous Tide room", {}), ("Compare Tide room", {}),
                               ("Each occurrence of Tide room", {}),
                               ("Tide room", {"temporal": "relevance"}),
                               ("Tide room", {"strategy": "flat"})):
            native = self.book.recall(query, project="ops", **options)
            result = self.read(query, **options)
            self.assertEqual(native["context"], result["context"])
            self.assertNotIn("fact_selection", result)
        self.assertIn("north wing", recall(self.book, "Tide room")["context"])

    def test_invalid_options_do_not_become_valid_by_pool_expansion(self):
        for options in ({"limit": 0}, {"limit": 51}, {"limit": True}, {"budget_chars": -1},
                        {"budget_chars": False}, {"budget_chars": 100001}):
            with self.assertRaises(ValueError):
                self.read("Who is the owner?", **options)

    def test_native_conflict_remains_atomic_outside_user_grammar(self):
        for n in (12, 14):
            self.book.ingest(dict(
                project="ops", session_id=str(n), task_id="cfg", title="Config",
                task_title="Config", created_at="2026-03-02",
                messages=[{"role": "assistant", "content": f"Production wait_limit={n}."}]))
        result = self.read("current production wait_limit", limit=1)
        self.assertEqual(result["temporal"]["evidence_assessment"]["status"], "potential_conflict")
        self.assertEqual(result["fact_selection"]["status"], "partial_conflict")
        self.assertEqual(result["context"], "")

    def test_do_not_promote_a_short_assignment_over_a_revocation(self):
        self.put("old", "Production wait_limit=12.")
        self.put("new", "Production wait_limit remains on the review agenda. "
                 "The previous value was revoked. No new value was selected. "
                 + "production wait_limit review. " * 12, 2)
        query = "current production wait_limit"
        self.assertIn("revoked", self.read(query, limit=1)["context"])
        self.assertEqual(self.read(query, budget_chars=180)["context"], "")
