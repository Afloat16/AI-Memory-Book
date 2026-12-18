"""Independent speaker-link invariants on invented dialogue."""

import unittest

from benchmarks.omni_locomo.dialogue import _candidates, build_dialogue


def turn(who, words):
    return {"role": "user", "content": f"{who}: {words}"}


class FollowTests(unittest.TestCase):
    def test_own_report_before_unrelated_speaker_and_foreign_question(self):
        sessions = [[turn("Jun", "I love hiking in green places."),
                     turn("Fran", "I love hiking in green places."),
                     turn("Jun", "Do you love hiking in green places?")]]
        got = sorted(_candidates("Would Jun enjoy a hiking trip?", sessions, {}))
        self.assertEqual(got[0][1:], (0, 0))
        self.assertNotIn((0, 0), [v[1:] for v in _candidates("Would Jun like it?", sessions, {0: {0}})])

    def test_rare_phrase_recovers_reply_across_dates(self):
        sessions = [[turn("Jun", "I hiked to the slate ridge."), turn("Kim", "The winding copper trail?")],
                    [turn("Jun", "I painted the slate ridge and copper trail."),
                     turn("Jun", "I organized the garage.")]]
        got = sorted(_candidates("Where did Jun hike?", sessions, {0: {0, 1}}))
        self.assertEqual(got[0][1:], (1, 0))

    def test_full_shared_history_retains_originals_and_caps(self):
        archive = [[turn("Lee" if k % 2 else "Ari",
                         f"I enjoyed the forest route {i}/{k}. " + "森 " * ((k + 17) % 37 + 8))
                    for k in range(42)] for i in range(1, 18)]
        dates = [f"2026-05-{i:02d}" for i in range(1, 18)]
        q = "Which routes would Lee prefer?"
        out = build_dialogue(q, archive, dates, 2000)
        self.assertEqual(out, build_dialogue(q, archive, dates, 2000))
        self.assertLessEqual(len("\n".join(out).encode()), 45000)
        self.assertGreater(len("\n".join(out).encode()), 44000)
        for entry in out:
            date, *body = entry.splitlines()
            expected = [m["content"] for m in archive[dates.index(date)]]
            rank = [expected.index(line) for line in body if line != "…"]
            self.assertEqual(rank, sorted(set(rank)))
