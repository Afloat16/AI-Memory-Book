"""Source membership and bounded semantic expansion with independent fixtures."""
from importlib.util import find_spec
import unittest

from benchmarks.dialogue_multihop import (
    Dialogue, HybridDialogue, HybridSelection, Selection, select_hybrid,
    select_turns,
)


class RecordingReranker:
    def __init__(self):
        self.calls = []

    def predict(self, question, passages):
        self.calls.append((question, tuple(passages)))
        # This fixture expresses a synonym relation missing from lexical FTS.
        # It stands in for a model, not a copy of the selector's scoring rule.
        return [8.0 if "astronomy" in question and "observatory" in text else 0.0
                for text in passages]


class FixtureEmbedding:
    def __init__(self):
        import numpy
        self.np = numpy
        self.documents = []

    def vector(self, text):
        vector = self.np.zeros(384, dtype="<f4")
        if "astronomy" in text.casefold() or "observatory" in text.casefold():
            vector[0] = 1
        else:
            vector[1] = 1
        return vector

    def encode_pages(self, pages):
        self.documents.append([dict(page) for page in pages])
        return [(page["id"], 0, 0, len(page["content"]), self.vector(page["content"]).tobytes())
                for page in pages]

    def encode_query(self, text):
        return self.np.asarray([self.vector(text)])


class ComplementaryDialogueTests(unittest.TestCase):
    def engine(self, **options):
        if find_spec("numpy") is None:
            self.skipTest("optional hybrid vector fixtures need NumPy")
        reranker, embedding = RecordingReranker(), FixtureEmbedding()
        engine = HybridDialogue(reranker, embedding, HybridSelection(**options))
        self.addCleanup(engine.close)
        return engine, reranker, embedding

    def test_dense_only_synonym_keeps_original_turn(self):
        engine, _, _ = self.engine(protected=3)
        engine.add([("Nia", "I repaired a cabinet."),
                    ("Oren", "I visited the observatory.")])
        lexical, _ = engine.candidates("astronomy")
        self.assertEqual(lexical, [])
        self.assertEqual(engine.search("astronomy", 1), [(0, 1)])
        self.assertEqual(engine.raw[engine.search("astronomy", 1)[0]],
                         ("Oren", "I visited the observatory."))

    def test_context_never_crosses_session_or_conversation(self):
        first, reranker, _ = self.engine()
        first.add([("Nia", "The observatory is open.")])
        first.add([("Oren", "I repaired a cabinet.")])
        self.assertEqual(first.search("astronomy", 2), [(0, 0), (1, 0)])
        for _, passages in reranker.calls:
            for passage in passages:
                self.assertFalse("observatory" in passage and "cabinet" in passage)
        second, other_reranker, _ = self.engine()
        second.add([("Oren", "I painted a bench.")])
        self.assertEqual(second.search("astronomy", 10), [(0, 0)])
        self.assertTrue(all("observatory" not in passage
                            for _, passages in other_reranker.calls for passage in passages))

    def test_new_session_invalidates_semantic_source_snapshot(self):
        engine, _, embedding = self.engine()
        engine.add(iter([("Nia", "I repaired a cabinet.")]))
        engine.flush()
        engine.add(iter([("Nia", "I reopened the observatory.")]))
        self.assertEqual(engine.search("astronomy", 1), [(1, 0)])
        self.assertEqual(len(embedding.documents), 2)
        self.assertEqual([page["content"] for page in embedding.documents[-1]],
                         ["Nia: I repaired a cabinet.", "Nia: I reopened the observatory."])

    def test_results_are_unique_bounded_and_query_order_independent(self):
        engine, _, _ = self.engine()
        engine.add([("Nia", f"Observatory visit number {i}.") for i in range(100)])
        expected = engine.search("astronomy", 100)
        self.assertEqual(len(expected), 10)
        self.assertEqual(len(set(expected)), 10)
        engine.search("cabinet", 2)
        self.assertEqual(engine.search("astronomy", 100), expected)
        features = engine.hybrid_features("astronomy")
        self.assertLessEqual(len(features["positions"]), 80)
        self.assertEqual(engine.search("astronomy", 0), [])

    def test_empty_conversation_does_not_call_models(self):
        engine, reranker, embedding = self.engine()
        self.assertEqual(engine.search("astronomy", 10), [])
        self.assertEqual(reranker.calls, [])
        self.assertEqual(embedding.documents, [])

    def test_extra_candidates_do_not_change_baseline_model_batches(self):
        reranker = RecordingReranker()
        engine = Dialogue(reranker)
        self.addCleanup(engine.close)
        engine.add([("Nia", f"Astronomy observatory visit number {i}.") for i in range(90)])
        forty = engine.features("astronomy", 40)
        baseline_calls = list(reranker.calls)
        reranker.calls.clear()
        eighty = engine.features("astronomy", 80)
        self.assertEqual(reranker.calls[:2], baseline_calls)
        for field in ("positions", "lexical", "own", "context"):
            self.assertEqual(forty[field], eighty[field][:40])

    def test_failed_model_or_invalid_coordinates_are_rejected(self):
        features = dict(positions=[(0, 0)], lexical=[1.0], own=[float("nan")], context=[0.0],
                        lexical_ranks=[1], dense_ranks=[1], baseline_count=1)
        with self.assertRaisesRegex(ValueError, "non-finite"):
            select_hybrid("astronomy", **features, selection=HybridSelection())
        with self.assertRaisesRegex(ValueError, "duplicate"):
            select_turns("astronomy", [(0, 0), (0, 0)], [1, 1], [0, 0], [0, 0],
                         selection=Selection())
        with self.assertRaisesRegex(ValueError, "feature lengths"):
            select_turns("astronomy", [(0, 0)], [1], [], [0], selection=None)


if __name__ == "__main__":
    unittest.main()
