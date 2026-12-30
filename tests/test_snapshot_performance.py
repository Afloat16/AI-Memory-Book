"""Output contracts for compact snapshots and budget-aware trajectory ranking."""

from datetime import date
import unittest
from unittest.mock import patch

from memory_book.document_index import Document, DocumentIndex
from memory_book.trajectory import Evidence, Step, TrajectoryIndex, trajectory_evidence


class SnapshotTests(unittest.TestCase):
    def test_stable_lexical_order_and_signals_across_batches(self):
        rows = [Document(str(i), "Birch trees. 琉璃灯", date(2023, 4, 1)) for i in range(219)]
        with DocumentIndex(iter(rows)) as index:
            hits = index.search("Which Birch in April 2023?", limit=220)
            self.assertEqual([h.document for h in hits], rows)
            self.assertIs(hits[0].document, rows[0])
            for pos, h in enumerate(hits):
                self.assertEqual(h.lexical_rank, pos + 1)
                # Unknown date tokens do not dilute coverage. April is a name
                # candidate as well as a calendar hint.
                self.assertEqual((h.coverage, h.name_coverage, h.date_bonus), (1, 0.5, 0.5))
                self.assertEqual(h.score, 10 / (10 + pos) + 0.85 + 0.25 + 0.5)
            self.assertEqual(index.search("Which Birch in April 2023?"), hits[:10])
            self.assertEqual(index.search("tree")[0].coverage, 0)
            self.assertEqual(index.search("琉璃灯")[0].coverage, 1)
        with DocumentIndex([Document("new", "Birch")]) as fresh:
            self.assertEqual(fresh.search("Birch 琉璃灯")[0].coverage, 1)

    def test_large_document_then_short_tail_and_late_invalid_row(self):
        long = Document("a", "grape " * 12000 + "unusual")
        tail = Document("b", "iris garden")
        with DocumentIndex(iter([long, tail])) as index:
            self.assertIs(index.search("unusual")[0].document, long)
            self.assertIs(index.search("garden")[0].document, tail)
        with self.assertRaisesRegex(ValueError, "distinct"):
            DocumentIndex([long, tail, long])

    def test_exact_utf8_budget_and_repeated_observation(self):
        obs = "汉" * 1450 + "🦉\x00"
        rows = [Step("开", obs), Step("wait", obs), Step("", "")]
        text = ("Step 0 action: 开\nObs[0]: " + "汉" * 1450 + "\nObs[1450]: 🦉\x00\n"
                "Step 1 action: wait\nObs[0]: [identical to observation 0]\nStep 2 action: ")
        expected = Evidence(text, (), (), ((1, 0),))
        cap = len(text.encode())
        with TrajectoryIndex(rows) as index:
            for method in (index.search, index.focus):
                with patch.object(index, "_rank", side_effect=AssertionError("unexpected rank")):
                    self.assertEqual(method(["step 1"], max_bytes=cap), expected)
                    with self.assertRaises(ValueError):
                        method(["bad\x00query"], max_bytes=cap)
                clipped = method(["step 1"], max_bytes=cap - 1)
                self.assertLessEqual(len(clipped.text.encode()), cap - 1)
                self.assertTrue(clipped.abbreviated or clipped.omitted)
                self.assertEqual(method(["unrelated"], max_bytes=cap), expected)
            self.assertEqual(index.read_step(1), rows[1])

    def test_one_shot_skips_index_only_when_safe(self):
        steps = [Step("read", "🥭" * 1450 + "tail"), Step("go", "")]
        with patch("memory_book.trajectory.DocumentIndex", side_effect=AssertionError("unexpected FTS")):
            ev = trajectory_evidence(steps, ["tail"])
        self.assertIn("Obs[1450]: tail", ev.text)
        self.assertEqual(ev.abbreviated + ev.omitted, ())
        # An oversized action still has its historical per-block cap, even
        # when the overall context could fit it.
        ev = trajectory_evidence([Step("界" * 2200, "tail")], ["tail"])
        self.assertEqual(ev.abbreviated, ((0, -1),))
        self.assertIn(" ... ", ev.text)

    def test_tiny_remaining_budget_and_tied_chronology(self):
        rows = [Step("", "a"), Step("", "b"), Step("", "c")]
        labels = "Step 0 action: \nStep 1 action: \nStep 2 action: "
        with TrajectoryIndex(rows) as index:
            for method in (index.search, index.focus):
                short = method(["unmatched"], max_bytes=len(labels) + 9)
                self.assertEqual(short.text, labels)
                exact = method(["unmatched"], max_bytes=len(labels) + 10)
                self.assertEqual(exact.text, labels.replace("\n", "\nObs[0]: a\n", 1))
                self.assertEqual(exact.omitted, ((1, 0), (2, 0)))

    def test_unencodable_source_remains_available_for_exact_read(self):
        step = Step("ok", "\ud800")
        with TrajectoryIndex([step]) as index:
            self.assertEqual(index.read_step(0), step)
            for method in (index.search, index.focus):
                with self.assertRaises(UnicodeEncodeError):
                    method(["x"])
                self.assertEqual(method(["x"], max_bytes=15).text, "Step 0 action: ")
