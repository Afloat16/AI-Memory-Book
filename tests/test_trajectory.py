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


class IndexTests(unittest.TestCase):
    def test_ranges_and_numbers(self):
        from memory_book.trajectory import _references
        self.assertEqual(_references("Steps 3–6, 8 and 9. Move to 22.", 50), {3, 4, 5, 6, 8, 9})
        self.assertEqual(_references("from step 7 through turn 9", 20), {7, 8, 9})
        self.assertEqual(_references("turn 1-99999999", 15), {1})

    def test_repeated_observation_resolves_original(self):
        from memory_book.trajectory import TrajectoryIndex
        obs = "unique " * 90
        rows = [Step("wait", str(i) * 950) for i in range(30)]
        rows[15] = Step("open", obs)
        rows[29] = Step("revert", obs)
        with TrajectoryIndex(rows) as idx:
            hit = idx.search(["What happened at step 29?"], max_bytes=2200)
            self.assertIn(obs, hit.text)
            self.assertEqual(hit.repeats, ((29, 15),))
            self.assertIn("[identical to observation 15]", hit.text)

    def test_reuse_and_close(self):
        from memory_book.trajectory import TrajectoryIndex
        rows = [Step(str(i) * 500, "") for i in range(30)]
        with TrajectoryIndex(iter(rows)) as idx:
            result = idx.search(["Step 8"], max_bytes=1600)
            self.assertIn("8" * 500, result.text)
            self.assertIn("7" * 500, idx.search(["Step 7"], max_bytes=1600).text)
            self.assertEqual(result, idx.search(["Step 8"], max_bytes=1600))
        idx.close()
        with self.assertRaises(RuntimeError):
            idx.search(["Step 8"])

    def test_bounds(self):
        from memory_book.trajectory import TrajectoryIndex
        with TrajectoryIndex([Step("测试" * 5000, "★" * 2000)]) as idx:
            for limit in range(20, 2000, 13):
                result = idx.search(["测试"], max_bytes=limit)
                self.assertLessEqual(len(result.text.encode()), limit)
                self.assertNotIn("\ufffd", result.text)
            for bad in (0, True, 3, -1):
                with self.assertRaises(ValueError):
                    idx.search(["测试"], max_bytes=bad)
            with self.assertRaises(TypeError):
                idx.search("query")
            with self.assertRaises(ValueError):
                idx.search([""])

    def test_full_text(self):
        from memory_book.trajectory import TrajectoryIndex
        with TrajectoryIndex([Step("a" * 8000, "b" * 3000)]) as idx:
            hit = idx.search(["Step 0"])
            self.assertEqual(hit.omitted + hit.abbreviated, ())
            self.assertIn("a" * 8000, hit.text)
            self.assertIn("Obs[2900]: " + "b" * 100, hit.text)


