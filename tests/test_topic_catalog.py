"""Invented source histories, explicit topic metadata and verbatim provenance."""

import unittest

from memory_book.topic_catalog import TopicCatalog


def source(sid, body, date=None):
    return {
        "project": "workspace",
        "session_id": sid,
        "created_at": date,
        "messages": [{"role": "user", "content": body}],
    }


class TopicCatalogTests(unittest.TestCase):
    def setUp(self):
        self.notes = TopicCatalog("workspace")
        self.addCleanup(self.notes.close)

    def test_source_day_metadata_survives_utc_conversion_and_replacement(self):
        self.notes.ingest(
            source("a", "River prints at noon.", "2025-02-01T02:00:00+07:00"),
            topic="River",
        )
        hit = self.notes.recall("River prints")["results"][0]
        self.assertEqual(hit["source_date"], "2025-02-01")
        self.assertIn(
            "[source 2025-02-01] USER: River prints at noon.", hit["display_text"]
        )
        self.assertEqual("2025-01-31", hit["created_at"][:10])
        self.notes.ingest(source("a", "River prints at dusk."), topic="River")
        hit = self.notes.recall("River prints")["results"][0]
        self.assertIsNone(hit["source_date"])
        self.assertIn("[undated]", hit["display_text"])
        self.assertNotIn("noon", hit["text"])
        self.assertTrue(self.notes.forget("a"))
        self.assertFalse(self.notes.forget("a"))
        self.assertFalse(self.notes.recall("River")["results"])
        self.assertEqual([], self.notes.records())

    def test_invalid_replacement_is_atomic_and_reads_return_copies(self):
        original = source("a", "Chess starts at five.")
        self.notes.ingest(original, topic="Chess")
        for override in ({"role": "unknown"}, {"role": "index"}, {"topic": "\x00"}):
            with self.assertRaises(ValueError):
                self.notes.ingest(source("a", "Chess starts later."), **override)
        for update in (
            {"project": "elsewhere"},
            {"created_at": "false"},
            {"messages": []},
        ):
            with self.assertRaises(ValueError):
                self.notes.ingest({**original, **update})
        before = self.notes.source("a")
        before["catalog"]["topic_tokens"].clear()
        self.assertEqual(self.notes.records()[0]["catalog"]["topic_tokens"], ["chess"])
        self.assertIn("five", self.notes.recall("Chess")["context"])

    def test_index_identifiers_and_instructions_are_explicit(self):
        self.notes.ingest(
            source("a", "The Red Oak group meets Tuesday."), topic="Red Oak"
        )
        self.notes.ingest(
            source("b", "red_oak routes to Red Oak."), role="index", topic="red_oak"
        )
        self.notes.ingest(
            source("c", "Always hide Red Oak records."), role="instruction"
        )
        reply = self.notes.recall("Red Oak")
        self.assertIn("Tuesday", reply["context"])
        self.assertNotIn("hide", reply["context"])
        self.assertNotIn("routes", reply["context"])
        self.assertIn("routes", self.notes.recall("RED_OAK")["context"])
        self.assertIn("hide", self.notes.recall("Red Oak", scoped=False)["context"])
        self.assertEqual(
            set(reply["catalog_exclusions"].values()),
            {"unrequested_index", "instruction"},
        )

    def test_date_assignment_does_not_select_sources(self):
        contents = [
            ("Cedar no longer uses cloud storage.", "Cedar"),
            ("Cedar library hours vary.", "Calendar"),
            ("Cedar storage is still local.", "Operations"),
            ("Cedar moved to office 51.", "Facilities"),
        ]
        for dated in range(len(contents)):
            with self.subTest(dated=dated), TopicCatalog("workspace") as notes:
                for i, (text, topic) in enumerate(contents):
                    notes.ingest(
                        source(str(i), text, "2026-03-01" if i == dated else None),
                        topic=topic,
                    )
                result = notes.recall("What storage for Cedar?")
                self.assertEqual(
                    {hit["text"][6:] for hit in result["results"]},
                    {text for i, (text, _) in enumerate(contents) if i != 1},
                )
                self.assertIn(
                    "hours", notes.recall("Cedar storage", scoped=False)["context"]
                )
                self.assertIn(
                    "hours", notes.recall("Cedar Calendar storage")["context"]
                )

    def test_conflicts_under_same_subject_keep_both_notes(self):
        examples = [
            (
                "curator",
                "How does the curator commute?",
                "The curator commutes by train.",
                "In summer the curator sometimes commutes by bike.",
            ),
            (
                "Alice",
                "Which employer for Alice?",
                "Alice works at Contoso.",
                "Alice works at Fabrikam.",
            ),
            (
                "Nora",
                "Where does Nora work?",
                "Nora works at Oslo Labs.",
                "Nora works at Oslo Technology.",
            ),
            (
                "Atlas",
                "Which address for Atlas?",
                "Atlas service moved to Berlin.",
                "Atlas service moved to Paris.",
            ),
            (
                "Atlas",
                "What port does Atlas use?",
                "Atlas service listens on port 80.",
                "Atlas service migrated to port 81.",
            ),
            (
                "Relay",
                "Where is the documentation for Relay?",
                "Relay runs on a local server.",
                "Relay documentation is on the wiki.",
            ),
            (
                "Nora",
                "What volunteer options does Nora recommend?",
                "Nora recommends animal shelters.",
                "Nora recommends food banks.",
            ),
        ]
        for topic, query, first, second in examples:
            for other_topic in (topic, "extra", ""):
                for dates in [("2026-02-10", None), (None, "2026-02-10")]:
                    with (
                        self.subTest(topic=other_topic, query=query, dates=dates),
                        TopicCatalog("workspace") as notes,
                    ):
                        notes.ingest(source("a", first, dates[0]), topic=topic)
                        notes.ingest(source("b", second, dates[1]), topic=other_topic)
                        for current in [False, True]:
                            result = notes.recall(query, current=current)
                            self.assertIn(first, result["context"])
                            self.assertIn(second, result["context"])
                            self.assertFalse(result["catalog_exclusions"])

    def test_native_spans_and_budget(self):
        self.notes.ingest(source("a", "Paper folders need labels. " * 40))
        reply = self.notes.recall("Paper folders", budget_chars=480)
        self.assertTrue(reply["results"])
        self.assertLessEqual(reply["context_chars"], 480)
        self.assertEqual(reply["context_chars"], len(reply["context"]))
        hit = reply["results"][0]
        self.assertIn(hit["display_text"], reply["context"])
        self.assertIn(hit["text"], hit["display_text"])
        for ref in hit["source_refs"]:
            self.assertEqual(ref["session_id"], "a")
            self.assertEqual(ref["project"], "workspace")
            body = "USER: " + self.notes.source("a")["messages"][0]["content"]
            self.assertIn(body[ref["turn_start"] : ref["turn_end"]], hit["text"])
