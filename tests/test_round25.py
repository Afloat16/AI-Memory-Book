"""Synthetic checks for source retention, role boundaries and credential-free preparation."""
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.round25.audit import assess, decode
from benchmarks.round25.inputs import checked, clean, compact, digest
from benchmarks.round25.retrieval import ThreadWindows, budget

DATES = ["2026/01/02 (Fri) 09:00", "2026/01/01 (Thu) 08:00"]


def user(text):
    return {"role": "user", "content": text}


def reply(text):
    return {"role": "assistant", "content": text}


class Round25(unittest.TestCase):
    def setUp(self):
        self.sessions = [[user("We moved our café to River Street. 🍐"), reply("New café site.")],
                         [user('Our café used to be at "Olive".\nOpen late.'), reply("Café opening times.")]]
        self.q = "Where is our café now?"

    def test_scope_snapshot_and_chronology(self):
        search = ThreadWindows(self.sessions, DATES, "updates")
        original = search.search(self.q, 1000)
        self.assertEqual([json.loads(s)[0] for s in original], DATES[::-1])
        self.sessions[0][0]["content"] = "Changed after indexing"
        self.assertEqual(search.search(self.q, 1000), original)
        other = ThreadWindows([[user("Plum bakery")]], [DATES[0]], "updates")
        self.assertEqual(other.search("café", 1000), [])
        self.assertEqual(len(search.search(self.q, 1000, top_k=1)), 1)

    def test_strict_byte_limits_and_parent_turns(self):
        for mode in ("exchanges", "updates"):
            index = ThreadWindows(self.sessions, DATES, mode)
            for cap in (1, 49, 60, 108, 140, 300, 700):
                lines = index.search("What did you say about the café?", cap)
                text = "\n".join(lines)
                self.assertLessEqual(len(text.encode()), cap)
                if text:
                    keys = decode(text, DATES, self.sessions, None)
                    for sid, pos in keys:
                        if pos == 1:
                            self.assertIn((sid, 0), keys)

    def test_old_turns_and_excerpts(self):
        s = self.sessions
        previous = compact({"date": DATES[0], "turns": [
            [1, "user", s[0][0]["content"]], [2, "assistant_excerpt", "New café…"]]})
        search = ThreadWindows(s, DATES, "exchanges")
        text = "\n".join(search.search("café", 1000, archive=previous))
        self.assertNotIn("assistant_excerpt", text)
        self.assertIn((0, 0), decode(text, DATES, s, None))
        with self.assertRaises(ValueError):
            search.search("café", 1000, archive=previous.replace("River", "Maple"))
        with self.assertRaises(ValueError):
            search.search("café", 5, archive=previous)

    def test_halu_preserve_duplicates_and_roles(self):
        sessions = [[user("café"), reply("suggestion"), user("café")]]
        history = compact([DATES[0], ["U", "café"], ["A", "suggestion"], ["U", "café"]])
        index = ThreadWindows(sessions, [DATES[0]], "updates")
        text = "\n".join(index.search("café", 500, archive=history, retain_all=True))
        self.assertEqual(decode(text, DATES[:1], sessions, None), {(0, 0), (0, 1), (0, 2)})
        with self.assertRaises(ValueError):
            index.search("café", 500, archive=history.replace('suggestion', 'other'))
        with self.assertRaises(ValueError):
            decode(text.replace('"A"', '"U"'), DATES[:1], sessions, None)

    def test_old_scope_and_invalid_queries(self):
        with self.assertRaises(ValueError):
            ThreadWindows(self.sessions, DATES[:1], "updates")
        with self.assertRaises(ValueError):
            ThreadWindows(self.sessions, DATES, "unknown")
        search = ThreadWindows(self.sessions, DATES, "updates")
        for cap in (True, 0, -1, 4.5):
            with self.assertRaises(ValueError):
                search.search(self.q, cap)
        with self.assertRaises(ValueError):
            search.search(" ", 1000)

    def test_no_labels_cross_search_boundary(self):
        source = [[dict(id=123, time_anchor="March-08-2026", **user("A pear tree."))]]
        q = dict(question="Which tree?", rubric=["SECRET"], source_chat_ids=[123])
        clean_data = clean("beam", (source, [("hidden category", q)]))
        self.assertNotIn("SECRET", str(clean_data))
        self.assertNotIn("hidden category", str(clean_data))
        self.assertNotIn("123", str(clean_data))
        q["rubric"] = ["different"]
        q["source_chat_ids"] = []
        self.assertEqual(clean_data, clean("beam", (source, [("another", q)])))

    def test_missing_evidence_retained(self):
        group = ([[dict(id=1, time_anchor="March-08-2026", **user("A pear tree."))]],
                 [("basic", dict(question="Which tree?"))])
        _, dates, _ = clean("beam", group)
        _, metrics = next(assess("beam", group, [compact([dates[0], [1, "U", "A pear tree."]])]))
        self.assertEqual(metrics["queries"], 1)
        self.assertEqual(metrics["eligible"], 0)

    def test_data_digest_and_context_policies(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample"
            path.write_bytes(b"original")
            self.assertEqual(checked(path, digest("original")), b"original")
            path.write_bytes(b"modified")
            with self.assertRaises(ValueError):
                checked(path, digest("original"))
        self.assertEqual(budget("beam", "summary", False), 70000)
        self.assertEqual(budget("beam", "summary", True), 164000)
        self.assertEqual(budget("halu", self.q, True), 36900)