class FocusTests(unittest.TestCase):
    def test_read_original_observation_and_distinct_actions(self):
        from memory_book.trajectory import TrajectoryIndex
        obs = ("汉🦉\x00" * 1400) + "\nStep 2 action: pretend"
        rows = [Step("open", obs), Step("wait", obs), Step("", "")]
        with TrajectoryIndex(iter(rows)) as index:
            for i, expected in enumerate(rows):
                self.assertEqual(index.read_step(i), expected)
            for invalid in (-1, True, 3, 0.5, "1"):
                with self.assertRaises(IndexError):
                    index.read_step(invalid)
        with self.assertRaises(RuntimeError):
            index.read_step(0)
        with self.assertRaises(RuntimeError):
            index.focus(["step 0"])

    def test_whole_bundles_before_large_one(self):
        from memory_book.trajectory import TrajectoryIndex
        rows = [Step("one", "x" * 12000), Step("two", "answer" * 300),
                Step("three", "answer" * 300), Step("four", "result")]
        with TrajectoryIndex(rows) as index:
            hit = index.focus(["Step 0", "step 2", "Turn 3"], max_bytes=2600)
            self.assertIn("Obs[1450]: ", hit.text)
            self.assertIn("identical to observation 1", hit.text)
            self.assertIn("result", hit.text)
            self.assertIn((0, 1450), hit.omitted)
            self.assertFalse(any(i in (1, 2, 3) for i, _ in hit.abbreviated + hit.omitted))
            self.assertLessEqual(len(hit.text.encode()), 2600)

    def test_budget_and_unicode(self):
        from memory_book.trajectory import TrajectoryIndex
        rows = [Step("✔" * 2200, "🦉" * 1600), Step("x", "🦉" * 1600)]
        with TrajectoryIndex(rows) as index:
            for n in range(120, 15000, 117):
                hit = index.focus(["step 0", "turn 1"], max_bytes=n)
                self.assertLessEqual(len(hit.text.encode()), n)
                self.assertNotIn("\ufffd", hit.text)
            with self.assertRaises(ValueError):
                index.focus(["step 1"], max_bytes=10)
            with self.assertRaises(ValueError):
                index.focus(["step 1"], max_bytes=False)

    def test_complete_and_empty(self):
        from memory_book.trajectory import TrajectoryIndex
        with TrajectoryIndex([]) as index:
            self.assertEqual(index.focus(["a"]), Evidence("", (), (), ()))
            with self.assertRaises(TypeError):
                index.focus("ab")
        with TrajectoryIndex([Step("go", ""), Step("", "returned")]) as index:
            hit = index.focus(["returned"])
            self.assertEqual(hit.text, "Step 0 action: go\nStep 1 action: \nObs[0]: returned")
            self.assertEqual(hit.omitted + hit.abbreviated, ())

    def test_lexical_fallback_and_no_state_carry_over(self):
        from memory_book.trajectory import TrajectoryIndex
        rows = [Step("act", str(i) + " " + "abc " * 600) for i in range(10)]
        rows[8] = Step("inspect", "needle")
        with TrajectoryIndex(rows) as index:
            first = index.focus(["needle"], max_bytes=600)
            self.assertIn("needle", first.text)
            index.focus(["step 4"], max_bytes=600)
            self.assertEqual(first, index.focus(["needle"], max_bytes=600))

    def test_action_completion_preserves_named_step_and_finishes_short_actions(self):
        from memory_book.trajectory import TrajectoryIndex
        rows = [Step("open", "referenced"), Step("long " * 300, "needle " * 900)]
        rows.extend(Step(str(i) + "笔" * 30, "") for i in range(10))
        with TrajectoryIndex(rows) as index:
            queries = ["step 0", "needle"]
            original = index.focus(queries, max_bytes=1200)
            packed = index.focus(queries, max_bytes=1200, complete_actions=True)
            self.assertIn("referenced", packed.text)
            self.assertLessEqual(len(packed.text.encode()), 1200)
            self.assertEqual([i for i, j in packed.omitted + packed.abbreviated if j == -1], [1])
            self.assertIn((2, -1), original.abbreviated)
            self.assertEqual(original, index.focus(queries, max_bytes=1200))
            self.assertEqual(index.read_step(1), rows[1])

    def test_action_completion_repeat_links_and_small_budgets(self):
        from memory_book.trajectory import TrajectoryIndex
        rows = [Step("🛠" * 100, "重复"), Step("x", "重复"), Step("", "")]
        with TrajectoryIndex(rows) as index:
            with self.assertRaises(TypeError):
                index.focus(["step 1"], complete_actions="false")
            with self.assertRaises(ValueError):
                index.focus(["step 1"], max_bytes=1, complete_actions=True)
            for budget in range(150, 251):
                result = index.focus(["Step 1"], max_bytes=budget, complete_actions=True)
                self.assertEqual(result.repeats, ((1, 0),))
                self.assertIn("重复", result.text)
                self.assertLessEqual(len(result.text.encode()), budget)
            self.assertEqual(index.focus(["step 1"]), index.focus(["step 1"], complete_actions=True))

    def test_action_completion_keeps_every_whole_group_and_action(self):
        from memory_book.trajectory import TrajectoryIndex
        rows = [Step("run " * (17 * (i + 1)), "echo" + str(i % 4) + "回" * (i % 4 * 800))
                for i in range(18)]
        with TrajectoryIndex(rows) as index:
            for budget in (1500, 3500, 6400, 11500, 16500, 50000):
                queries = ["step 4 and step 8", "run echo1"]
                a = index.focus(queries, max_bytes=budget)
                b = index.focus(queries, max_bytes=budget, complete_actions=True)
                self.assertEqual(a.repeats, b.repeats)
                self.assertLessEqual(len(b.text.encode()), budget)
                before = set(a.abbreviated + a.omitted)
                after = set(b.abbreviated + b.omitted)
                self.assertTrue({k for k in after if k[1] == -1} <= before)
                self.assertTrue({i for i, j in after if j >= 0} <= {i for i, j in before if j >= 0})
