"""Invented archives for the cross-session selector and scoring boundary."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from benchmarks.audit_thread_context import audit, compact, inputs, previous
from benchmarks.thread_context import build_context, select_turns


def user(text):
    return {"role": "user", "content": text}


def reply(text):
    return {"role": "assistant", "content": text}


class ThreadContextTests(unittest.TestCase):
    def test_original_coordinates_including_blank_messages_and_empty_sessions(self):
        dates = ["2026-04-02", "", "2026-04-01"]
        sessions = [[user(" "), user("I moved my canoe."), reply("Great!")], [],
                    [user("The canoe was in the shed.")]]
        self.assertEqual(select_turns("canoe", sessions, dates), [(2, 0), (0, 1), (0, 2)])
        self.assertEqual(build_context("canoe", sessions, dates),
                         [{"date": dates[2], "turns": sessions[2]},
                          {"date": dates[0], "turns": sessions[0][1:]}])

    def test_repeated_dates_and_zone_sort(self):
        dates = ["2026-01-01T20:00:00Z"] * 2 + ["2026-01-02T01:00:00+08:00"]
        sessions = [[user("The orchard is dry.")]] * 3
        self.assertEqual(select_turns("orchard", sessions, dates), [(2, 0), (0, 0), (1, 0)])
        self.assertEqual(len(build_context("orchard", sessions, dates)), 3)

    def test_scope_and_metadata_projection(self):
        dates = ["2026-01-01"]
        history = [[dict(user("We hired a boat."), has_answer=True, secret="private")]]
        original = deepcopy(history)
        self.assertEqual(build_context("boat", history, dates),
                         [{"date": dates[0], "turns": [user("We hired a boat.")]}])
        self.assertEqual(history, original)
        self.assertEqual(build_context("boat", [[user("We hired a car.")]], dates),
                         [{"date": dates[0], "turns": [user("We hired a car.")]}])

    def test_json_limit_includes_unicode_quotes_and_escapes(self):
        dates = ["2026-01-01"]
        sessions = [[user('唱歌 "🍎"\n' * 30)]]
        exact = len(compact([{"date": dates[0], "turns": sessions[0]}]))
        for budget in (2, 40, exact - 1):
            self.assertEqual(build_context("唱歌", sessions, dates, budget), [])
        self.assertEqual(len(compact(build_context("唱歌", sessions, dates, exact))), exact)

    def test_discard_oversize_reply_keep_followup_and_order(self):
        sessions = [[user("I picked up my bicycle."), reply("Enjoy! " * 600),
                     user("The new one cost $80.")], [user("I sold my old bicycle for $35.")]]
        dates = ["2026-04-09", "2026-04-02"]
        self.assertEqual(select_turns("bicycle prices", sessions, dates, 330),
                         [(1, 0), (0, 0), (0, 2)])

    def test_advice_must_fit_with_its_prompt(self):
        dates = ["2026-04-01"]
        sessions = [[user("Where to hike? " * 100), reply("Try the valley.")]]
        self.assertEqual(build_context("What did you suggest?", sessions, dates, 300), [])
        self.assertEqual(select_turns("What did you suggest?", sessions, dates),
                         [(0, 0), (0, 1)])

    def test_reply_request_preserves_prompt_under_distraction(self):
        sessions = [[user("Raccoons visit at dawn."), reply("Secure the lid.")]]
        sessions.extend([[user("Will it rain?"), reply("Sunny " * 100)]] * 8)
        results = select_turns("What did you suggest for raccoons?", sessions,
                               ["2026-04-01"] * len(sessions), 350)
        self.assertEqual(results[:2], [(0, 0), (0, 1)])

    def test_validation(self):
        self.assertEqual(select_turns("mushrooms", [[], [user("  ")]], ["", ""]), [])
        for args in [("   ", [], []), ("x", [], [], 1), ("x", [], [], True),
                     ("x", [[]], []), ("x", [[]], [4]),
                     ("x", [[user(None)]], [""]), ("x", [[dict(user("x"), role="tool")]], [""])]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                build_context(*args)


class AuditBoundaryTests(unittest.TestCase):
    def test_projection_and_duplicate_multiplicity(self):
        date = "2026-04-01"
        turn = user("The apple tree blossomed.")
        row = dict(question="How did the tree do?", question_id="private", answer="private",
                   haystack_dates=[date], haystack_sessions=[[dict(turn, has_answer=True)] * 2])
        self.assertEqual(list(inputs([row], "module")), [("module", row["question"],
                                                            [[turn, turn]], [date])])
        one = compact([{"date": date, "turns": [turn]}])
        two = compact([{"date": date, "turns": [turn, turn]}])
        compared = audit([row, dict(row, question_id="other_abs")], [[one, two], [two, one]])
        self.assertEqual(compared["counts"]["previous"]["some"], 1)
        self.assertEqual(compared["counts"]["thread"]["all"], 1)
        self.assertEqual(compared["totals"]["gained_full"], 1)
        self.assertEqual(compared["totals"]["abstention_skipped"], 1)

    def test_unverified_comparator_rejected(self):
        with TemporaryDirectory() as directory:
            path = Path(directory, "fake.py")
            path.write_text("raise AssertionError('unexpected execution')")
            with self.assertRaisesRegex(ValueError, "digest"):
                previous(path)


if __name__ == "__main__":
    unittest.main()
