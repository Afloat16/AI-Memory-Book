import json
import unittest
from unittest.mock import patch

from memory_book.preference_ledger import PreferenceLedger, verify_events


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.ledger = PreferenceLedger()
        self.addCleanup(self.ledger.close)

    def write(self, name, text, session="first"):
        return self.ledger.put(
            name, text, source_type="user_message", session=session, turn="t1"
        )

    def test_version_bound_deletion_rejects_stale_or_other_owner_ids(self):
        first = self.write("Editor", "Editor is Hazel.")
        second = self.write("EDITOR", "Editor is Elm.")
        other = self.write("Tool", "Tool is Elm.")
        with PreferenceLedger() as separate:
            foreign = separate.put(
                "editor",
                "Editor is Yew.",
                session="s",
                turn="t",
                source_type="user_message",
            )
        head = self.ledger.head
        for stale in (foreign, first):
            self.assertIsNone(
                self.ledger.forget_version(
                    stale["memory_id"], source_type="user_message"
                )
            )
        with self.assertRaises(ValueError):
            self.ledger.forget_version(second["memory_id"], source_type="retrieval")
        self.assertEqual(head, self.ledger.head)
        deleted = self.ledger.forget_version(
            second["memory_id"], source_type="user_message"
        )
        self.assertEqual(deleted["supersedes_id"], second["memory_id"])
        self.assertIsNone(
            self.ledger.forget_version(second["memory_id"], source_type="user_message")
        )
        self.assertEqual(
            [other["memory_id"]], [row["memory_id"] for row in self.ledger.records()]
        )
        self.assertTrue(verify_events(self.ledger.events(), head=self.ledger.head))

    def test_delete_version_after_unicode_key_expansion(self):
        item = self.write("ß" * 256, "Long key.")
        self.assertTrue(
            self.ledger.forget_version(item["memory_id"], source_type="user_message")
        )
        self.assertFalse(self.ledger.records())

    def test_overwrite_preserves_scope_and_changes_origin(self):
        old = self.write("Editor", "I use BlueJay.")
        other = self.write("Terminal Editor", "I use Ivy.")
        self.assertTrue(self.ledger.search("BlueJay"))
        new = self.write(" editor ", "I use Holly.", "second")
        self.assertEqual(old["fact_key"], new["fact_key"])
        self.assertEqual(old["memory_id"], new["supersedes_id"])
        self.assertFalse(self.ledger.search("BlueJay"))
        hit = self.ledger.search("Holly")[0]
        self.assertIn("I use Holly.", hit["text"])
        self.assertEqual("second", hit["source_session_id"])
        self.assertEqual(new["memory_id"], hit["memory_id"])
        self.assertEqual(new["fact_key"], hit["source_refs"][0]["session_id"])
        self.assertEqual(other["memory_id"], self.ledger.search("Ivy")[0]["memory_id"])
        self.assertEqual(2, len(self.ledger.records()))

    def test_erasure_is_exact_and_does_not_keep_content(self):
        first = self.write("region", "Select Violet.")
        self.write("backup region", "Select Indigo.")
        self.assertIsNone(self.ledger.forget("reg", source_type="user_message"))
        self.assertTrue(self.ledger.search("Violet"))
        receipt = self.ledger.forget("REGION", source_type="user_message")
        self.assertEqual(receipt["supersedes_id"], first["memory_id"])
        self.assertFalse(self.ledger.search("Violet"))
        self.assertTrue(self.ledger.search("Indigo"))
        self.assertNotIn(
            "Violet", json.dumps([self.ledger.events(), self.ledger.records()])
        )
        self.assertIsNone(self.ledger.forget("region", source_type="user_message"))
        self.assertEqual(3, len(self.ledger.events()))
        fresh = self.write("region", "Select Jade.")
        self.assertNotEqual(first["fact_key"], fresh["fact_key"])

    def test_untrusted_input_cannot_write_or_erase(self):
        self.write("colour", "Select Violet.")
        with self.assertRaises(ValueError):
            self.ledger.put(
                "colour", "Select Black.", source_type="document", session="s", turn="1"
            )
        with self.assertRaises(ValueError):
            self.ledger.forget("colour", source_type="tool")
        self.assertEqual(1, len(self.ledger.events()))
        self.assertTrue(self.ledger.search("Violet"))

    def test_metadata_integrity_and_owned_copies(self):
        self.write("a", "draft one")
        self.write("a", "draft two")
        self.ledger.forget("a", source_type="user_message")
        rows = self.ledger.events()
        head = self.ledger.head
        self.assertTrue(verify_events(rows, head=head))
        self.assertFalse(verify_events(rows[:-1], head=head))
        self.assertFalse(verify_events(rows[::-1], head=head))
        rows[0]["operation"] = "replace"
        self.assertFalse(verify_events(rows, head=head))
        self.assertTrue(verify_events(self.ledger.events(), head=head))

    def test_subject_isolation_and_close(self):
        self.write("timezone", "My zone is Denver.")
        with PreferenceLedger() as separate:
            self.assertFalse(separate.search("Denver"))
            self.assertEqual([], separate.events())
        separate.close()
        with self.assertRaises(RuntimeError):
            separate.records()
        self.assertTrue(self.ledger.search("Denver"))

    def test_failed_write_does_not_replace_metadata(self):
        self.write("station", "station alpha")
        before = self.ledger.events()
        with (
            patch.object(
                self.ledger._book, "ingest", side_effect=RuntimeError("write failed")
            ),
            self.assertRaises(RuntimeError),
        ):
            self.write("station", "station beta")
        self.assertEqual(before, self.ledger.events())
        self.assertEqual("station alpha", self.ledger.records()[0]["content"])

    def test_unicode_keys_and_input_validation(self):
        self.write("Café", "偏好绿茶")
        self.write("Cafe\u0301", "偏好红茶")
        self.assertEqual(["偏好红茶"], [x["content"] for x in self.ledger.records()])
        for key, text in [(" ", "x"), ("a", " "), ("a", "x" * 801), ("a", "n\x00ul")]:
            with self.assertRaises(ValueError):
                self.write(key, text)
        self.assertEqual(2, len(self.ledger.events()))
