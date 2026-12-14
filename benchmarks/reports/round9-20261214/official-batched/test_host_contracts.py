"""Small host-gate negative controls; no benchmark/provider execution."""
from __future__ import annotations

import argparse
from copy import deepcopy
import gzip
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from audit_common import COPIES, IMPLEMENTATION, load_plan, require, write
from host import checked_archive_members, compress_exact, verify_prerequisite_records


def prerequisite_fixture():
    source = {key: "1" * 64 for key in COPIES}
    plan = {"source_hashes": source, "core_source_hashes": {"source.py": "2" * 64}}
    validation = {"source_commit": "3" * 40, "workflow_run_id": "123",
                  **{key: {"sha256": str(index) * 64} for index, key in
                     enumerate(("contracts", "synthetic", "replay", "authorization", "replay_plan"), 1)}}
    groups = [{"name": name, "tests_run": number, "successes": number, "status": "PASS",
               "failures": 0, "errors": 0, "skips": 0, "expected_failures": 0, "unexpected_successes": 0}
              for name, number in (("upstream-guarded", 52), ("shared-ranking", 7), ("batched-anchors", 13))]
    replay = {"status": "PASS_ALL776_EXACT_SOURCE_REPLAY", "completed_queries": 776, "official_scorer_calls": 776,
              "candidate_implementation": IMPLEMENTATION, "joined_token_max": 4096,
              "source_commit": validation["source_commit"],
              "plan_sha256": validation["replay_plan"]["sha256"],
              **{key: True for key in ("exact_frozen_control_spans_and_guards", "exact_optimized_spans_and_guards",
                 "exact_original_official_scored_rows", "all_original_source_slices_verified", "source_runtime_inputs_unchanged")},
              **{key: 0 for key in ("model_inference_calls", "paid_model_calls", "official_cli_invocations", "native_store_ingestions")}}
    manifest = {path: {"sha256": validation[key]["sha256"]} for key, path in
                {"contracts": "contracts/summary.json", "synthetic": "synthetic/results.json",
                 "replay": "full776-replay/summary.json", "authorization": "authorization-verification.json"}.items()}
    manifest["synthetic/raw-calls.jsonl"] = {"sha256": "6" * 64}
    records = {
        "contracts": {"status": "PASS_CURRENT_NATIVE_CONTRACTS_NO_SKIPS", "tests_run": 72, "groups": groups,
                      "runtime": {"backend": "native"}, "project_head": validation["source_commit"],
                      "benchmark_or_scorer_invocations": 0},
        "synthetic": {"status": "PASS_COMPLETE_SYNTHETIC_PARITY", "total_timed_calls": 1440, "rounds": 12,
                      "repetitions_per_round_per_arm": 5, "raw_calls_sha256": "6" * 64,
                      "source_head": validation["source_commit"], "runtime": {"text_backend": "native", "tiktoken": "0.12.0"},
                      "groups": [{"group": f"{sections}/Q{query}/{mode}", "exact_receipts": True,
                                  "timings": {key: {"samples": 60, "p50_ms": 1.0, "p95_ms": 2.0,
                                                    "min_ms": 0.5, "max_ms": 3.0} for key in ("shared", "batched")},
                                  "paired_rounds": list(range(12))} for sections in (16, 128, 512)
                                 for query in (1, 2) for mode in ("cold-normalizer", "warm-normalizer")]},
        "replay": replay,
        "replay_plan": {"draft": False, "execution_authorized": True, **deepcopy(plan)},
        "synthetic_plan": {"status": "frozen", "execution_authorized": True, "total_timed_calls": 1440,
                           "source_hashes": deepcopy(source)},
        "authorization": {"head": validation["source_commit"], "run_id": validation["workflow_run_id"]},
        "artifact_manifest": {"files": manifest},
    }
    return records, validation, plan


class HostGateTests(unittest.TestCase):
    def rejects(self, mutate):
        records, validation, plan = prerequisite_fixture()
        mutate(records, validation, plan)
        with self.assertRaises(ValueError):
            verify_prerequisite_records(records, validation, plan)

    def test_complete_prerequisite_records_pass(self):
        verify_prerequisite_records(*prerequisite_fixture())

    def test_draft_plan_cannot_execute(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "plan.json"
            path.write_text(json.dumps({"draft": True, "execution_authorized": False}))
            with self.assertRaisesRegex(ValueError, "draft or unauthorized"):
                load_plan(path)

    def test_false_authorization_cannot_execute(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "plan.json"
            path.write_text(json.dumps({"draft": False, "execution_authorized": False}))
            with self.assertRaisesRegex(ValueError, "draft or unauthorized"):
                load_plan(path)

    def test_prior_skipped_contract_is_rejected(self):
        self.rejects(lambda r, v, p: r["contracts"]["groups"][1].update(skips=1))

    def test_prior_incomplete_timing_is_rejected(self):
        self.rejects(lambda r, v, p: r["synthetic"].update(total_timed_calls=1439))

    def test_prior_changed_native_core_is_rejected(self):
        self.rejects(lambda r, v, p: r["replay_plan"]["core_source_hashes"].update({"source.py": "9" * 64}))

    def test_prior_changed_candidate_is_rejected(self):
        self.rejects(lambda r, v, p: r["replay_plan"]["source_hashes"].update({next(iter(COPIES)): "9" * 64}))

    def test_prior_incomplete_replay_is_rejected(self):
        self.rejects(lambda r, v, p: r["replay"].update(completed_queries=775))

    def test_wrong_artifact_receipt_is_rejected(self):
        self.rejects(lambda r, v, p: r["artifact_manifest"]["files"]["synthetic/results.json"].update(sha256="9" * 64))

    def test_wrong_hosted_run_id_is_rejected(self):
        self.rejects(lambda r, v, p: r["authorization"].update(run_id="124"))

    def test_duplicate_or_symlink_archive_members_rejected(self):
        for mode in ("duplicate", "symlink"):
            with self.subTest(mode=mode), zipfile.ZipFile(io.BytesIO(), "w") as bundle:
                if mode == "duplicate":
                    bundle.writestr("corpus/file.txt", b"source")
                    bundle.writestr("corpus/./file.txt", b"another")
                else:
                    member = zipfile.ZipInfo("corpus/link")
                    member.create_system = 3
                    member.external_attr = 0o120777 << 16
                    bundle.writestr(member, b"../../outside")
                with self.assertRaises(ValueError):
                    checked_archive_members(bundle, Path("unused-extraction-destination"))

    def test_evidence_compression_retains_exact_partial_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            source, target = Path(temporary) / "source", Path(temporary) / "copy.gz"
            original = b'{"partial": true}\n\x00\xff'
            source.write_bytes(original)
            proof = compress_exact(source, target)
            self.assertEqual(gzip.decompress(target.read_bytes()), original)
            self.assertEqual(proof["source_bytes"], len(original))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(HostGateTests))
    passed = result.testsRun == 12 and result.wasSuccessful() and not result.skipped
    report = {"status": "PASS" if passed else "FAIL", "tests_run": result.testsRun,
              "failures": len(result.failures), "errors": len(result.errors), "skips": len(result.skipped),
              "benchmark_data_loaded": False, "provider_contract_runs": 0, "official_cli_invocations": 0,
              "scope": "Small synthetic host-gate records and ZIP/compression fixtures; no provider, benchmark or score run."}
    if args.report:
        write(args.report, report)
    require(passed, "Complete zero-skip host-gate controls did not pass")
