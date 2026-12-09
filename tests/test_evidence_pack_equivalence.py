from __future__ import annotations

import argparse
from contextlib import redirect_stdout
import copy
import gzip
import io
import json
import os
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

from benchmarks import evidence_pack_equivalence as evaluation
from memory_book import text
from memory_book._text_backend import BACKEND_NAME


class NoShuffle:
    def shuffle(self, values):
        pass


class PairedQueryContractTests(unittest.TestCase):
    @staticmethod
    def response(latency=1):
        return {"context": "A source excerpt.", "results": [{"id": "p1", "score": 1.0}],
                "nested": {"latency_ms": 5}, "latency_ms": latency}

    def test_only_top_level_latency_is_ignored_and_order_is_balanced(self):
        orders = []
        sentinel_book = object()
        options = {"project": "exact-project", "budget_chars": 2400}

        def arm(name):
            def call(book, query, **received):
                self.assertIs(book, sentinel_book)
                self.assertEqual(query, "synthetic query")
                self.assertEqual(received, options)
                orders.append(name)
                return self.response(latency=len(orders))
            return call

        warm, rounds, checksum, warm_order = evaluation.paired_query(
            sentinel_book, "synthetic query", options, arm("reference"), arm("candidate"),
            4, random.Random(20261209))
        self.assertEqual(orders.count("reference"), 5)
        self.assertEqual(orders.count("candidate"), 5)
        self.assertEqual(orders[:2], warm_order)
        self.assertEqual([row["first"] for row in rounds].count("reference"), 2)
        self.assertEqual([row["first"] for row in rounds].count("candidate"), 2)
        self.assertNotIn("latency_ms", warm["reference"])
        self.assertEqual(warm["reference"]["nested"]["latency_ms"], 5)
        self.assertEqual(checksum, evaluation.digest(evaluation.canonical(warm["reference"])))

    def test_nested_latency_or_metadata_difference_is_a_real_mismatch(self):
        for mutation in (lambda value: value["nested"].update(latency_ms=6),
                         lambda value: value["results"][0].update(score=1.0001)):
            def candidate(*args, **kwargs):
                value = self.response()
                mutation(value)
                return value

            with self.assertRaises(evaluation.PayloadMismatch) as caught:
                evaluation.paired_query(None, "q", {}, lambda *a, **k: self.response(),
                                        candidate, 4, NoShuffle())
            self.assertEqual(caught.exception.details["phase"], "warmup")
            self.assertNotEqual(caught.exception.details["expected_sha256"],
                                caught.exception.details["actual_sha256"])

    def test_shared_mutable_response_cannot_rewrite_the_reference(self):
        shared = self.response()

        def reference(*args, **kwargs):
            return shared

        def candidate(*args, **kwargs):
            shared["results"][0]["score"] = 9.0
            return shared

        with self.assertRaises(evaluation.PayloadMismatch) as caught:
            evaluation.paired_query(None, "q", {}, reference, candidate, 4, NoShuffle())
        self.assertEqual(caught.exception.details["expected"]["results"][0]["score"], 1.0)
        self.assertEqual(caught.exception.details["actual"]["results"][0]["score"], 9.0)

    def test_a_timed_only_difference_keeps_round_arm_and_order(self):
        calls = 0

        def candidate(*args, **kwargs):
            nonlocal calls
            calls += 1
            value = self.response()
            if calls > 1:
                value["context"] = "Changed after warmup."
            return value

        with self.assertRaises(evaluation.PayloadMismatch) as caught:
            evaluation.paired_query(None, "q", {}, lambda *a, **k: self.response(),
                                    candidate, 4, NoShuffle())
        detail = caught.exception.details
        self.assertEqual((detail["phase"], detail["arm"], detail["round"]), ("timed", "candidate", 1))
        self.assertEqual(detail["order"], ("reference", "candidate"))

    def test_invalid_round_counts_fail_before_calling_either_arm(self):
        def unexpected(*args, **kwargs):
            raise AssertionError("recall should not run")

        for repeats in (True, 0, 1, 3, 4.0):
            with self.subTest(repeats=repeats), self.assertRaises(ValueError):
                evaluation.paired_query(None, "q", {}, unexpected, unexpected, repeats, NoShuffle())


