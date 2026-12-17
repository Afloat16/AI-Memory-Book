import unittest

from memory_book.trajectory import Evidence, Step, trajectory_evidence


class TrajectoryTests(unittest.TestCase):
    def test_chronology_and_repeats(self):
        steps = [Step("open", "red"), Step("wait", "red"), Step("close", "blue")]
        result = trajectory_evidence(iter(steps), ["color"])
        self.assertEqual(result.repeats, ((1, 0),))
        self.assertEqual(result.abbreviated, ())
        self.assertEqual(result.omitted, ())
        self.assertEqual(result.text, "Step 0 action: open\nObs[0]: red\n"
                         "Step 1 action: wait\nObs[0]: [identical to observation 0]\n"
                         "Step 2 action: close\nObs[0]: blue")

    def test_multibyte_and_limits(self):
        rows = [Step("点击" * 200, "天气☀" * 1000)]
        for n in (256, 512, 1024, 2000):
            result = trajectory_evidence(rows, ["天气"], max_bytes=n)
            self.assertLessEqual(len(result.text.encode()), n)
            self.assertNotIn("\ufffd", result.text)
            self.assertIn((0, 0), result.abbreviated)
            self.assertTrue(any(step == 0 and offset >= 1450 for step, offset in result.omitted))
        with self.assertRaises(ValueError):
            trajectory_evidence(rows, ["点击"], max_bytes=5)

    def test_step_and_retrieved_evidence(self):
        rows = [Step("wait", f"{i} " + "noise " * 700) for i in range(100)]
        rows[43] = Step("start", "x " * 300 + "rareword " + "x " * 400)
        rows[52] = Step("stop", "x " * 300 + "explicit " + "x " * 400)
        result = trajectory_evidence(rows, ["step 52", "rareword"])
        self.assertIn("rareword", result.text)
        self.assertIn("explicit", result.text)
        self.assertEqual(result.text.count(" action: "), 100)
        self.assertTrue(result.omitted)

    def test_offsets_and_original_text(self):
        observation = "字" * 1450 + "end\x00field"
        result = trajectory_evidence([Step("read", observation)], ["field"])
        self.assertIn("Obs[1450]: end\x00field", result.text)
        self.assertEqual(result.text.count("字"), 1450)

    def test_invalid_inputs(self):
        with self.assertRaises(TypeError):
            trajectory_evidence([("a", "b")], ["check"])
        with self.assertRaises(TypeError):
            trajectory_evidence([], "check")
        for queries in ([], [" "], ["x\x00"], [1]):
            with self.assertRaises(ValueError):
                trajectory_evidence([], queries)
        for limit in (True, 0, -1, 4.5):
            with self.assertRaises(ValueError):
                trajectory_evidence([], ["x"], max_bytes=limit)
        with self.assertRaises(ValueError):
            trajectory_evidence([Step("read", None)], ["x"])

    def test_separate_calls(self):
        self.assertEqual(trajectory_evidence([], ["x"]), Evidence("", (), (), ()))
        trajectory_evidence([Step("secret", "red")], ["secret"])
        fresh = trajectory_evidence([Step("", "red")], ["secret"])
        self.assertEqual(fresh.repeats, ())
        self.assertNotIn("secret", fresh.text)

    def test_late_match_uses_nonzero_offset(self):
        step = Step("find", "plain " * 245 + " rareterm" + " words " * 500)
        result = trajectory_evidence([step], ["rareterm"], max_bytes=900)
        self.assertIn("Obs[1450]: ", result.text)
        self.assertIn("rareterm", result.text)
        self.assertIn((0, 2900), result.omitted)
