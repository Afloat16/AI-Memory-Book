"""Synthetic hybrid transfer contracts; no dataset questions or model download."""
import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from transfer_worker import query_once
from benchmarks.dialogue_multihop import HybridSelection
from tests.test_dialogue_multihop import FixtureEmbedding, RecordingReranker

SELECTION = HybridSelection(dense_candidates=40, context_mix=0.75, fusion_weight=0, protected=5, neighbor_penalty=0)


def message(text, speaker="User"):
    return {"speaker": speaker, "text": text}


class FrozenTransferContract(unittest.TestCase):
    def setUp(self):
        self.reranker, self.embedding = RecordingReranker(), FixtureEmbedding()

    def run_query(self, query):
        return query_once(query, self.reranker, self.embedding, SELECTION)

    def test_exact_frozen_selection_is_used_for_small_corpus(self):
        row = self.run_query({"question": "astronomy", "sessions": [[message("cabinet"), message("observatory")]]})
        self.assertEqual(row["effectiveCap"], 1)
        self.assertEqual(row["coordinates"], [[0, 1]])
        self.assertEqual(row["semanticSources"], 2)

    def test_empty_and_singleton_are_retained_without_returning_corpus(self):
        for sessions, count in (([], 0), ([[]], 0), ([[message("observatory")]], 1)):
            with self.subTest(count=count):
                row = self.run_query({"question": "astronomy", "sessions": sessions})
                self.assertEqual(row["coordinates"], [])
                self.assertEqual(row["sourceMessages"], count)
                self.assertEqual(row["semanticSources"], count)
        self.assertEqual(self.reranker.calls, [])

    def test_source_coordinates_survive_empty_conversation(self):
        row = self.run_query({"question": "astronomy", "sessions": [[], [message("observatory"), message("cabinet")]]})
        self.assertEqual(row["coordinates"], [[1, 0]])

    def test_original_duplicate_messages_remain_separate(self):
        row = self.run_query({"question": "astronomy", "sessions": [[message("observatory"), message("observatory"), message("cabinet")]]})
        self.assertEqual(set(map(tuple, row["coordinates"])), {(0, 0), (0, 1)})
        self.assertEqual(row["semanticSources"], 3)

    def test_source_and_context_never_cross_fresh_question_scope(self):
        first = {"question": "astronomy", "sessions": [[message("observatory secret")], [message("cabinet")]]}
        self.run_query(first)
        for _, passages in self.reranker.calls:
            self.assertTrue(all(not ("observatory" in text and "cabinet" in text) for text in passages))
        self.reranker.calls.clear()
        second = self.run_query({"question": "astronomy", "sessions": [[message("banana"), message("orange")]]})
        self.assertEqual(second["semanticSources"], 2)
        self.assertTrue(all("observatory" not in text for _, passages in self.reranker.calls for text in passages))
        self.assertEqual([page["content"] for page in self.embedding.documents[-1]], ["User: banana", "User: orange"])

    def test_gold_and_ids_are_rejected_before_model_calls(self):
        query = {"question": "astronomy", "sessions": [[message("observatory")]]}
        for field in ("answer", "relevantIds", "category", "personId", "questionId"):
            bad = copy.deepcopy(query)
            bad[field] = "forbidden"
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "only question"):
                self.run_query(bad)
        self.assertEqual(self.reranker.calls, [])
        self.assertEqual(self.embedding.documents, [])

    def test_serial_calls_do_not_mutate_previous_source_result(self):
        query = {"question": "astronomy", "sessions": [[message("observatory"), message("cabinet"), message("orange")]]}
        first = self.run_query(query)
        calls = list(self.reranker.calls)
        self.run_query({"question": "different", "sessions": [[message("banana"), message("pear")]]})
        self.reranker.calls.clear()
        second = self.run_query(query)
        self.assertEqual(first["coordinates"], second["coordinates"])
        self.assertEqual(calls, self.reranker.calls)


if __name__ == "__main__":
    unittest.main()