class FreezeIntegrityTests(unittest.TestCase):
    def test_changed_missing_and_escaping_sources_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source.py"
            source.write_text("original")
            frozen = {"source.py": evaluation.file_digest(source)}
            evaluation.check_sources(root, frozen, required=["source.py"])
            with self.assertRaisesRegex(ValueError, "omits required"):
                evaluation.check_sources(root, frozen, required=["missing.py"])
            source.write_text("changed")
            with self.assertRaisesRegex(ValueError, "source differs"):
                evaluation.check_sources(root, frozen)
            for name in ("../outside.py", str(source.resolve())):
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, "inside the repository"):
                    evaluation.check_sources(root, {name: "0" * 64})
            with self.assertRaisesRegex(ValueError, "empty source freeze"):
                evaluation.check_sources(root, {})

    @unittest.skipUnless(hasattr(os, "symlink"), "requires symbolic link support")
    def test_a_source_symlink_cannot_escape_the_frozen_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            scope = root / "scope"
            scope.mkdir()
            outside = root / "outside.py"
            outside.write_text("outside")
            try:
                (scope / "link.py").symlink_to(outside)
            except OSError as exc:
                self.skipTest(f"symbolic links unavailable: {exc}")
            with self.assertRaisesRegex(ValueError, "inside the repository"):
                evaluation.check_sources(scope, {"link.py": evaluation.file_digest(outside)})

    def test_timing_summary_uses_every_call_and_per_query_pairing(self):
        records = [{"rounds": [{"reference_seconds": 2.0, "candidate_seconds": 1.0}] * 4},
                   {"rounds": [{"reference_seconds": 4.0, "candidate_seconds": 3.0}] * 4}]
        summary = evaluation.timing_summary(records)
        self.assertEqual(summary["reference"]["timed_calls"], 8)
        self.assertEqual(summary["candidate"]["mean_seconds"], 2.0)
        self.assertEqual(summary["candidate_over_reference_mean"], 2 / 3)
        self.assertEqual(summary["median_of_paired_query_ratios"], 0.625)
        with self.assertRaisesRegex(ValueError, "empty comparison"):
            evaluation.timing_summary([])


