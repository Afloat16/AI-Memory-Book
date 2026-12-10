"""Independent synthetic development contracts for optional aspect selection.

These pottery, aquaculture, textiles and logistics examples are authored for
development. They load no benchmark, blind fixture, expected-answer corpus or
previous benchmark report. Known fact-loss and unnecessary-protection examples
are deliberate contract boundaries, not a claim of universal relevance.
"""

from copy import deepcopy
import inspect
import unittest
from unittest.mock import patch

from memory_book import MemoryBook
from memory_book.precision_recall import recall as lexical_frontier
from memory_book.selective_recall import DEFAULT_POLICY, POLICIES, VERSION, recall
from memory_book.text import estimate_tokens, identifier_terms, query_terms


def ingest(book, identity, text, *, project="morrow-pottery", task="studio"):
    return book.ingest({
        "project": project, "session_id": identity, "task_id": task,
        "title": "Workshop record", "task_title": "Workshop",
        "created_at": "2024-04-06T09:00:00Z",
        "messages": [{"role": "user", "content": text}],
    })


def identities(response):
    return [hit["source_refs"][0]["session_id"] for hit in response["results"]]


def payload(response):
    return {key: value for key, value in response.items()
            if key not in ("latency_ms", "selective", "precision")}


class SelectiveRecallTests(unittest.TestCase):
    def setUp(self):
        self.book = MemoryBook(":memory:")
        self.options = dict(project="morrow-pottery", budget_chars=6000,
                            limit=20, use_cache=False, temporal="relevance")

    def tearDown(self):
        self.book.close()

    def seed_single(self):
        ingest(self.book, "kiln", "The garnet kiln firing temperature is warm enough for this clay.")
        ingest(self.book, "poster", "The gallery temperature poster has faded.")
        ingest(self.book, "door", "The garnet kiln door is painted black.")

    def test_native_options_are_preserved_and_policy_is_explicit(self):
        native = list(inspect.signature(MemoryBook.recall).parameters.values())[1:]
        selected = list(inspect.signature(recall).parameters.values())[1:-1]
        self.assertEqual(native, selected)
        self.assertEqual(inspect.signature(recall).parameters["policy"].default, DEFAULT_POLICY)
        for invalid in ("", "unknown", None, 23, []):
            with self.subTest(policy=invalid), patch.object(self.book, "recall") as called:
                with self.assertRaises(ValueError):
                    recall(self.book, "garnet kiln", policy=invalid)
                called.assert_not_called()

    def test_single_aspect_drops_weak_overlap_in_each_segmentation(self):
        for mode in ("adaptive", "turn", "session"):
            for policy in POLICIES:
                with self.subTest(mode=mode, policy=policy), MemoryBook(":memory:", segmentation=mode) as book:
                    ingest(book, "main", "The garnet kiln firing temperature is ideal for clay.")
                    ingest(book, "noise", "The gallery temperature poster is faded.")
                    response = recall(book, "garnet kiln firing temperature", **self.options, policy=policy)
                    self.assertEqual(identities(response), ["main"])
                    self.assertEqual(response["selective"]["version"], VERSION)

    def test_compound_aspect_sources_survive_a_broad_overview(self):
        ingest(self.book, "depth", "The ulna estuary depth is shallow near the reeds.")
        ingest(self.book, "feed", "The hatchery pellet ration is small during winter.")
        ingest(self.book, "overview", "Ulna estuary depth and hatchery pellet ration appear in the briefing.")
        ingest(self.book, "noise", "A hatchery entrance sign is hanging outside.")
        query = "ulna estuary depth and hatchery pellet ration"
        old = lexical_frontier(self.book, query, **self.options)
        self.assertEqual(identities(old), ["overview"])
        for policy in POLICIES:
            selected = recall(self.book, query, **self.options, policy=policy)
            self.assertEqual(set(identities(selected)), {"depth", "feed", "overview"})
            self.assertEqual(len(selected["selective"]["query_aspects"]), 2)

    def test_different_aspect_witnesses_can_remove_shared_noise(self):
        ingest(self.book, "weft", "The serin loom weft uses linen.")
        ingest(self.book, "warp", "The serin loom warp uses hemp.")
        ingest(self.book, "noise", "The serin loom stands by a window.")
        selected = recall(self.book, "serin loom weft and serin loom warp", **self.options,
                          policy="aspect_frontier")
        self.assertEqual(set(identities(selected)), {"weft", "warp"})
        self.assertTrue(all(witness["covered_by_retained_pages"]
                            for row in selected["selective"]["removed"]
                            for witness in row["aspect_witnesses"]))

    def test_numeric_fact_guard_and_plain_policy_difference(self):
        ingest(self.book, "reading", "The talora basin salinity is 23.8 grams per litre.")
        ingest(self.book, "overview", "The talora basin salinity inspection procedure is filed in the cabinet.")
        query = "talora basin salinity inspection procedure"
        self.assertEqual(identities(recall(self.book, query, **self.options,
                                          policy="aspect_frontier")), ["overview"])
        guarded = recall(self.book, query, **self.options, policy="guarded_aspect_frontier")
        self.assertEqual(set(identities(guarded)), {"reading", "overview"})
        self.assertEqual(guarded["selective"]["protected"][0]["numerical_spellings_absent_from_frontier"], ["23.8"])

    def test_negation_guard_retains_a_short_independent_constraint(self):
        ingest(self.book, "restriction", "Mauve glazing solvent is forbidden indoors.")
        ingest(self.book, "overview", "Mauve glazing solvent cleaning procedure is printed on the noticeboard.")
        query = "mauve glazing solvent cleaning procedure"
        selected = recall(self.book, query, **self.options)
        self.assertEqual(set(identities(selected)), {"restriction", "overview"})
        self.assertTrue(selected["selective"]["protected"][0]["explicit_negation_or_withdrawal"])

    def test_numeric_guard_can_keep_irrelevant_noise(self):
        ingest(self.book, "main", "The renwick courier packing protocol uses a padded sleeve.")
        ingest(self.book, "noise", "The courier cafeteria serves 47 customers daily.")
        selected = recall(self.book, "renwick courier packing protocol", **self.options)
        self.assertIn("noise", identities(selected))
        self.assertTrue(selected["selective"]["protected"])

    def test_known_plain_word_fact_loss_remains_explicit(self):
        ingest(self.book, "answer", "The selka cabinet key is held by Maravel.")
        ingest(self.book, "overview", "The selka cabinet key custody procedure is described in the handbook.")
        selected = recall(self.book, "selka cabinet key custody procedure", **self.options)
        self.assertEqual(identities(selected), ["overview"])
        self.assertEqual(selected["selective"]["fact_validity"], "not_resolved")
        self.assertEqual(selected["selective"]["abstention"], "not_calibrated")

    def test_irrelevant_nonempty_native_does_not_become_a_proven_abstention(self):
        ingest(self.book, "nearby", "The zorian archive hallway is blue.")
        selected = recall(self.book, "zorian archive ceiling height", **self.options)
        self.assertEqual(identities(selected), ["nearby"])
        self.assertEqual(selected["selective"]["fallback"], "no_comparable_literal_evidence")

    def test_empty_and_stopword_only_queries_and_tiny_budgets(self):
        self.seed_single()
        for query, extra in (("", {}), ("the is and", {}),
                             ("garnet kiln firing temperature", {"budget_chars": 0}),
                             ("garnet kiln firing temperature", {"limit": 1})):
            options = {**self.options, **extra}
            with self.subTest(query=query, extra=extra):
                native = self.book.recall(query, **options)
                self.assertEqual(payload(recall(self.book, query, **options)), payload(native))

    def test_equal_and_incomparable_coverage_and_porter_only_hits_survive(self):
        ingest(self.book, "a", "The spindle inspection guide is stored upstairs.")
        ingest(self.book, "b", "The spindle inspection guide is stored downstairs.")
        ingest(self.book, "porter", "Spindles wear out in humid rooms.")
        for policy in POLICIES:
            response = recall(self.book, "spindle inspection guide", **self.options, policy=policy)
            self.assertEqual(set(identities(response)), {"a", "b", "porter"})
            self.assertEqual(len(response["selective"]["protected_without_literal_matches"]), 1)

    def test_scope_is_applied_before_selection_and_other_projects_do_not_dominate(self):
        first = ingest(self.book, "near", "The belora courier departure is delayed.", task="near")
        ingest(self.book, "far", "The belora courier departure schedule is published.", task="far")
        ingest(self.book, "foreign", "The belora courier departure schedule is final.", project="faraway")
        query = "belora courier departure schedule"
        for scope in ({"chapter": first["chapter_id"]}, {"session": "near"}):
            selected = recall(self.book, query, **self.options, **scope)
            self.assertEqual(identities(selected), ["near"])
        with MemoryBook(":memory:") as book:
            ingest(book, "near", "The belora courier departure is delayed.")
            ingest(book, "foreign", "The belora courier departure schedule is published.", project="faraway")
            native = book.recall(query, **{**self.options, "project": None})
            selected = recall(book, query, **{**self.options, "project": None})
            self.assertEqual(payload(selected), payload(native))

    def test_temporal_and_semantic_requests_keep_native_behavior(self):
        self.seed_single()
        for query, temporal in (("current garnet kiln firing temperature", "auto"),
                                ("garnet kiln firing temperature", "current"),
                                ("previous garnet kiln firing temperature", "auto"),
                                ("how many times garnet kiln firing temperature", "auto")):
            options = {**self.options, "temporal": temporal}
            native = self.book.recall(query, **options)
            self.assertEqual(payload(recall(self.book, query, **options)), payload(native))
        native = self.book.recall("garnet kiln", **self.options)
        with patch.object(self.book, "recall", return_value=native) as called:
            selected = recall(self.book, "garnet kiln", **self.options, semantic=True)
        self.assertTrue(called.call_args.kwargs["semantic"])
        self.assertEqual(payload(selected), payload(native))

    def test_single_native_call_preserves_payload_metadata_and_cache(self):
        self.seed_single()
        query = "garnet kiln firing temperature"
        native = self.book.recall(query, **self.options)
        untouched = deepcopy(native)
        with patch.object(self.book, "recall", return_value=native) as called:
            selected = recall(self.book, query, **self.options)
        called.assert_called_once()
        self.assertEqual(native, untouched)
        self.assertEqual(selected["revision"], native["revision"])
        self.assertEqual(selected["candidate_count"], native["candidate_count"])
        retained = {hit["id"] for hit in selected["results"]}
        self.assertEqual(selected["results"], [hit for hit in native["results"] if hit["id"] in retained])
        self.assertEqual(selected["context_chars"], len(selected["context"]))
        self.assertEqual(selected["estimated_tokens"], estimate_tokens(selected["context"]))
        selected["results"][0]["source_refs"][0]["project"] = "mutated"
        self.assertEqual(native, untouched)
        options = {**self.options, "use_cache": True}
        before = self.book.recall(query, **options)
        recall(self.book, query, **options)
        after = self.book.recall(query, **options)
        self.assertEqual(before["context"], after["context"])
        self.assertEqual(before["results"], after["results"])

    def test_character_and_exact_token_budgets_remain_hard_limits(self):
        self.seed_single()
        query = "garnet kiln firing temperature"
        for budget in (100, 220, 400, 800, 2400):
            selected = recall(self.book, query, **{**self.options, "budget_chars": budget})
            self.assertLessEqual(selected["context_chars"], budget)
        native = self.book.recall(query, **self.options)
        native.update(budget_tokens=150, tokenizer="cl100k_base",
                      tokenizer_version="synthetic-count-contract", context_tokens=140)
        for count in (70, 151):
            with patch.object(self.book, "recall", return_value=native), \
                    patch("memory_book.token_budget.TokenCounter") as counter:
                counter.return_value.count.return_value = count
                selected = recall(self.book, query, **self.options, budget_tokens=150)
            if count > 150:
                self.assertEqual(payload(selected), payload(native))
                self.assertEqual(selected["selective"]["fallback"], "exact_token_budget_guard")
            else:
                self.assertEqual(selected["context_tokens"], count)

    def test_query_token_union_and_witnesses_remain_valid(self):
        self.seed_single()
        ingest(self.book, "glaze", "The iraya glaze composition uses feldspar.")
        query = "garnet kiln firing temperature and iraya glaze composition"
        native = self.book.recall(query, **self.options)
        for policy in POLICIES:
            selected = recall(self.book, query, **self.options, policy=policy)
            qt = set(query_terms(query))
            def union(response):
                return set().union(*(qt.intersection(identifier_terms(hit["text"], query=True))
                                     for hit in response["results"]))
            self.assertEqual(union(selected), union(native))
            self.assertTrue(all(w["covered_by_retained_pages"]
                                for row in selected["selective"]["removed"]
                                for w in row["aspect_witnesses"]))

    def test_corrupt_native_context_or_cross_source_identity_fails(self):
        self.seed_single()
        native = self.book.recall("garnet kiln firing temperature", **self.options)
        corrupt = deepcopy(native)
        corrupt["context"] += "\nUncited statement."
        foreign = deepcopy(native)
        foreign["results"][0]["source_refs"].append(
            {**foreign["results"][0]["source_refs"][0], "project": "unrelated"})
        for value in (corrupt, foreign):
            with patch.object(self.book, "recall", return_value=value), self.assertRaises(ValueError):
                recall(self.book, "garnet kiln firing temperature", **self.options)


if __name__ == "__main__":
    unittest.main()
