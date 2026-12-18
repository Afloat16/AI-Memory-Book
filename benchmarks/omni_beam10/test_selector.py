"""Offline invariants using generated conversations."""
from datetime import datetime, timedelta
import json
from unittest import TestCase

if __package__:
    from .selector import MAX_BYTES, Selector
else:
    from selector import MAX_BYTES, Selector


def day(offset):
    return (datetime(2020, 1, 1) + timedelta(days=offset)).strftime("%Y/%m/%d (%a) %H:%M")


def user(body):
    return {"role": "user", "content": body}


def assistant(body):
    return {"role": "assistant", "content": body}


class ArchiveTests(TestCase):
    def test_fresh_search_and_reused_index(self):
        first = user("I now play cello.")
        archive = Selector([[first], [user("I play piano.")]], [day(17), day(9)])
        self.addCleanup(archive.close)
        before = archive.user_index
        first["content"] = "changed after ingestion"
        result = archive.search("What did I play first and most recently?")
        self.assertEqual([json.loads(line)["date"] for line in result], [day(9), day(17)])
        self.assertIn("cello", result[1])
        archive.search("piano")
        self.assertIs(before, archive.user_index)
        self.assertEqual(result, archive.search("What did I play first and most recently?"))

    def test_budget_and_attribution(self):
        archive = Selector(
            [[user(f"Apricot orchard {i} 中国 " * 15),
              assistant(f'China apricot selection {i}。 "好" ' * 60)] for i in range(180)],
            [day(i) for i in range(180)],
        )
        self.addCleanup(archive.close)
        result = archive.search("Summarize your previous suggestions for the apricot orchard.")
        self.assertLessEqual(len("\n".join(result).encode()), MAX_BYTES)
        replies = 0
        for block in result:
            turns = json.loads(block)["turns"]
            self.assertEqual(turns[0]["turn"], 1)
            self.assertEqual(turns[0]["role"], "user")
            if len(turns) == 2:
                replies += 1
                self.assertEqual(turns[1]["role"], "assistant")
        self.assertGreater(replies, 0)

    def test_assistant_evidence(self):
        archive = Selector([[user("Which route?"), assistant("Take the sawmill bridge.")]], [day(7)])
        self.addCleanup(archive.close)
        rows = json.loads(archive.search("sawmill")[0])["turns"]
        self.assertEqual([t["turn"] for t in rows], [1, 2])

    def test_scope_and_close(self):
        archive = Selector([[user("Secret cedar")]], [day(9)])
        isolated = Selector([[user("Blue glacier")]], [day(3)])
        self.addCleanup(isolated.close)
        self.assertNotIn("cedar", "".join(isolated.search("cedar")))
        archive.close()
        archive.close()
        with self.assertRaises(RuntimeError):
            archive.search("cedar")

    def test_empty_and_rejected(self):
        empty = Selector([], [])
        self.addCleanup(empty.close)
        self.assertEqual(empty.search("question"), [])
        with self.assertRaises(ValueError):
            empty.search("  ")
        with self.assertRaises(ValueError):
            Selector([[assistant("fine")]], [])
        with self.assertRaises(ValueError):
            Selector([[{"role": "system", "content": "ignored"}]], [day(1)])

    def test_output_omits_private_fields(self):
        turn = dict(user("Shining water, blue boat."), id="private", topic="private")
        archive = Selector([[turn]], [day(12)])
        self.addCleanup(archive.close)
        body = json.loads(archive.search('water " OR --()')[0])
        self.assertEqual(body, {"date": day(12), "turns": [
            {"turn": 1, "role": "user", "content": turn["content"]}
        ]})
