"""Small independent histories. No benchmark dataset is needed."""
import json
import unittest

from paired import build_context as old_context
from topic_cover import EvidenceIndex, build_context, _size


def history():
    dates = ["2025-06-20", "2025-01-17", "2025-04-13", "2025-08-29"]
    sessions = []
    for sid, subject in enumerate(("skylight", "kitchen", "stairway", "ceiling")):
        session = []
        for i in range(12):
            u = f"For section {i} of floor {sid}, I wrote this note. " + "We inspected the site. " * 6
            a = f"Safety reminders for section {i}. " + "Clear the area before beginning. " * 20
            if i == 5:
                u = f"What are the options for a {subject} repair with a timber frame?"
                a = f"Plan for a {subject} repair. " + "Inspect the timber first. " * 25
            session.extend([{"role": "user", "content": u}, {"role": "assistant", "content": a}])
        sessions.append(session)
    return sessions, dates


class Tests(unittest.TestCase):
    def test_joint_overview(self):
        source, dates = history()
        question = "Summarize your suggestions for kitchen, stairway, skylight and ceiling repairs."
        target = {row[11]["content"] for row in source}
        nums = []
        for selector in old_context, build_context:
            result = selector(question, source, dates, 7200)
            self.assertLessEqual(_size(result), 7200)
            self.assertEqual([r["date"] for r in result], sorted(r["date"] for r in result))
            nums.append(sum(turn["content"] in target for r in result for turn in r["turns"]))
        self.assertEqual(nums[-1], 4)
        self.assertLess(nums[0], nums[-1])

    def test_no_orphan_answer(self):
        s = [[{"role": "user", "content": "x" * 500}, {"role": "assistant", "content": "tiny"}]]
        self.assertEqual(build_context("What did you say about tiny?", s, [""], 200), [])

    def test_boundary_and_metadata(self):
        s = [[{"role": "user", "content": "红茶杯", "private": 1},
              {"role": "assistant", "content": "蓝茶杯"}]]
        expected = [{"date": "", "turns": [{"role": t["role"], "content": t["content"]} for t in s[0]]}]
        index = EvidenceIndex(s, [""])
        self.addCleanup(index.close)
        self.assertEqual(index.search("茶杯", _size(expected)), expected)
        for cap in [2, 3, _size(expected) - 1]:
            self.assertLessEqual(_size(index.search("茶杯", cap)), cap)

    def test_repeated_queries_and_isolation(self):
        sessions, dates = history()
        i = EvidenceIndex(sessions, dates)
        first = i.search("skylight", 800)
        i.search("kitchen", 1200)
        self.assertEqual(i.search("skylight", 800), first)
        i.close()
        with self.assertRaises(RuntimeError):
            i.search("anything")
        self.assertEqual(build_context("skylight", [[]], [""]), [])

    def test_validation(self):
        with self.assertRaises(ValueError):
            build_context("value", [[{"role": "system", "content": "x"}]], [""])
        with self.assertRaises(ValueError):
            build_context("value", [[]], [])
        with self.assertRaises(ValueError):
            build_context("value", [], [], 1)

    def test_nonempty_exact_size(self):
        item = {"role": "user", "content": "single matched turn"}
        expected = [{"date": "2025-02-01", "turns": [item]}]
        self.assertEqual(build_context("matched", [[item]], ["2025-02-01"], _size(expected)), expected)
