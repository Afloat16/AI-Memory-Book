"""Independent synthetic development cases for lexical-frontier-v1.

These source texts and expectations concern astronomy, farming and workshops.
They do not read external benchmark fixtures, IDs, answers or result reports.
They validate a deliberately limited lexical selection contract, including its
failure to establish truth or retain every more-specific fact. They are
development evidence, not a heldout benchmark or an external score.
"""

from __future__ import annotations

from copy import deepcopy
import inspect
import unittest
from unittest.mock import patch

from memory_book import MemoryBook
from memory_book.precision_recall import VERSION, recall
from memory_book.text import estimate_tokens, identifier_terms, query_terms


def ingest(book, session, text, *, project="observatory", task="operations"):
    return book.ingest({
        "project": project,
        "session_id": session,
        "task_id": task,
        "title": "Source note",
        "task_title": "Operations notes",
        "created_at": "2025-02-03T10:00:00Z",
        "messages": [{"role": "user", "content": text}],
    })


def seed_noise(book, project="observatory"):
    for sid, text in (
        ("calibration", "The telescope calibration schedule is Tuesday at dawn."),
        ("cafeteria", "The cafeteria cleaning schedule is Wednesday."),
        ("mount", "The telescope mounting bracket is titanium."),
    ):
        ingest(book, sid, text, project=project)


def sessions(result):
    return [hit["source_refs"][0]["session_id"] for hit in result["results"]]


def comparable(result):
    return {k: v for k, v in result.items() if k not in ("precision", "latency_ms")}


