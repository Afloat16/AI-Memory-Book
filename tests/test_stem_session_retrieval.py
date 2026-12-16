"""Distinct Porter features must be query-local and preserve the original retriever."""

import sqlite3
import unittest
from unittest.mock import patch

from benchmarks.session_retrieval import SessionMemory
from benchmarks.stem_session_retrieval import (
    StemSessionMemory,
    query_stemmer,
)


class StemSessionTests(unittest.TestCase):
    def memory(self, **options):
        sessions = [
            [{"role": "user", "content": statement}]
            for statement in (
                "I met my friend Callum.",
                "I picked up several parcels.",
                "The roads close at midnight.",
            )
        ]
        memory = StemSessionMemory(sessions, ["2024-03-01"] * 3, **options)
        self.addCleanup(memory.close)
        return memory

    def test_one_vote_per_stem(self):
        memory = self.memory()
        one = "friend parcels"
        two = "friend friends parcels"
        uncorrected = SessionMemory.features(memory, two)
        baseline = SessionMemory.features(memory, one)
        self.assertGreater(uncorrected["session1"][0], uncorrected["session1"][1])
        self.assertEqual(memory.features(two), baseline)
        self.assertEqual(memory.features(one), baseline)
        self.assertEqual(baseline["session1"][0], baseline["session1"][1])

    def test_shared_document_is_not_shared_stem(self):
        memory = self.memory()
        self.assertEqual(
            [x["token"] for x in memory.features("roads midnight road")["terms"]],
            ["roads", "midnight"],
        )
        self.assertEqual(
            memory.features("road midnight"),
            SessionMemory.features(memory, "road midnight"),
        )

    def test_mixed_script_normalization(self):
        with query_stemmer() as distinct_query:
            self.assertEqual(distinct_query("café — cafes 朋友 机场"), "cafe 朋友 机场")
            self.assertEqual(distinct_query("请问？"), "请问？")
            self.assertEqual(
                distinct_query("camelCase & new_file.txt"), "camelCase & new_file.txt"
            )
            self.assertEqual(distinct_query("running run runs"), "running")
            self.assertEqual(distinct_query("runs run running"), "runs")

    def test_no_cache_across_queries(self):
        memory = self.memory()
        self.assertEqual(
            memory.features("friend friends")["terms"][0]["token"], "friend"
        )
        self.assertEqual(
            memory.features("friends friend")["terms"][0]["token"], "friends"
        )
        self.assertFalse(memory.features("running run")["terms"])
        self.assertIs(StemSessionMemory.native, SessionMemory.native)
        self.assertEqual(
            memory.book.db.execute(
                "SELECT name FROM sqlite_master WHERE name IN ('stems', 'query')"
            ).fetchall(),
            [],
        )

    def test_one_token_fast_path(self):
        with (
            query_stemmer() as normalize,
            patch(
                "benchmarks.stem_session_retrieval._distinct",
                side_effect=AssertionError,
            ),
        ):
            self.assertEqual(normalize(""), "")
            self.assertEqual(normalize("umbrella umbrella"), "umbrella umbrella")

    def test_reusable_stemmer(self):
        with query_stemmer() as normalize:
            memory = self.memory(stemmer=normalize)
            for original, expected in [
                ("parcels parcel", "parcels"),
                ("midnight roads road", "midnight roads"),
                ("parcel parcels", "parcel"),
            ]:
                self.assertEqual(
                    memory.features(original), SessionMemory.features(memory, expected)
                )

    def test_cleanup_on_tokenizer_failure(self):
        # CPython 3.10 reports unsupported SQLite bindings as InterfaceError.
        binding_errors = (sqlite3.InterfaceError, sqlite3.ProgrammingError)
        with query_stemmer() as normalize:
            with patch(
                "benchmarks.stem_session_retrieval._tokens",
                return_value=["cat", object()],
            ), self.assertRaises(binding_errors):
                normalize("bad")
            self.assertEqual(normalize("cats cat"), "cats")
