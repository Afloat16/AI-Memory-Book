"""Original dialogue scenarios, no network or external benchmark dependency."""
import unittest

from benchmarks.dialogue_retrieval import Dialogue


class DialogueTests(unittest.TestCase):
    def engine(self, variant="context"):
        engine = Dialogue(variant)
        self.addCleanup(engine.close)
        return engine

    def test_nearby_turn_but_no_session_spillover(self):
        engine = self.engine()
        engine.add([("Mira", "The observatory has reopened."),
                    ("Dee", "I will visit tomorrow.")])
        engine.add([("Dee", "I placed the order.")])
        self.assertEqual(engine.search("observatory", 3), [(0, 0), (0, 1)])
        self.assertEqual(engine.search("observatory", 1), [(0, 0)])
        self.assertEqual(engine.search("observatory", 0), [])
        self.assertEqual(engine.search("absentword", 3), [])

    def test_source_mapping_refresh_and_isolation(self):
        first, second = self.engine(), self.engine()
        first.add([("Asha", "I arranged the stationery.")])
        first.flush()
        first.add([("Tessa", "I renewed the planetarium membership.")])
        second.add([("Asha", "I filled the jar.")])
        self.assertEqual(first.search("planetarium", 2), [(1, 0)])
        self.assertEqual(second.search("planetarium", 2), [])
        self.assertEqual(first.search("stationery", 2), [(0, 0)])

    def test_speaker_and_unique_ranks(self):
        engine = self.engine()
        for name in ("Mira", "Tessa"):
            engine.add([(name, "I repaired a green bicycle.")])
        self.assertEqual(engine.search("Tessa bicycle bicycle", 10), [(1, 0), (0, 0)])
        with self.assertRaises(ValueError):
            Dialogue("unrecognized")
