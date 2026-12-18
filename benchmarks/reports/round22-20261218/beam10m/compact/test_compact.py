"""Long-turn checks independent of the comparison generator."""
import json
import unittest

from selector import Selector


class Compact(unittest.TestCase):
    def test_long_excerpt_boundaries(self):
        sessions, dates = [], []
        for sid in range(12):
            dates.append(f"2023/{sid+1:02d}/01 (Mon) 00:00")
            session = []
            for n in range(30):
                for role in ("user", "assistant"):
                    s = ("本日の記録 " * 160 + f"I moved the amber tool cart to route {sid}-{n}. " +
                         "There are more notes. " * 80)
                    session.append(dict(role=role, content=s))
            sessions.append(session)
        index = Selector(sessions, dates)
        self.addCleanup(index.close)
        snapshots = []
        query = "What were your prior suggestions on the amber tool cart route?"
        result = index._search(query, lambda lines, table: snapshots.append(table))
        initial, final = snapshots
        self.assertTrue(initial.items() <= final.items())
        self.assertLessEqual(len("\n".join(result).encode()), 98000)
        extras = final.keys() - initial.keys()
        observed = set()
        for sid, pos in extras:
            row = json.loads(final[sid, pos])
            self.assertEqual(row["turn"], pos+1)
            text = row["content"]
            observed.add(row["role"])
            if row["role"] == "assistant":
                self.assertIn((sid,pos-1), final)
            self.assertTrue(text.startswith("…") and text.endswith("…"))
            self.assertIn(text[1:-1], sessions[sid][pos]["content"])
            self.assertIn(f"route {sid}-{pos//2}.", text)
        self.assertEqual(observed, {"user", "assistant"})
        self.assertEqual(result, index.search(query))

    def test_empty(self):
        index = Selector([[]], [""])
        self.addCleanup(index.close)
        self.assertEqual(index.search("Is there any record?"), [])
