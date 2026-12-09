from __future__ import annotations

import copy
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

from memory_book import MemoryBook
from memory_book import evidence_pack as reference
from memory_book import evidence_pack_fast as fast
from memory_book import text


def payload(result):
    result = copy.deepcopy(result)
    result.pop("latency_ms", None)
    return result


class CompleteTurnEquivalentExecutionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.serial = 0
        self.books = []
        self.book = self.new_book()

    def tearDown(self):
        for book in reversed(self.books):
            book.close()
        self.temp.cleanup()

    def new_book(self, *, segmentation="adaptive", cls=MemoryBook):
        self.serial += 1
        book = cls(Path(self.temp.name) / f"book-{self.serial}.db",
                   segmentation=segmentation, max_page_chars=900)
        self.books.append(book)
        return book

    @staticmethod
    def ingest(book, sid, messages, project="p"):
        return book.ingest({"project": project, "session_id": sid,
                            "created_at": "2026-01-02T00:00:00Z",
                            "messages": [{"role": "user", "content": message}
                                         for message in messages]})

    def assert_equivalent(self, book, query, **options):
        options = {"project": "p", **options}
        expected = reference.recall(book, query, **options)
        actual = fast.recall(book, query, **options)
        self.assertEqual(payload(expected), payload(actual))
        self.assertLessEqual(len(actual["context"]), options.get("budget_chars", 2400))
        self.assertLessEqual(len(actual["results"]), options.get("limit", 5))
        self.assertFalse(book.db.in_transaction)
        return actual

    def split_fixture(self, book):
        self.ingest(book, "long", ["The beacon access code is QUARTZ-NEEDLE. "
                                  + "Background discussion. " * 100])
        self.ingest(book, "short", ["A beacon visitor asked about the weather."])
        pool = book.recall("beacon access code", project="p", budget_chars=100000,
                           limit=20, temporal="relevance", use_cache=False)
        self.assertEqual(pool["results"][0]["source_refs"][0]["session_id"], "long")
        return pool

    def assert_same_exception(self, book, query, error_type, **options):
        options = {"project": "p", **options}
        errors = []
        for implementation in (reference.recall, fast.recall):
            with self.assertRaises(error_type) as caught:
                implementation(book, query, **options)
            errors.append(str(caught.exception))
            self.assertFalse(book.db.in_transaction)
        self.assertEqual(errors[0], errors[1])
        return errors[0]

    def test_all_payload_fields_across_modes_and_budget_boundaries(self):
        self.assertTrue(fast._ordinary_runtime(self.book))
        self.assertEqual(fast.VERSION, reference.VERSION)
        for mode in ("adaptive", "turn", "session"):
            book = self.new_book(segmentation=mode)
            self.ingest(book, "delivery", [
                "Mira prefers 城市自行车 🚲 for deliveries.",
                "A delivery meeting discussed bicycle storage and transfer times.",
                "Delivery receipts use HTTPParser and xml_http_request identifiers.",
                "Mira's final delivery stop is the café near the harbor.",
            ])
            self.ingest(book, "backup", ["The bicycle delivery backup route crosses the river."])
            self.ingest(book, "foreign", ["Mira delivery private foreign marker."], project="other")
            full = reference.recall(book, "Mira delivery bicycle", project="p", budget_chars=2400)
            edge = full["context_chars"]
            for budget in sorted({0, 1, 50, 90, 120, 180, 240, 400, 700, 2400,
                                  max(0, edge - 1), edge, edge + 1}):
                for limit in (1, 3):
                    with self.subTest(mode=mode, budget=budget, limit=limit):
                        result = self.assert_equivalent(book, "Mira delivery bicycle",
                                                        budget_chars=budget, limit=limit)
                        self.assertNotIn("foreign marker", result["context"])
                        for hit in result["results"]:
                            page = book.read(hit["id"], project="p", limit=100000)
                            for start, end in hit["excerpt_spans"]:
                                self.assertIn(page["content"][start:end], hit["text"])
                            self.assertTrue(all(ref["project"] == "p" for ref in hit["source_refs"]))

    def test_identifier_unicode_empty_queries_and_coverage_preserve_payload(self):
        self.ingest(self.book, "s", ["HTTPParser shares a café route with xml_http_request.",
                                     "城市自行车 🚲 route planning includes packet_v2_Reader."])
        for query in ("", "the and", "unmatchedxyz", "HTTPParser", "xml_http_request",
                      "café 城市自行车", "route and packet_v2_Reader"):
            for coverage in (False, True):
                with self.subTest(query=query, coverage=coverage):
                    self.assert_equivalent(self.book, query, coverage=coverage,
                                           candidate_limit=1, limit=3, page_prior=0.0)

    def test_slice_length_accounting_matches_render_for_merged_and_clipped_spans(self):
        page = {"content": "城市🚲abcdef\n\nxyz"}
        # Different gap widths, overlap, duplicate spans, clipping and empty
        # slices protect the budget calculation used to admit evidence.
        for spans in ([(0, 2)], [(0, 2), (2, 4)], [(0, 2), (3, 5)],
                      [(0, 2), (4, 6)], [(0, 2), (5, 7)],
                      [(1, 8), (3, 6), (1, 8)], [(-100, 2), (10, 100)],
                      [(0, 0)], []):
            with self.subTest(spans=spans):
                self.assertEqual(fast._render_length(page, spans),
                                 len(reference._render(page, spans)[0]))

    def test_split_fallback_skips_packing_tf_but_keeps_complete_payload(self):
        self.split_fixture(self.book)
        calls = []
        lexical_code = reference.identifier_terms.__code__

        def profile(frame, event, argument):
            if event == "call" and frame.f_code is lexical_code:
                caller = frame.f_back
                if caller is not None and caller.f_code.co_name == "recall":
                    calls.append(caller.f_globals.get("__name__"))

        old_profile = sys.getprofile()
        try:
            sys.setprofile(profile)
            result = self.assert_equivalent(self.book, "beacon access code", budget_chars=700, limit=2)
        finally:
            sys.setprofile(old_profile)
        self.assertEqual(result["packing"]["fallback"], "top_candidate_has_split_turn")
        self.assertIn(reference.__name__, calls)
        self.assertNotIn(fast.__name__, calls)

    def test_split_fallback_does_not_hide_later_source_mismatch(self):
        self.split_fixture(self.book)
        source = self.book.get_session("p", "short")
        source["messages"][0]["content"] = source["messages"][0]["content"].replace("weather", "feather")
        self.book.db.execute("UPDATE sessions SET raw_json=? WHERE project_id=? AND external_id=?",
                             (json.dumps(source), "p", "short"))
        error = self.assert_same_exception(self.book, "beacon access code", ValueError)
        self.assertIn("does not match the retained source turn", error)

    def test_split_fallback_does_not_hide_later_cross_project_reference(self):
        pool = self.split_fixture(self.book)
        hit = next(hit for hit in pool["results"]
                   if hit["source_refs"][0]["session_id"] == "short")
        row = self.book.db.execute("SELECT source_refs FROM pages WHERE id=?", (hit["id"],)).fetchone()
        refs = json.loads(row[0])
        refs[0]["project"] = "foreign"
        self.book.db.execute("UPDATE pages SET source_refs=? WHERE id=?",
                             (json.dumps(refs), hit["id"]))
        error = self.assert_same_exception(self.book, "beacon access code", ValueError)
        self.assertIn("crossed the requested project", error)

    def test_page_read_authorization_errors_are_not_skipped_by_pool_reuse(self):
        self.ingest(self.book, "s", ["The delivery route follows the harbor."])

        def authorize(action, table, column, database, trigger):
            if action == sqlite3.SQLITE_READ and table == "pages" and column == "question":
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        self.book.db.set_authorizer(authorize)
        try:
            self.assert_same_exception(self.book, "delivery route", sqlite3.DatabaseError)
        finally:
            self.book.db.set_authorizer(None)

    def test_oversized_session_page_and_no_turn_fits_fallbacks(self):
        book = self.new_book(segmentation="session")
        self.ingest(book, "s", ["Nebula archive retention has a very long explanation. " * 2100])
        result = self.assert_equivalent(book, "Nebula archive retention", budget_chars=300)
        self.assertEqual(result["packing"]["fallback"], "top_candidate_has_split_turn")
        self.ingest(self.book, "s", ["A complete compact delivery instruction."])
        result = self.assert_equivalent(self.book, "delivery instruction", budget_chars=1)
        self.assertEqual(result["packing"]["fallback"], "no_complete_turn_fits")

    def test_replaced_page_api_delegates_and_preserves_custom_result(self):
        self.ingest(self.book, "s", ["The delivery route follows the harbor."])
        ordinary_read = self.book.read

        def custom_read(*args, **kwargs):
            result = ordinary_read(*args, **kwargs)
            result["title"] = "custom title"
            return result

        with patch.object(self.book, "read", custom_read):
            self.assertFalse(fast._ordinary_runtime(self.book))
            with patch.object(fast, "_render_length", side_effect=AssertionError("must delegate")):
                result = self.assert_equivalent(self.book, "delivery route")
            self.assertEqual(result["results"][0]["title"], "custom title")

    def test_replaced_tokenizer_keeps_original_exception_order(self):
        self.split_fixture(self.book)
        with patch.object(reference, "identifier_terms", side_effect=RuntimeError("custom tokenizer")):
            self.assertFalse(fast._ordinary_runtime(self.book))
            self.assert_same_exception(self.book, "beacon access code", RuntimeError)

    def test_mutated_tokenizer_code_also_uses_reference_exception_order(self):
        self.split_fixture(self.book)

        def fail(text, *, query=False):
            raise RuntimeError("mutated tokenizer code")

        original_code = reference.identifier_terms.__code__
        try:
            reference.identifier_terms.__code__ = fail.__code__
            self.assertFalse(fast._ordinary_runtime(self.book))
            self.assert_same_exception(self.book, "beacon access code", RuntimeError)
        finally:
            reference.identifier_terms.__code__ = original_code

    def test_replaced_unicode_dependency_delegates(self):
        self.ingest(self.book, "s", ["The café delivery route uses 城市自行车."])
        normalize = text.unicodedata.normalize
        with patch.object(text.unicodedata, "normalize", wraps=normalize):
            self.assertFalse(fast._ordinary_runtime(self.book))
            with patch.object(fast, "_render_length", side_effect=AssertionError("must delegate")):
                self.assert_equivalent(self.book, "café delivery")

    def test_subclass_and_cache_requests_use_reference_path(self):
        class CustomBook(MemoryBook):
            pass

        custom = self.new_book(cls=CustomBook)
        self.ingest(custom, "s", ["The delivery route follows the harbor."])
        self.ingest(self.book, "s", ["The delivery route follows the harbor."])
        self.assertFalse(fast._ordinary_runtime(custom))
        # Warm both reference cache keys before comparing observable cache flags.
        reference.recall(self.book, "delivery route", project="p", use_cache=True)
        with patch.object(fast, "_render_length", side_effect=AssertionError("must delegate")):
            self.assert_equivalent(custom, "delivery route")
            self.assert_equivalent(self.book, "delivery route", use_cache=True)

    def test_invalid_arguments_keep_reference_error_type_and_message(self):
        for options in ({"project": ""}, {"temporal": "current"}, {"limit": True},
                        {"candidate_limit": 0}, {"budget_chars": -1},
                        {"page_prior": float("nan")}, {"coverage": 1}, {"use_cache": 1}):
            with self.subTest(options=options):
                self.assert_same_exception(self.book, "delivery", ValueError, **options)

    def race_result(self, implementation, *, repeat=False, during_read=False):
        book = self.new_book()
        self.ingest(book, "s", ["The beacon colour is AMBER."])
        expected_before = payload(reference.recall(book, "beacon colour", project="p"))
        writer = MemoryBook(book.path)
        self.books.append(writer)
        begins = 0
        changes = []
        callback_errors = []

        def trace(statement):
            nonlocal begins
            if statement == "BEGIN":
                begins += 1
            change = ((not changes and "SELECT p.*,pr.name" in statement) if during_read
                      else statement == "BEGIN" and begins % 2 == 0
                      and (repeat or not changes))
            if change:
                try:
                    changes.append(len(changes) + 1)
                    self.ingest(writer, "s", [f"The beacon colour is VIOLET revision {len(changes)}."])
                except Exception as error:
                    callback_errors.append(error)

        book.db.set_trace_callback(trace)
        try:
            if repeat:
                with self.assertRaisesRegex(RuntimeError, "memory changed repeatedly") as caught:
                    implementation(book, "beacon colour", project="p")
                result = str(caught.exception)
            else:
                result = payload(implementation(book, "beacon colour", project="p"))
        finally:
            book.db.set_trace_callback(None)
        self.assertFalse(callback_errors, callback_errors)
        self.assertFalse(book.db.in_transaction)
        self.assertEqual(len(changes), 3 if repeat else 1)
        if during_read:
            self.assertEqual(result, expected_before)
            self.assertGreater(writer.revision, result["revision"])
        elif not repeat:
            self.assertEqual(result["revision"], writer.revision)
            self.assertIn("VIOLET", result["context"])
        return result

    def test_revision_change_between_pool_and_validation_retries_equivalently(self):
        self.assertEqual(self.race_result(reference.recall), self.race_result(fast.recall))

    def test_repeated_revision_changes_preserve_failure_and_transaction_cleanup(self):
        self.assertEqual(self.race_result(reference.recall, repeat=True),
                         self.race_result(fast.recall, repeat=True))

    def test_source_reads_stay_in_snapshot_during_concurrent_commit(self):
        self.assertEqual(self.race_result(reference.recall, during_read=True),
                         self.race_result(fast.recall, during_read=True))


if __name__ == "__main__":
    unittest.main()
