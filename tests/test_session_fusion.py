import unittest

from benchmarks.session_fusion import backfill, fuse, rerank, retrieve


class SessionFusionTests(unittest.TestCase):
    def test_preserves_primary_and_opaque_ids(self):
        a, b, c, d = (object() for _ in range(4))
        self.assertEqual(rerank([a, a, b, c], [c, d, a], limit=3), [a, c, b])
        self.assertEqual(rerank([], [a]), [])
        self.assertEqual(fuse([], [a]), [a])
        self.assertEqual(rerank([a, b, c], []), [a, b, c])

    def test_bounded_consumption(self):
        def stream():
            yield 1
            yield 1
            yield 2
            raise AssertionError("read past requested distinct count")

        self.assertEqual(rerank(stream(), stream(), limit=2), [1, 2])
        self.assertEqual(rerank(stream(), stream(), limit=0), [])
        for limit in (-1, 1.5, True):
            with self.assertRaises(ValueError):
                rerank([], [], limit=limit)

    def test_backfill_only_unused_slots(self):
        self.assertEqual(backfill([4, 2], iter([3, 3, 2, 1]), limit=3), [4, 2, 3])
        self.assertEqual(backfill([], [4, 4, 3]), [4, 3])
        self.assertEqual(backfill([1], [3], limit=0), [])
        self.assertEqual(backfill([2, 3], [1, 3], limit=2), [2, 3])
        with self.assertRaises(ValueError):
            backfill([], [], limit=False)

    def test_session_memory(self):
        from benchmarks.session_retrieval import SessionMemory

        sessions = [[{"role": "user", "content": f"violet {word}"}]
                    for word in ("bicycle", "train", "jacket")]
        memory = SessionMemory(sessions, ["2024/01/01 (Mon) 10:00"] * 3)
        try:
            self.assertCountEqual(retrieve(memory, "violet", ["x", "x", "y"]), ["x", "y"])
            with self.assertRaises(ValueError):
                retrieve(memory, "violet", ["x"])
        finally:
            memory.close()
