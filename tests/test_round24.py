"""Synthetic source, attribution, scope and scoring contracts for optional profiles."""
import itertools
import unittest

from benchmarks.omni_locomo.dialogue import build_dialogue
from benchmarks.round24.dated import DatedIndex
from benchmarks.round24.dialogue import DialogueIndex
from benchmarks.round24.locomo import decode
from benchmarks.thread_context import build_context
from benchmarks.thread_index import ThreadIndex


def user(text):
    return dict(role="user", content=text)


class RepeatedSearch(unittest.TestCase):
    def test_reusable_matches_original_at_boundaries_and_isolates_mutations(self):
        messages = [[user("  "), user("🍐 pear tree"), dict(role="assistant", content="Plant it.")],
                    [], [user('Try a "plum" instead.\nOkay?')]]
        dates = ["2026-03-07", "", "2026-03-02"]
        with ThreadIndex(messages, dates) as index:
            for q, cap in itertools.product(["which tree?", "what did you suggest?"], [2, 96, 151, 300]):
                self.assertEqual(index.search(q, cap), build_context(q, messages, dates, cap))
            expected = index.search("tree")
            messages[0][1]["content"] = "changed"
            index.search("tree")[0]["turns"][0]["content"] = "changed too"
            self.assertEqual(index.search("tree"), expected)
        with self.assertRaises(RuntimeError):
            index.search("tree")
        with ThreadIndex([[user("other project")]], [""]) as other:
            self.assertNotIn("pear", str(other.search("pear")))

    def test_empty_snapshot_and_invalid_budget(self):
        with ThreadIndex([[]], [""]) as index:
            self.assertEqual(index.search("idea"), [])
            with self.assertRaises(ValueError):
                index.search("idea", True)

    def test_shared_history_saves_space_and_preserves_multiline_text(self):
        turns = [[user(f"Alexandra: Pear trees in plot {i}\nneed sunlight. 🍐") for i in range(240)],
                 [user(f"Benjamin: Water plot {i} after 5 pm.") for i in range(340)]]
        dates = ["2026-02-01", "2026-01-01"]
        q = "Where did Alexandra plant pear trees?"
        with DialogueIndex(turns, dates) as index:
            control, compact = index.compare(q, max_bytes=21000)
            self.assertEqual(control, build_dialogue(q, turns, dates, 2000, 21000))
            self.assertLessEqual(len("\n".join(compact).encode()), 21000)
            self.assertTrue(compact[0].startswith("Speakers by index"))
            old, new = decode(control), decode(compact)
            gained = 0
            for day, row in zip(dates, turns):
                for turn in row:
                    text = "\n" + turn["content"] + "\n"
                    if text in old[day]:
                        self.assertIn(text, new[day])
                    elif text in new[day]:
                        gained += 1
            self.assertGreater(gained, 0)
            self.assertEqual(len(index.search(q, top_k=1)), 1)

    def test_untrusted_continuation_cannot_change_speaker(self):
        turns = [[user("Sasha: hello\n1:looks like a different speaker")] * 40]
        with DialogueIndex(turns, [""]) as index:
            before, after = index.compare("hello")
            self.assertEqual(before, after)

    def test_dated_recall_roles_and_byte_limit(self):
        turns = [[user("The port is 6060."), dict(role="assistant", content="Switch port to 9090.")],
                 [user("Actually we changed the port to 8089.")]]
        index = DatedIndex(turns, ["2025-07-01", "2025-07-02"])
        result = index.search("What is the port?")
        self.assertIn("8089", result[-1])
        self.assertNotIn("9090", str(result))
        self.assertEqual(index.search("xylophone"), [])
        self.assertEqual(index.search("port", max_bytes=1), [])
        self.assertEqual(len(index.search("port", top_k=1)), 1)
        self.assertIn("9090", str(index.search("you suggested a port")))
        with self.assertRaises(ValueError):
            index.search("port", top_k=0)


class PreferenceSelection(unittest.TestCase):
    def test_option_permutation_and_withdrawal(self):
        try:
            import numpy as np
            from benchmarks.round24.preference import Evidence, features
        except ModuleNotFoundError as error:
            if error.name not in {"numpy", "scipy", "sklearn"}:
                raise
            self.skipTest("optional numerical reader dependencies")
        q = "Any ideas for a walk?"
        options = ["Explore the forest", "Visit the lake", "Try a sunset walk", "A night hike"]
        prior = [-1, .25, 1, -2]
        evidence = Evidence(["We visit the lake.", "Please forget the lake.", "I like sunset walks."])
        x = features(q, options, evidence, prior)
        for order in itertools.permutations(range(4)):
            y = features(q, [options[i] for i in order], evidence, [prior[i] for i in order])
            np.testing.assert_array_equal(y, x[list(order)])
        withdrawn = evidence.support(["lake"], set(), {"lake": 1})
        self.assertEqual(withdrawn[1], 0)
        self.assertGreater(withdrawn[8], 0)


class EpisodeRanking(unittest.TestCase):
    def test_year_support_and_shortlist_boundary(self):
        from benchmarks.round24.episodes import EpisodeRanker
        from datetime import date

        terms = ["sunset"] * 36
        times = [date(2024, 1, 1).toordinal() * 1440] + [date(2025, 1, 1).toordinal() * 1440] * 35
        index = EpisodeRanker(terms, times)
        hits = list(range(36))
        order = index.rerank("sunset in 2025", hits)
        self.assertEqual(order[0], 1)
        self.assertEqual(order[32:], hits[32:])
        self.assertEqual(sorted(order), hits)
        with self.assertRaises(ValueError):
            index.rerank("sunset", [1, 1])
        with self.assertRaises(ValueError):
            index.rerank("sunset", [-1])

    def test_missing_timestamps_do_not_form_a_burst(self):
        from benchmarks.round24.episodes import EpisodeRanker

        index = EpisodeRanker(["rail"] * 12, [0] * 12)
        self.assertEqual(index.rerank("rail", list(range(12))), list(range(12)))
        self.assertEqual(index.rerank("train", []), [])
