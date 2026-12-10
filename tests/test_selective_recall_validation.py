"""Scorer adversarial checks use only tiny test messages, never the holdout."""
from __future__ import annotations

import copy
import unittest

from benchmarks.selective_recall_validation import (
    METHODS, aggregate, authenticated_ranges, corpus, evaluate, overlap_size, score_case, sha,
)
from memory_book import MemoryBook


class SelectiveValidationTests(unittest.TestCase):
    def setUp(self):
        first = "Test widget label: café‑蓝.\n\n[sample] test / other | 2000-01-01"
        second = "Its test port is 174."
        source = {"project": "sandbox", "session_id": "one", "created_at": "2025-01-01T00:00:00Z",
                  "messages": [{"role": "user", "content": first},
                               {"role": "assistant", "content": second}]}
        self.case = {"id": "q", "category": "test", "project": "sandbox", "query": "test widget",
                     "answerable": True, "required_units": ["label"], "allowed_units": ["label"],
                     "budget_chars": 600, "limit": 2, "temporal": "auto"}
        self.fixture = {"schema": "selective-recall-synthetic-holdout-v1", "sources": [source],
                        "ingestion_order": ["one"], "cases": [self.case],
                        "units": [{"id": "label", "session_id": "one", "message_index": 0,
                                   "start": 0, "end": len(first), "text_sha256": sha(first.encode())}]}
        self.data = corpus(self.fixture)
        book = MemoryBook(":memory:", cache_size=0)
        self.addCleanup(book.close)
        book.ingest(source)
        self.response = book.recall("test widget", project="sandbox", budget_chars=600, limit=2, use_cache=False)
        self.pages = {hit["id"]: book.read(hit["id"]) for hit in self.response["results"]}

    def score(self, response):
        return score_case(self.case, {"response": response}, self.pages, self.data)

    def test_message_annotations_are_distinct_from_role_prefixes_and_citation_lookalikes(self):
        row = self.score(self.response)
        self.assertTrue(row["fidelity_ok"], row["violations"])
        self.assertTrue(row["complete"])
        self.assertEqual(len(row["source_message_citations"]), 2)
        self.assertEqual(row["non_gold_citations"], [{"session_id": "one", "message_index": 1}])

    def test_source_and_context_forgery_get_no_credit(self):
        for mutation in ("same_length", "uncited_suffix", "reference", "breadcrumb", "count", "budget"):
            with self.subTest(mutation=mutation):
                response = copy.deepcopy(self.response)
                hit = response["results"][0]
                if mutation == "same_length":
                    hit["text"] = hit["text"].replace("蓝", "黄")
                    response["context"] = response["context"].replace("蓝", "黄")
                elif mutation == "uncited_suffix":
                    response["context"] += "uncited"
                    response["context_chars"] = len(response["context"])
                elif mutation == "reference":
                    hit["source_refs"][0]["turn_start"] += 1
                elif mutation == "breadcrumb":
                    hit["breadcrumb"][0]["id"] = "Sandbox"
                elif mutation == "count":
                    response["context_chars"] -= 1
                else:
                    response["budget_chars"] = 1
                    self.case["budget_chars"] = 1
                row = self.score(response)
                self.assertFalse(row["fidelity_ok"])
                self.assertEqual(row["full_units"], 0)
                self.assertFalse(row["complete"])

    def test_context_and_claimed_page_cannot_collude_against_original(self):
        page = next(iter(self.pages.values()))
        page["content"] = page["content"].replace("蓝", "白")
        self.response["context"] = self.response["context"].replace("蓝", "白")
        self.response["results"][0]["text"] = self.response["results"][0]["text"].replace("蓝", "白")
        with self.assertRaisesRegex(ValueError, "original"):
            authenticated_ranges(self.case, self.response, self.pages, self.data)

    def test_uppercase_project_or_partial_coverage_does_not_pass(self):
        self.case["project"] = "Sandbox"
        self.assertFalse(self.score(self.response)["fidelity_ok"])
        self.assertEqual(overlap_size([(0, 5), (1, 5), (6, 9)], 2, 8), 5)
        self.assertEqual(overlap_size([(0, 5), (1, 5), (5, 9)], 2, 8), 6)

    def test_invalid_gold_or_missing_raw_cases_rejected(self):
        fixture = copy.deepcopy(self.fixture)
        fixture["units"][0]["text_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "digest"):
            corpus(fixture)
        entries = [{"method": method, "case_id": "q", "response": self.response} for method in METHODS]
        with self.assertRaisesRegex(ValueError, "missing"):
            evaluate(self.fixture, self.pages, entries[:-1])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            evaluate(self.fixture, self.pages, entries + entries[-1:])

    def test_exceptions_remain_misses_and_cannot_create_false_abstention(self):
        answerable = score_case(self.case, {"error": "test error"}, self.pages, self.data)
        absent = {**self.case, "id": "absent", "answerable": False, "required_units": [], "allowed_units": []}
        failed = score_case(absent, {"error": "test error"}, self.pages, self.data)
        empty = {**self.response, "context": "", "context_chars": 0, "results": []}
        actual = score_case(absent, {"response": empty}, self.pages, self.data)
        summary = aggregate([answerable, failed, actual])
        self.assertEqual(summary["required_source_units"], 1)
        self.assertEqual(summary["source_recall"], 0)
        self.assertEqual(summary["fidelity_failures"], 2)
        self.assertEqual(summary["abstention_rate"], 0.5)


if __name__ == "__main__":
    unittest.main()