class EvaluationRunContractTests(unittest.TestCase):
    def setUp(self):
        # Synthetic protocol fixtures stay under ROOT so the same path and
        # source-coverage checks as the hosted run remain active.
        self.temporary = tempfile.TemporaryDirectory(prefix=".equivalence-test-", dir=evaluation.ROOT)
        self.root = Path(self.temporary.name)
        self.serial = 0

    def tearDown(self):
        self.temporary.cleanup()

    def fixture(self, dataset="locomo", segmentation="adaptive"):
        self.serial += 1
        directory = self.root / str(self.serial)
        directory.mkdir()
        rows = []
        for number in range(2):
            gid = f"synthetic-{number}" + ("_abs" if dataset == "longmemeval" and number else "")
            if dataset == "locomo":
                row = {"sample_id": gid, "conversation": {
                    "speaker_a": "Ada", "speaker_b": "Ben",
                    "session_1_date_time": "1:56 pm on 8 May, 2023",
                    "session_1": [{"speaker": "Ada", "dia_id": "D1:1",
                                   "text": "My boat is called Osprey."}]},
                    "qa": [{"question": "What is the boat called?", "answer": "GOLD_SENTINEL",
                            "evidence": ["D1:1"], "category": 4}]}
            else:
                row = {"question_id": gid, "question_type": "single-session-user",
                       "question": "What is the boat called?", "question_date": "2023/05/30 (Tue) 23:40",
                       "answer": "GOLD_SENTINEL", "answer_session_ids": ["answer_source"],
                       "haystack_session_ids": ["answer_source"],
                       "haystack_dates": ["2023/05/20 (Sat) 02:21"],
                       "haystack_sessions": [[{"role": "user", "content": "My boat is called Osprey.",
                                               "has_answer": True}]]}
            rows.append(row)
        data = evaluation.canonical(rows)
        input_path = directory / "input.json"
        input_path.write_bytes(data)
        groups = [evaluation.group_id(dataset, row) for row in rows]
        ids = [gid + "/q0" if dataset == "locomo" else gid for gid in groups]
        pin = {"sha256": evaluation.digest(data), "bytes": len(data), "groups": 2, "queries": 2,
               "splits": {split: {"group_ids": [groups[index]], "case_ids": [ids[index]],
                                   "groups": 1, "queries": 1,
                                   "case_ids_sha256": evaluation.digest(evaluation.canonical([ids[index]]))}
                          for index, split in enumerate(("development", "test"))}}
        protocol_path = directory / "protocol.json"
        protocol_path.write_bytes(evaluation.canonical({"datasets": {dataset: pin}}))
        protocol_relative = protocol_path.relative_to(evaluation.ROOT).as_posix()
        source_names = [*evaluation.source_paths(evaluation.ROOT), protocol_relative]
        freeze = {"schema": evaluation.FREEZE_SCHEMA, "segmentation_modes": ["adaptive", "turn", "session"],
                  "datasets": ["locomo", "longmemeval"], "repeats": 4, "seed": 20261209,
                  "warmup_pairs_per_query": 1, "payload_excluded_fields": ["latency_ms"],
                  "python_hash_seed": os.environ.get("PYTHONHASHSEED"), "backend": "python",
                  "recall_options": {"budget_chars": 2400, "limit": 5, "temporal": "relevance",
                                     "coverage": False, "use_cache": False,
                                     "candidate_limit": 20, "page_prior": 0.25},
                  "ingestion": {"max_page_chars": 900, "min_page_chars": 400, "cache_size": 0},
                  "protocol_path": protocol_relative,
                  "dataset_denominators": {dataset: {
                      "cases": 2, "groups": 2, "case_ids_sha256": evaluation.digest(evaluation.canonical(ids)),
                      "group_ids_sha256": evaluation.digest(evaluation.canonical(groups)),
                      "original_data_sha256": pin["sha256"], "original_data_bytes": pin["bytes"]}},
                  "sources": {name: evaluation.file_digest(evaluation.ROOT / name) for name in source_names}}
        freeze_path = directory / "freeze.json"
        freeze_path.write_bytes(evaluation.canonical(freeze))
        args = argparse.Namespace(dataset=dataset, input=input_path, output=directory / "output",
                                  segmentation=segmentation, freeze=freeze_path, repeats=4, seed=20261209)
        return args, ids, freeze

    def run_quiet(self, args):
        with redirect_stdout(io.StringIO()):
            return evaluation.run(args)

    @unittest.skipUnless(BACKEND_NAME == "python", "paired timing is intentionally pinned to Python")
    def test_tiny_real_corpora_complete_every_case_in_all_six_matrix_cells(self):
        for dataset in ("locomo", "longmemeval"):
            for mode in ("adaptive", "turn", "session"):
                with self.subTest(dataset=dataset, mode=mode):
                    args, ids, _ = self.fixture(dataset, mode)
                    summary = self.run_quiet(args)
                    self.assertTrue(summary["complete"])
                    self.assertEqual(summary["cases"], 2)
                    self.assertEqual(summary["equal_payload_cases"], 2)
                    self.assertEqual(summary["timing"]["reference"]["timed_calls"], 8)
                    records = evaluation.verify_traces(args.output, ids, 4)
                    self.assertEqual([record["split"] for record in records], ["development", "test"])
                    self.assertFalse(list(args.output.rglob("*.db*")))
                    with gzip.open(args.output / "payloads.jsonl.gz", "rt", encoding="utf-8") as stream:
                        traces = list(stream)
                    self.assertNotIn("GOLD_SENTINEL", "".join(traces))
                    if dataset == "longmemeval":
                        for line in traces:
                            data = json.loads(line)
                            self.assertNotIn("answer_source", repr(data["reference"]))
                            self.assertNotIn("_abs", repr(data["reference"]))

    def test_freeze_types_and_corrupted_dataset_are_rejected_before_execution(self):
        args, _, freeze = self.fixture()
        freeze["recall_options"]["use_cache"] = 0
        args.freeze.write_bytes(evaluation.canonical(freeze))
        with self.assertRaisesRegex(ValueError, "recall policy"):
            evaluation.read_freeze(args.freeze)
        args, _, _ = self.fixture()
        args.input.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "pinned original dataset"):
            self.run_quiet(args)
        self.assertFalse(args.output.exists())

    @unittest.skipUnless(BACKEND_NAME == "python", "paired timing is intentionally pinned to Python")
    def test_loaded_module_shadowing_is_a_recorded_failure(self):
        args, _, _ = self.fixture()
        with patch.object(text, "__file__", str(self.root / "other-text.py")):
            with self.assertRaisesRegex(ValueError, "different source file"):
                self.run_quiet(args)
        failure = json.loads((args.output / "failure.json").read_text())
        self.assertEqual(failure["phase"], "runtime_binding")
        self.assertEqual(failure["completed_cases"], 0)

    @unittest.skipUnless(BACKEND_NAME == "python", "paired timing is intentionally pinned to Python")
    def test_a_delegating_candidate_cannot_be_reported_as_fast_execution(self):
        args, _, _ = self.fixture()
        with patch("memory_book.evidence_pack_fast._ordinary_runtime", return_value=False):
            with self.assertRaisesRegex(ValueError, "would delegate"):
                self.run_quiet(args)
        failure = json.loads((args.output / "failure.json").read_text())
        self.assertFalse(failure["complete"])
        self.assertEqual(failure["completed_cases"], 0)
        self.assertFalse((args.output / "summary.json").exists())

    @unittest.skipUnless(BACKEND_NAME == "python", "paired timing is intentionally pinned to Python")
    def test_mismatch_payload_and_its_hash_survive_database_cleanup(self):
        args, ids, _ = self.fixture()
        mismatch = evaluation.PayloadMismatch("timed", "candidate", 2,
                                              ("candidate", "reference"),
                                              {"context": "original"}, {"context": "different"})
        with patch.object(evaluation, "paired_query", side_effect=mismatch):
            with self.assertRaises(evaluation.PayloadMismatch):
                self.run_quiet(args)
        failure = json.loads((args.output / "failure.json").read_text())
        details = json.loads(gzip.decompress((args.output / "mismatch.json.gz").read_bytes()))
        self.assertEqual(details["case_id"], ids[0])
        self.assertEqual((details["phase"], details["round"], details["arm"]), ("timed", 2, "candidate"))
        self.assertEqual(failure["mismatch_sha256"], evaluation.file_digest(args.output / "mismatch.json.gz"))
        self.assertFalse(list(args.output.rglob("*.db*")))

    @unittest.skipUnless(BACKEND_NAME == "python", "paired timing is intentionally pinned to Python")
    def test_interruption_keeps_completed_trace_and_failure_denominator(self):
        args, ids, _ = self.fixture()
        ordinary = evaluation.paired_query
        calls = 0

        def interrupt(*arguments, **keywords):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise KeyboardInterrupt("synthetic interruption")
            return ordinary(*arguments, **keywords)

        with patch.object(evaluation, "paired_query", side_effect=interrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.run_quiet(args)
        failure = json.loads((args.output / "failure.json").read_text())
        self.assertEqual(failure["completed_cases"], 1)
        self.assertEqual(failure["case_id"], ids[1])
        self.assertEqual(failure["error_type"], "KeyboardInterrupt")
        with gzip.open(args.output / "payloads.jsonl.gz", "rt", encoding="utf-8") as stream:
            self.assertEqual([json.loads(line)["case_id"] for line in stream], ids[:1])
        self.assertFalse((args.output / "summary.json").exists())
        self.assertFalse(list(args.output.rglob("*.db*")))

    @unittest.skipUnless(BACKEND_NAME == "python", "paired timing is intentionally pinned to Python")
    def test_final_source_guard_failure_never_publishes_a_completion_receipt(self):
        args, _, _ = self.fixture()
        ordinary = evaluation.check_sources
        calls = 0

        def fail_final(*arguments, **keywords):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise ValueError("source changed during run")
            return ordinary(*arguments, **keywords)

        with patch.object(evaluation, "check_sources", side_effect=fail_final):
            with self.assertRaisesRegex(ValueError, "source changed"):
                self.run_quiet(args)
        failure = json.loads((args.output / "failure.json").read_text())
        self.assertEqual(failure["phase"], "completion_and_source_recheck")
        self.assertEqual(failure["completed_cases"], 2)
        self.assertFalse((args.output / "summary.json").exists())

    @unittest.skipUnless(BACKEND_NAME == "python", "paired timing is intentionally pinned to Python")
    def test_readback_rejects_missing_payloads_and_unbalanced_rounds(self):
        args, ids, _ = self.fixture()
        self.run_quiet(args)
        path = args.output / "per-query.jsonl"
        rows = [json.loads(line) for line in path.read_bytes().splitlines()]
        original = path.read_bytes()
        rows[0]["rounds"][0]["first"] = rows[0]["rounds"][1]["first"] = "invalid-arm"
        path.write_bytes(b"\n".join(evaluation.canonical(row) for row in rows) + b"\n")
        with self.assertRaisesRegex(ValueError, "not balanced"):
            evaluation.verify_traces(args.output, ids, 4)
        path.write_bytes(original)
        payload_path = args.output / "payloads.jsonl.gz"
        first_line = gzip.decompress(payload_path.read_bytes()).splitlines()[0]
        payload_path.write_bytes(gzip.compress(first_line + b"\n", mtime=0))
        with self.assertRaisesRegex(ValueError, "payload trace is incomplete"):
            evaluation.verify_traces(args.output, ids, 4)

    def test_existing_output_is_never_overwritten(self):
        args, _, _ = self.fixture()
        args.output.mkdir()
        previous = args.output / "previous.txt"
        previous.write_text("prior run remains intact")
        with self.assertRaises(FileExistsError):
            self.run_quiet(args)
        self.assertEqual(previous.read_text(), "prior run remains intact")
        self.assertEqual(list(args.output.iterdir()), [previous])


if __name__ == "__main__":
    unittest.main()
