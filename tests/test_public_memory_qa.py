from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.public_memory_qa import (
    ReaderError, endpoint_url, parser, reader_messages, run, validate_records,
)


class PublicMemoryReaderTests(unittest.TestCase):
    def test_reader_uses_only_evidence_question_and_permitted_date(self):
        row = {"case_id": "hidden-id", "query": "What is the plan?", "context": "A plan.",
               "question_date": "2026-01-02", "answer": "FORBIDDEN GOLD",
               "category": "FORBIDDEN CATEGORY", "metrics": {"gold": "FORBIDDEN LABEL"}}
        messages = reader_messages(row)
        serialized = json.dumps(messages)
        self.assertNotIn("FORBIDDEN", serialized)
        self.assertNotIn("hidden-id", serialized)
        self.assertEqual(json.loads(messages[1]["content"]), {
            "question": "What is the plan?", "question_date": "2026-01-02",
            "memory_records": "A plan."})

    def test_reference_coverage_duplicate_and_changed_questions_fail(self):
        row = {"case_id": "q1", "query": "Question one?", "context": "text"}
        refs = {"q1": "Question one?", "q2": "Question two?"}
        with self.assertRaisesRegex(ValueError, "incomplete"):
            validate_records([row], refs)
        validate_records([row], refs, allow_partial=True)
        with self.assertRaisesRegex(ValueError, "unique"):
            validate_records([row, row], refs, allow_partial=True)
        with self.assertRaisesRegex(ValueError, "changed"):
            validate_records([{**row, "query": "A different question"}], refs, allow_partial=True)

    def test_missing_or_modified_reference_date_is_rejected(self):
        row = {"case_id": "q", "query": "When?", "context": "Evidence"}
        refs = {"q": "When?"}
        dates = {"q": "2026/01/02 (Fri) 10:00"}
        for value in (None, "2024/01/02", "FORBIDDEN LABEL"):
            current = dict(row)
            if value is not None:
                current["question_date"] = value
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "date differs"):
                validate_records([current], refs, reference_dates=dates)
        validate_records([{**row, "question_date": dates["q"]}], refs, reference_dates=dates)

    def test_endpoint_does_not_accept_credentials_or_remote_cleartext(self):
        self.assertEqual(endpoint_url("http://127.0.0.1:8000/v1"),
                         "http://127.0.0.1:8000/v1/chat/completions")
        for url in ("http://example.com/v1", "https://key@example.com/v1",
                    "https://example.com/v1?api_key=secret", "file:///tmp/key"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                endpoint_url(url)

    def setup_run(self, root, *, calls="1"):
        data = [{"question_id": f"q{i}", "question": f"Question {i}?", "question_date": "2026/01/02 (Fri) 10:00",
                 "answer": "GOLD_NOT_FOR_READER"} for i in range(2)]
        retrieval = [{"case_id": q["question_id"], "query": q["question"],
                      "question_date": q["question_date"],
                      "context": "Retained evidence"} for q in data]
        (root / "reference.json").write_text(json.dumps(data))
        (root / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in retrieval))
        return parser().parse_args([
            "--retrieval", str(root / "results.jsonl"), "--reference-data", str(root / "reference.json"),
            "--dataset", "longmemeval", "--output", str(root / "answers"),
            "--model", "explicit-test-model", "--api-key-env", "MEMORY_QA_TEST_KEY",
            "--max-api-calls", calls])

    def test_call_budget_and_resume_do_not_drop_cases_or_repeat_success(self):
        seen = []

        def reader(url, key, payload, timeout):
            self.assertNotIn("GOLD_NOT_FOR_READER", json.dumps(payload))
            seen.append(payload["messages"])
            return {"hypothesis": "An answer", "usage": {"total_tokens": 20}}

        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"MEMORY_QA_TEST_KEY": "test-key"}):
            root = Path(directory)
            args = self.setup_run(root)
            with contextlib.redirect_stdout(io.StringIO()):
                first = run(args, transport=reader)
                self.assertEqual(first["status"], "incomplete")
                self.assertEqual(first["successful_cases"], 1)
                self.assertFalse((args.output / "longmemeval-hypotheses.jsonl").exists())
                second = run(args, transport=reader)
                third = run(args, transport=reader)
            self.assertEqual(second["status"], "complete")
            self.assertEqual(third["api_calls_this_invocation"], 0)
            self.assertEqual(len(seen), 2)
            exported = [json.loads(line) for line in
                        (args.output / "longmemeval-hypotheses.jsonl").read_text().splitlines()]
            self.assertEqual({x["question_id"] for x in exported}, {"q0", "q1"})

    def test_failed_reader_is_recorded_and_requires_explicit_retry(self):
        def failure(*args):
            raise ReaderError("reader HTTP 400")

        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"MEMORY_QA_TEST_KEY": "test-key"}):
            args = self.setup_run(Path(directory), calls="2")
            with contextlib.redirect_stdout(io.StringIO()):
                result = run(args, transport=failure)
                resumed = run(args, transport=lambda *a: self.fail("must not retry silently"))
            self.assertEqual(result["failed_cases"], 2)
            self.assertEqual(resumed["api_calls_this_invocation"], 0)
            self.assertFalse((args.output / "longmemeval-hypotheses.jsonl").exists())

    def test_crash_preserves_uncertain_call_receipt_and_blocks_auto_retry(self):
        def interrupted(*args):
            raise RuntimeError("simulated process interruption")

        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"MEMORY_QA_TEST_KEY": "test-key"}):
            args = self.setup_run(Path(directory))
            with self.assertRaises(RuntimeError):
                run(args, transport=interrupted)
            self.assertTrue((args.output / "inflight.json").exists())
            with self.assertRaisesRegex(ValueError, "interrupted API call"):
                run(args, transport=lambda *a: self.fail("must not repeat uncertain call"))

    def test_resume_rejects_changed_model(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"MEMORY_QA_TEST_KEY": "test-key"}):
            args = self.setup_run(Path(directory), calls="0")
            run(args)
            args.model = "different-model"
            with self.assertRaisesRegex(ValueError, "configuration/input changed"):
                run(args)


if __name__ == "__main__":
    unittest.main()
