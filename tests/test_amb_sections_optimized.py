"""Differential source/receipt contracts for sharing the guarded ranking.

Uses newly authored source text and the frozen implementation as an oracle;
no public benchmark question, answer, annotation or score is needed.
"""
from copy import deepcopy
from importlib.util import find_spec
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

DEPENDENCIES = bool(find_spec("memory_bench") and find_spec("tiktoken"))
if DEPENDENCIES:
    from memory_bench.memory import ai_memory_book_sections_guard_core as frozen
    from memory_bench.memory.ai_memory_book_sections_guarded import AIMemoryBookSectionsGuardedProvider
    from benchmarks import amb_sections_optimized_core as optimized
    from benchmarks.amb_sections_optimized_provider import AIMemoryBookSectionsOptimizedProvider
    from memory_bench.models import Document
    from memory_book.token_budget import TokenCounter


@unittest.skipUnless(DEPENDENCIES, "install AMB with guarded/optimized adapters and tokens")
class SharedRankingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.counter = TokenCounter("cl100k_base")

    def compare(self, text, index, question, k, budget):
        expected = frozen.windows(text, index, question, k, budget, self.counter)
        actual = optimized.windows(text, index, question, k, budget, self.counter)
        self.assertEqual(expected, actual)
        spans, audit = actual
        self.assertLessEqual(len(spans), k)
        self.assertLessEqual(self.counter.count("\n\n".join(text[a:b] for a, b in spans)), budget)
        ordered = sorted(spans)
        self.assertTrue(all(0 <= a < b <= len(text) for a, b in spans))
        self.assertTrue(all(b <= c for (_, b), (c, _) in zip(ordered, ordered[1:])))
        for item in audit["query_anchor_occurrences"]:
            self.assertEqual(item["retained"], frozen.contained(item["start"], item["end"],
                                                               audit["adaptive_spans"]))
        return actual

    def test_exact_receipts_across_source_and_budget_edges(self):
        texts = [
            "", " \n\t " * 100,
            "Waterlily 🌼 水 café contract. Retain 1,200 logs for 12.5% of inspections. " * 31,
            ('Section 2.1 Archive Operations.\n"Registry" means a dated original record. '
             'Auditors inspect retained ledgers in the ordinary course of operations.\n') * 29,
            "One\nTwo\nThree\nFour\nFive\n" * 45,
        ]
        queries = ("Which records are stored for an auditor?", "Define registry at 12.5% and 1,200.",
                   "Qzxflib unrealisticallyworded terms")
        for text in texts:
            index = frozen.previous._index(text, self.counter)
            before = deepcopy(index)
            for question in queries:
                for k in (0, 1, 3, 5, 50):
                    for budget in (0, 1, 2, 9, 41, 192, 4096):
                        with self.subTest(source=text[:24], question=question, k=k, budget=budget):
                            self.compare(text, index, question, k, budget)
            self.assertEqual(index, before)

    def test_near_ties_duplicates_and_density_boundaries_keep_float_order(self):
        text = "alpha beta gamma. " * 480
        index = frozen.previous._index(text, self.counter)
        scores = [(1.0, 80), (math.nextafter(1.0, 2.0), 160), (1.0, 160),
                  (1e-15, 240), (1e15, 320), (math.nextafter(1e15, 0.0), 400),
                  (0.0, 480), (1.0, 560)]
        with patch.object(frozen.previous, "_scores", return_value=scores):
            for budget in (1, 79, 80, 81, 399, 400, 401, 960, 1200):
                for k in (1, 3, 5):
                    with self.subTest(k=k, budget=budget):
                        self.compare(text, index, "alpha gamma", k, budget)

    def test_ranking_runs_once_only_when_needed(self):
        text = "Fennel workshop\nThe custodian stores dated records. " * 250
        index = frozen.previous._index(text, self.counter)
        with patch.object(frozen.previous, "_scores", wraps=frozen.previous._scores) as score:
            expected = frozen.windows(text, index, "Which logs are kept?", 5, 200, self.counter)
            self.assertEqual(score.call_count, 2)
            score.reset_mock()
            actual = optimized.windows(text, index, "Which logs are kept?", 5, 200, self.counter)
            self.assertEqual(score.call_count, 1)
            self.assertEqual(expected, actual)
            score.reset_mock()
            self.compare(text, index, "Which logs are kept?", 0, 200)
            self.compare(text, index, "Which logs are kept?", 5, len(index[0]))
            self.assertEqual(score.call_count, 0)

    def test_query_and_normalizer_history_do_not_change_outputs(self):
        text = "Thyme charter\n" + ("Logs and inspections alternate with ordinary equipment records. " * 240)
        index = frozen.previous._index(text, self.counter)
        query = "What inspection records are kept?"
        expected = self.compare(text, index, query, 5, 230)
        optimized.windows(text, index, "Define equipment calibration", 3, 175, self.counter)
        frozen.previous.baseline.PORTER.cache.clear()
        self.assertEqual(expected, optimized.windows(text, index, query, 5, 230, self.counter))
        self.assertEqual(expected, self.compare(text, index, query, 5, 230))

    def test_invalid_limits_match_frozen_failures(self):
        text = "Original text."
        index = frozen.previous._index(text, self.counter)
        for k, budget in ((True, 20), (1, True), (-1, 20), (1, -1), (1.0, 20), (1, "20")):
            for implementation in (frozen, optimized):
                with self.subTest(implementation=implementation.__name__, k=k, budget=budget):
                    with self.assertRaisesRegex(ValueError, "Nonnegative integer limits required"):
                        implementation.windows(text, index, "original", k, budget, self.counter)

    def providers(self, documents):
        providers = []
        for cls in (AIMemoryBookSectionsGuardedProvider, AIMemoryBookSectionsOptimizedProvider):
            directory = tempfile.TemporaryDirectory()
            self.addCleanup(directory.cleanup)
            provider = cls()
            provider.prepare(Path(directory.name))
            provider.ingest(documents)
            providers.append(provider)
        return providers

    def compare_providers(self, providers, query, **options):
        expected_hits, expected_raw = providers[0].retrieve(query, **options)
        actual_hits, actual_raw = providers[1].retrieve(query, **options)
        self.assertEqual(expected_hits, actual_hits)
        expected_raw.pop("adapter_version")
        actual_raw.pop("adapter_version")
        self.assertEqual(expected_raw, actual_raw)
        return actual_hits, actual_raw

    def test_actual_provider_scopes_sources_and_preserves_repeated_queries(self):
        documents = [
            Document("opaque", "Lavender register\n" + "Staff retain dated ledgers for seven weeks. " * 200, user_id="A"),
            Document("opaque", "Lavender register\n" + "Staff discard dated ledgers every dusk. " * 200, user_id="B"),
        ]
        providers = self.providers(documents)
        for user in ("A", "B", "missing", None):
            for k, budget in ((0, 192), (1, 1), (3, 250), (5, 4096)):
                with self.subTest(user=user, k=k, budget=budget):
                    hits, _ = self.compare_providers(providers, "Lavender; What records are kept?", user_id=user,
                                                     k=k, filters={"max_tokens": budget})
                    self.assertTrue(all(hit.user_id == user for hit in hits))
        self.compare_providers(providers, "opaque; records", user_id="A")
        self.compare_providers(providers, "Lavender; When are records discarded?", user_id="B")
        self.compare_providers(providers, "Lavender; What records are kept?", user_id="A")
        self.assertFalse(self.compare_providers(providers, "NoSuchSource; retained logs", user_id="A")[0])

    def test_actual_provider_prepare_discards_old_source_index(self):
        providers = self.providers([Document("x", "Rosemary notebook\nLogs are kept for eleven winters.")])
        self.compare_providers(providers, "Rosemary; logs")
        for provider in providers:
            directory = tempfile.TemporaryDirectory()
            self.addCleanup(directory.cleanup)
            provider.prepare(Path(directory.name))
            provider.ingest([Document("x", "Rosemary notebook\nLogs are erased after one day.")])
        hits, _ = self.compare_providers(providers, "Rosemary; logs")
        self.assertIn("one day", hits[0].content)
        self.assertNotIn("winters", hits[0].content)


if __name__ == "__main__":
    unittest.main()