class PrecisionRecallTests(unittest.TestCase):
    def setUp(self):
        self.book = MemoryBook(":memory:")
        self.options = dict(project="observatory", budget_chars=6000,
                            limit=20, use_cache=False, temporal="relevance")

    def tearDown(self):
        self.book.close()

    def test_public_call_signature_matches_native(self):
        native = list(inspect.signature(MemoryBook.recall).parameters.values())[1:]
        selected = list(inspect.signature(recall).parameters.values())[1:]
        self.assertEqual(native, selected)

    def test_selectivity_in_all_three_segmentation_modes(self):
        for mode in ("adaptive", "turn", "session"):
            with self.subTest(segmentation=mode), MemoryBook(":memory:", segmentation=mode) as book:
                seed_noise(book)
                native = book.recall("telescope calibration schedule", **self.options)
                selected = recall(book, "telescope calibration schedule", **self.options)
                self.assertEqual(set(sessions(native)), {"calibration", "cafeteria", "mount"})
                self.assertEqual(sessions(selected), ["calibration"])
                self.assertEqual(len(selected["precision"]["removed"]), 2)
                self.assertEqual(selected["precision"]["version"], VERSION)
                self.assertLess(selected["context_chars"], native["context_chars"])

    def test_equal_coverage_and_conflicting_values_survive(self):
        ingest(self.book, "proposal-a", "The telescope calibration schedule is Tuesday.")
        ingest(self.book, "proposal-b", "The telescope calibration schedule is Thursday.")
        ingest(self.book, "denial", "The telescope calibration schedule is not approved.")
        native = self.book.recall("telescope calibration schedule", **self.options)
        selected = recall(self.book, "telescope calibration schedule", **self.options)
        self.assertEqual(comparable(selected), comparable(native))
        self.assertEqual(set(sessions(selected)), {"proposal-a", "proposal-b", "denial"})
        self.assertEqual(selected["precision"]["fact_validity"], "not_resolved")

    def test_incomparable_facets_survive_without_union_losing_terms(self):
        ingest(self.book, "weather", "The observatory weather report predicts fog.")
        ingest(self.book, "irrigation", "The orchard irrigation valve opens at sunset.")
        ingest(self.book, "noise", "Coastal weather interferes with ferry travel.")
        query = "observatory weather and orchard irrigation"
        native = self.book.recall(query, **self.options)
        selected = recall(self.book, query, **self.options)
        self.assertEqual(set(sessions(selected)), {"weather", "irrigation"})
        qt = set(query_terms(query))
        def observed(result):
            return set().union(*(qt.intersection(identifier_terms(hit["text"], query=True))
                                 for hit in result["results"]))
        self.assertEqual(observed(selected), observed(native))

    def test_porter_only_literal_empty_hit_is_protected(self):
        ingest(self.book, "literal", "The harvest schedule is Tuesday.")
        ingest(self.book, "inflected", "The harvests finish during autumn.")
        ingest(self.book, "noise", "The cafeteria schedule is posted by the door.")
        native = self.book.recall("harvest schedule", **self.options)
        self.assertIn("inflected", sessions(native))
        selected = recall(self.book, "harvest schedule", **self.options)
        self.assertEqual(set(sessions(selected)), {"literal", "inflected"})
        protected = selected["precision"]["protected_without_literal_matches"]
        self.assertEqual(len(protected), 1)
        self.assertEqual(next(h["source_refs"][0]["session_id"]
                              for h in selected["results"] if h["id"] == protected[0]), "inflected")

    def test_scores_order_spans_and_complete_context_blocks_are_preserved(self):
        seed_noise(self.book)
        ingest(self.book, "second", "The telescope calibration schedule is pending review.")
        native = self.book.recall("telescope calibration schedule", **self.options)
        with patch.object(self.book, "recall", return_value=native) as called:
            selected = recall(self.book, "telescope calibration schedule", **self.options)
        self.assertEqual(called.call_count, 1)
        ids = {h["id"] for h in selected["results"]}
        self.assertEqual(selected["results"], [h for h in native["results"] if h["id"] in ids])
        self.assertEqual(selected["revision"], native["revision"])
        self.assertEqual(selected["candidate_count"], native["candidate_count"])
        self.assertEqual(selected["context_chars"], len(selected["context"]))
        self.assertEqual(selected["estimated_tokens"], estimate_tokens(selected["context"]))
        self.assertNotIn("cafeteria", selected["context"])
        self.assertNotIn("titanium", selected["context"])
        # Caller mutations cannot corrupt a cached native payload or its refs.
        selected["results"][0]["source_refs"][0]["project"] = "changed"
        self.assertEqual(native["results"][0]["source_refs"][0]["project"], "observatory")
        self.assertNotIn("precision", native)

    def test_requested_scope_is_applied_by_native_before_selection(self):
        first = ingest(self.book, "north", "The telescope schedule is Tuesday.", task="north")
        ingest(self.book, "south", "The telescope calibration schedule is Thursday.", task="south")
        ingest(self.book, "other", "The telescope calibration schedule is Friday.", project="other")
        for scope in ({"chapter": first["chapter_id"]}, {"session": "north"}):
            with self.subTest(scope=scope):
                selected = recall(self.book, "telescope calibration schedule", **self.options, **scope)
                self.assertEqual(sessions(selected), ["north"])
                self.assertTrue(all(ref["project"] == "observatory"
                                    for h in selected["results"] for ref in h["source_refs"]))

    def test_unscoped_projects_cannot_dominate_one_another(self):
        ingest(self.book, "partial", "The telescope schedule is Tuesday.", project="north")
        ingest(self.book, "complete", "The telescope calibration schedule is Thursday.", project="south")
        options = {**self.options, "project": None}
        native = self.book.recall("telescope calibration schedule", **options)
        selected = recall(self.book, "telescope calibration schedule", **options)
        self.assertEqual(comparable(selected), comparable(native))
        self.assertEqual(set(sessions(selected)), {"partial", "complete"})

    def test_header_names_do_not_supply_lexical_support(self):
        project = "telescope calibration schedule"
        ingest(self.book, "same header", "The telescope calibration schedule is Tuesday.", project=project)
        ingest(self.book, "telescope calibration", "The cafeteria schedule is Wednesday.", project=project)
        selected = recall(self.book, "telescope calibration schedule", **{**self.options, "project": project})
        self.assertEqual(sessions(selected), ["same header"])

    def test_current_historical_and_occurrence_requests_pass_through(self):
        seed_noise(self.book)
        cases = (("current telescope calibration schedule", "auto"),
                 ("telescope calibration schedule", "current"),
                 ("previous telescope calibration schedule", "auto"),
                 ("how many times telescope calibration schedule", "auto"))
        for query, temporal in cases:
            with self.subTest(query=query, temporal=temporal):
                options = {**self.options, "temporal": temporal}
                native = self.book.recall(query, **options)
                selected = recall(self.book, query, **options)
                self.assertEqual(comparable(selected), comparable(native))
                self.assertEqual(selected["precision"]["fallback"], "temporal_or_occurrence_request")

    def test_semantic_request_is_forwarded_and_not_lexically_pruned(self):
        seed_noise(self.book)
        native = self.book.recall("telescope calibration schedule", **self.options)
        with patch.object(self.book, "recall", return_value=native) as called:
            selected = recall(self.book, "telescope calibration schedule", **self.options, semantic=True)
        self.assertTrue(called.call_args.kwargs["semantic"])
        self.assertEqual(comparable(selected), comparable(native))
        self.assertEqual(selected["precision"]["fallback"], "semantic_request")

    def test_no_matches_zero_budget_and_one_result_keep_native_contract(self):
        seed_noise(self.book)
        for query, extra in (("unrecorded zeppelin", {}),
                             ("telescope calibration schedule", {"budget_chars": 0}),
                             ("telescope calibration schedule", {"limit": 1}),
                             ("", {})):
            with self.subTest(query=query, extra=extra):
                options = {**self.options, **extra}
                native = self.book.recall(query, **options)
                selected = recall(self.book, query, **options)
                self.assertEqual(comparable(selected), comparable(native))

    def test_small_character_budgets_never_grow_or_repack_evidence(self):
        seed_noise(self.book)
        for budget in (100, 220, 400, 800, 2400):
            with self.subTest(budget=budget):
                options = {**self.options, "budget_chars": budget}
                native = self.book.recall("telescope calibration schedule", **options)
                selected = recall(self.book, "telescope calibration schedule", **options)
                self.assertLessEqual(selected["context_chars"], native["context_chars"])
                self.assertLessEqual(selected["context_chars"], budget)
                original = {h["id"]: h for h in native["results"]}
                self.assertTrue(all(h == original[h["id"]] for h in selected["results"]))

    def test_exact_token_count_is_recomputed_and_unsafe_join_falls_back(self):
        seed_noise(self.book)
        native = self.book.recall("telescope calibration schedule", **self.options)
        native.update(budget_tokens=100, tokenizer="cl100k_base",
                      tokenizer_version="synthetic-count-contract", context_tokens=90)
        for recounted, fallback in ((45, None), (101, "exact_token_budget_guard")):
            with self.subTest(recounted=recounted):
                with patch.object(self.book, "recall", return_value=native), \
                        patch("memory_book.token_budget.TokenCounter") as counter:
                    counter.return_value.count.return_value = recounted
                    selected = recall(self.book, "telescope calibration schedule", **self.options,
                                      budget_tokens=100)
                counter.assert_called_once_with("cl100k_base")
                self.assertEqual(selected["precision"]["fallback"], fallback)
                if fallback:
                    self.assertEqual(comparable(selected), comparable(native))
                else:
                    counter.return_value.count.assert_called_once_with(selected["context"])
                    self.assertEqual(selected["context_tokens"], 45)

    def test_native_cache_and_default_behavior_remain_unchanged(self):
        seed_noise(self.book)
        options = {**self.options, "use_cache": True}
        before = self.book.recall("telescope calibration schedule", **options)
        selected = recall(self.book, "telescope calibration schedule", **options)
        after = self.book.recall("telescope calibration schedule", **options)
        self.assertTrue(selected["cache_hit"])
        self.assertEqual(before["results"], after["results"])
        self.assertEqual(before["context"], after["context"])
        self.assertEqual(len(after["results"]), 3)
        self.assertNotIn("precision", after)

    def test_malformed_context_or_cross_source_identity_fails_explicitly(self):
        seed_noise(self.book)
        native = self.book.recall("telescope calibration schedule", **self.options)
        broken_context = deepcopy(native)
        broken_context["context"] += "\nAn uncited extra assertion."
        broken_ref = deepcopy(native)
        broken_ref["results"][0]["source_refs"].append(
            {**broken_ref["results"][0]["source_refs"][0], "project": "another-project"})
        for corrupted in (broken_context, broken_ref):
            with self.subTest(corrupted=corrupted is broken_context):
                with patch.object(self.book, "recall", return_value=corrupted):
                    with self.assertRaises(ValueError):
                        recall(self.book, "telescope calibration schedule", **self.options)

    def test_native_validation_errors_are_not_hidden(self):
        for extra in ({"limit": 0}, {"budget_chars": -1}, {"semantic": "yes"},
                      {"temporal": "invented"}, {"project": ""}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                recall(self.book, "telescope", **{**self.options, **extra})

    def test_documented_specific_fact_loss_is_not_a_truth_claim(self):
        ingest(self.book, "precise-fact", "The telescope has a cracked lens.")
        ingest(self.book, "broad-note", "The telescope calibration schedule is displayed in the lobby.")
        selected = recall(self.book, "telescope calibration schedule", **self.options)
        self.assertEqual(sessions(selected), ["broad-note"])
        self.assertEqual(selected["precision"]["fact_validity"], "not_resolved")
        self.assertTrue(selected["truncated"])


if __name__ == "__main__":
    unittest.main()
