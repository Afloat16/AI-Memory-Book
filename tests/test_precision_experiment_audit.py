"""Corruption controls for the independent, offline precision-results audit."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from benchmarks import audit_precision_experiment as audit


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def seed():
    return [{"_id": name, "user_id": "test-user", "scope": ["work"],
             "type": "open_question" if name == "question" else "decision",
             "pinned": name in {"pinned", "question"}}
            for name in ("signal", "noise", "pinned", "question")]


def single_case():
    return {"caseId": "independent-case", "category": "Synthetic retrieval", "description": "Find the signal",
            "query": "signal", "scope": ["work"],
            "expect": {"relevantBeliefs": {"shouldOnlyInclude": ["signal"]},
                       "pinnedFacts": {"mustInclude": ["pinned"]},
                       "openQuestions": {"mustInclude": ["question"]},
                       "personaPrelude": {"contains": ["precise"]}}}


def single_row():
    return {"caseId": "independent-case", "category": "Synthetic retrieval", "description": "Find the signal",
            "pinnedBeliefs": ["pinned"], "relevantBeliefs": ["signal", "noise"],
            "retrievedQuestions": ["question"], "retrievalPrecision": 0.5,
            "retrievalRecall": 1.0, "pinnedCoverage": 1.0, "passed": False,
            "failures": ["unexpected belief in relevantBeliefs: noise"], "retrievalLatencyMs": 2.5}


def single_report():
    # Hand-calculated expected record, independent of the auditor's aggregation.
    return {"provider": "ai-memory-book", "cases": [single_row()],
            "provenance": {"provider": "ai-memory-book", "benchmarkCommit": audit.BENCHMARK_COMMIT},
            "retrieval": {"meanLatencyMs": 2.5, "p50LatencyMs": 2.5, "p95LatencyMs": 2.5,
                          "caseCount": 1, "totalCases": 1, "totalPassed": 0, "passRate": 0.0,
                          "meanPrecision": 0.5, "meanRecall": 1.0, "activeRetrievalPasses": 0,
                          "passTypes": {"activeRetrieval": 0, "structural": 0, "triviallyEmpty": 0},
                          "categories": [{"category": "Synthetic retrieval", "caseCount": 1,
                                          "passed": 0, "failed": 1, "meanPrecision": 0.5, "meanRecall": 1.0}]},
            "ingestion": {"beliefCount": 4, "totalMs": 10, "meanPerBeliefMs": 2.5,
                          "perBelief": [{"beliefId": b["_id"], "latencyMs": i}
                                        for i, b in enumerate(seed(), 1)]}}


class ScoringAuditTests(unittest.TestCase):
    def checked_report(self, report):
        return audit.audit_report(report, [single_case()], seed(), [], persona="Be precise.")

    def test_independent_expected_ids_determine_precision_and_failure(self):
        result = self.checked_report(single_report())
        self.assertEqual(result["all_cases"]["precision"], {"mean": .5, "non_null_denominator": 1})
        self.assertEqual(result["failure_categories"], {"unexpected_belief": 1})
        for field, value in (("retrievalPrecision", 1), ("retrievalRecall", .5),
                             ("passed", True), ("failures", [])):
            forged = single_report()
            forged["cases"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.checked_report(forged)

    def test_forged_aggregate_and_category_means_are_rejected(self):
        for mutate in (lambda r: r["retrieval"].update(meanPrecision=1),
                       lambda r: r["retrieval"].update(activeRetrievalPasses=1),
                       lambda r: r["retrieval"].update(totalPassed=1),
                       lambda r: r["retrieval"]["categories"][0].update(meanRecall=.2),
                       lambda r: r["ingestion"].update(totalMs=0)):
            report = single_report()
            mutate(report)
            with self.assertRaises(ValueError):
                self.checked_report(report)

    def test_missing_duplicate_and_wrong_case_id_are_rejected(self):
        for rows in ([], [single_row(), single_row()], [{**single_row(), "caseId": "different"}]):
            report = single_report()
            report["cases"] = rows
            with self.assertRaisesRegex(ValueError, "cases"):
                self.checked_report(report)

    def test_pinned_question_and_persona_contracts_are_independently_checked(self):
        for field in ("pinnedBeliefs", "retrievedQuestions"):
            report = single_report()
            report["cases"][0][field] = []
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "deterministic"):
                self.checked_report(report)
        with self.assertRaisesRegex(ValueError, "failures"):
            audit.audit_report(single_report(), [single_case()], seed(), [], persona="Different persona.")

    def test_duplicate_observed_id_and_boolean_numeric_value_are_rejected(self):
        for field, value in (("relevantBeliefs", ["signal", "signal"]), ("retrievalRecall", True)):
            report = single_report()
            report["cases"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.checked_report(report)

    def test_no_result_with_no_gold_is_null_but_missing_gold_is_zero(self):
        row, case = single_row(), single_case()
        row.update(relevantBeliefs=[], retrievalPrecision=None, retrievalRecall=None,
                   failures=[], passed=True)
        case["expect"]["relevantBeliefs"]["shouldOnlyInclude"] = []
        audited = audit.score_case(row, case, seed(), persona="Be precise.")
        case["expect"]["relevantBeliefs"]["shouldOnlyInclude"] = ["signal"]
        row.update(retrievalPrecision=0.0, retrievalRecall=0.0, passed=False,
                   failures=["missing expected belief: signal"])
        missing = audit.score_case(row, case, seed(), persona="Be precise.")
        metrics = audit.metric_summary([audited, missing])
        self.assertEqual(metrics["cases"], 2)
        self.assertEqual(metrics["precision"], {"mean": 0.0, "non_null_denominator": 1})
        self.assertEqual(metrics["recall"], {"mean": 0.0, "non_null_denominator": 1})

    def test_session_noise_missing_evidence_and_unsaved_question_reconstruction(self):
        case = {"turnIndex": 3, "scope": ["work"],
                "expect": {"relevantBeliefs": {"shouldOnlyInclude": ["signal"]},
                           "openQuestions": {"mustInclude": ["question"]},
                           "noiseCheck": {"mustNotSurface": ["noise"]}}}
        row = {"caseId": "dialogue", "category": "Session-level noise isolation", "turnIndex": 3,
               "retrievedBeliefIds": ["noise"], "pinnedBeliefIds": ["pinned"],
               "noiseBeliefIds": ["noise"], "retrievalPrecision": 0.0, "retrievalRecall": 0.0,
               "driftScore": 1.0, "passed": False, "retrievalLatencyMs": 1.0,
               "failures": ["turn 3: unexpected relevant belief: noise",
                            "turn 3: missing expected belief: signal", "turn 3: noise belief surfaced: noise"]}
        scored = audit.score_case(row, case, seed(), session=True)
        self.assertEqual(scored["failure_categories"], {"unexpected_belief": 1, "missing_belief": 1, "noise_belief": 1})
        changed = seed()
        changed[-1]["resolved_at"] = "2026-01-01"
        with self.assertRaisesRegex(ValueError, "failures"):
            audit.score_case(row, case, changed, session=True)
        row["noiseBeliefIds"] = []
        with self.assertRaisesRegex(ValueError, "noise IDs"):
            audit.score_case(row, case, seed(), session=True)

    def test_tap_skips_missing_cases_or_wrong_outcomes_are_rejected(self):
        rows = [{"caseId": "independent-case", "passed": False}]
        good = "not ok 1 - [ai-memory-book] independent-case: Find the signal\n1..1\n"
        self.assertEqual(audit.verify_tap(good, rows, [single_case()]), 1)
        for invalid in (good.replace("not ok", "ok"), good.replace("1..1", "1..2"),
                        good.replace("signal\n", "signal # SKIP\n"), good + "Bail out! error\n"):
            with self.assertRaises(ValueError):
                audit.verify_tap(invalid, rows, [single_case()])


class EvidenceIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def evidence(self):
        directory = self.root / "evidence"
        write(directory / "result.json", {"observed": "unchanged"})
        write(directory / "artifact-manifest.json", {"result.json": audit.sha((directory / "result.json").read_bytes())})
        return directory

    def test_manifest_rejects_modified_missing_or_unlisted_files(self):
        directory = self.evidence()
        self.assertEqual(audit.verify_manifest(directory)["hashed_files"], 1)
        original = (directory / "result.json").read_bytes()
        (directory / "result.json").write_text("{}\n")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            audit.verify_manifest(directory)
        (directory / "result.json").write_bytes(original)
        (directory / "unlisted.txt").write_text("extra")
        with self.assertRaisesRegex(ValueError, "exact evidence"):
            audit.verify_manifest(directory)
        (directory / "unlisted.txt").unlink()
        (directory / "result.json").unlink()
        with self.assertRaisesRegex(ValueError, "exact evidence"):
            audit.verify_manifest(directory)

    def test_archive_verifies_trusted_digest_and_each_extracted_byte(self):
        directory = self.evidence()
        archive = self.root / "original.zip"
        with zipfile.ZipFile(archive, "w") as bundle:
            for path in directory.iterdir():
                bundle.write(path, path.name)
        digest = audit.sha(archive.read_bytes())
        self.assertTrue(audit.verify_archive(archive, directory, "sha256:" + digest)["expected_digest_checked"])
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            audit.verify_archive(archive, directory, "0" * 64)
        (directory / "result.json").write_text("{}\n")
        with self.assertRaisesRegex(ValueError, "bytes differ"):
            audit.verify_archive(archive, directory)

    def test_ambiguous_json_and_escaping_paths_are_rejected(self):
        path = self.root / "duplicate.json"
        path.write_text('{"score": 0, "score": 1}')
        with self.assertRaisesRegex(ValueError, "duplicate JSON"):
            audit.read(path)
        for name in ("../outside", "/absolute", "a/../outside", "a\\file", "./normalized"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                audit.path_in(self.root, name)

    def test_source_freeze_rejects_changed_or_unfrozen_core(self):
        source = self.root / "source"
        paths = ("src/memory_book/__init__.py", "src/memory_book/selection.py", "driver.py")
        for name in paths:
            path = source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("# independent fixture\n")
        frozen = {"source_base_commit": "a" * 40,
                  "source_files": {name: audit.sha((source / name).read_bytes()) for name in paths}}
        with patch.object(audit, "SOURCE_INPUTS", ("driver.py",)):
            self.assertEqual(audit.verify_sources(source, frozen)["files"], 3)
            omitted = deepcopy(frozen)
            del omitted["source_files"][paths[1]]
            with self.assertRaisesRegex(ValueError, "omits"):
                audit.verify_sources(source, omitted)
            (source / paths[1]).write_text("# changed selection\n")
            with self.assertRaisesRegex(ValueError, "source differs"):
                audit.verify_sources(source, frozen)

    def test_protocol_compares_snapshot_and_worktree_with_git_blobs(self):
        upstream, source, evidence = (self.root / name for name in ("upstream", "source", "evidence"))
        upstream.mkdir()
        contents = {"src/scorer.ts": "// fixed scorer\n", "fixtures/cases.json": "[]\n",
                    "package.json": "{}\n", "package-lock.json": "{}\n", "tsconfig.json": "{}\n",
                    "SUBMITTING.md": "fixed protocol\n", "providers.config.json": '{"control": {}}\n'}
        for name, text in contents.items():
            path = upstream / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        subprocess.run(["git", "init", "-q"], cwd=upstream, check=True)
        subprocess.run(["git", "add", "."], cwd=upstream, check=True)
        subprocess.run(["git", "-c", "user.name=Audit test", "-c", "user.email=audit@example.invalid",
                        "-c", "commit.gpgsign=false", "commit", "-qm", "synthetic protocol"], cwd=upstream, check=True)
        commit = audit.git(upstream, "rev-parse", "HEAD").decode().strip()
        registration = {"ai-memory-book": {"supportsMultiScope": False}}
        write(source / "benchmarks/competitors/precisionmembench/providers_config.json", registration)
        registered = {"control": {}, **registration}
        snapshot = {"benchmark_commit": commit,
                    "files": {name: audit.sha((upstream / name).read_bytes()) for name in contents if name != "providers.config.json"},
                    "registered_providers_sha256": audit.sha((json.dumps(registered, indent=2, sort_keys=True) + "\n").encode())}
        write(evidence / "protocol-snapshot.json", snapshot)
        with patch.object(audit, "BENCHMARK_COMMIT", commit):
            self.assertTrue(audit.verify_protocol(upstream, evidence, source)["git_blobs_and_worktree_identical"])
            (upstream / "src/scorer.ts").write_text("// changed scorer\n")
            with self.assertRaisesRegex(ValueError, "Git blob differs"):
                audit.verify_protocol(upstream, evidence, source)
            (upstream / "src/scorer.ts").write_text(contents["src/scorer.ts"])
            del snapshot["files"]["src/scorer.ts"]
            write(evidence / "protocol-snapshot.json", snapshot)
            with self.assertRaisesRegex(ValueError, "omits"):
                audit.verify_protocol(upstream, evidence, source)

    def test_cli_refuses_to_write_inside_original_evidence(self):
        directory = self.evidence()
        argv = ["audit", "--upstream", str(self.root / "unused"), "--source-root", str(self.root),
                "--evidence", str(directory), "--output", str(directory / "audit.json")]
        with patch("sys.argv", argv), self.assertRaisesRegex(ValueError, "outside original evidence"):
            audit.main()
        self.assertFalse((directory / "audit.json").exists())


if __name__ == "__main__":
    unittest.main()
