"""Synthetic audit fixtures. No public corpus, model or network required."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from benchmarks.omni_halu.coverage import validate_history
from benchmarks.omni_halu.regenerate import normalize, stage


class HistoryTests(TestCase):
    def setUp(self):
        self.sessions = [
            dict(
                start_time="May 14, 2026, 13:27:00",
                dialogue=[
                    {"role": "user", "content": "I leave on Monday."},
                    {"role": "assistant", "content": "Book an aisle seat?"},
                ],
            ),
            dict(
                start_time="May 15, 2026, 12:34:00",
                dialogue=[
                    {"role": "user", "content": "I changed my trip to Thursday."}
                ],
            ),
        ]
        self.history, self.dates = normalize(self.sessions)

    def test_annotations_do_not_reach_reader(self):
        templates = {
            "CONTEXT_TEMPLATE": "Records\n{memories}",
            "HM_ANSWER_PROMPT": "{context}\n{question}",
        }
        rendered = []
        for marker in ("marker-1", "marker-2"):
            item = dict(
                question="When do I travel?",
                question_type=marker,
                difficulty=marker,
                evidence=[marker],
                answer=marker,
            )
            self.sessions[-1].update(questions=[item], memory_points=[marker])
            with TemporaryDirectory() as tmp:
                out = Path(tmp)
                (out / "prompts").mkdir()
                (row,) = stage((out, templates, 0, 0, {"sessions": self.sessions}))
                raw = (out / "prompts" / "0000.txt").read_bytes()
            self.assertEqual(row["golden_answer"], marker)
            self.assertEqual(row["key"], sha256(raw).hexdigest())
            self.assertNotIn(marker.encode(), raw)
            rendered.append(raw)
        self.assertEqual(*rendered)

    def test_retained_user_turns_define_coverage(self):
        result = [
            [self.dates[0], ["A", self.history[0][1]["content"]]],
            [self.dates[1], ["U", self.history[1][0]["content"]]],
        ]
        text = "\n".join(map(json.dumps, result))
        count = Counter()
        self.assertEqual(validate_history(text, self.dates, self.history, count), {1})
        self.assertEqual(count, {"turns": 2, "user_turns": 1})

    def test_source_mismatch_invalidates_audit(self):
        date = self.dates[0]
        user, reply = ["U", "I leave on Monday."], ["A", "Book an aisle seat?"]
        for turns in (
            [reply, user],
            [user, user],
            [["A", user[1]]],
            [["U", "Altered"]],
        ):
            with self.assertRaises(ValueError):
                validate_history(
                    json.dumps([date, *turns]), self.dates, self.history, Counter()
                )
