"""Read-only independent audit of the one frozen Round8 hosted artifact.

Standard library only. This never imports a provider, loads the original corpus,
calls a scorer/ranker, reruns timing, or modifies any evidence/reference file.
Checks are data assertions, not unit tests. Git reads use the published tree.
"""
from __future__ import annotations

import argparse
import ast
from collections import Counter
from datetime import datetime, timezone
from functools import lru_cache
import gzip
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import stat
import statistics
import subprocess
import traceback
import zipfile

HERE = Path(__file__).resolve().parent
REL = "benchmarks/reports/round8-20261214/shared-ranking"
SOURCE = "0291ddbd022fb0b4819f845d4f27449b11a1db28"
TREE = "462c1bf47b6114f3c006e113ef0b299f047d8df4"
PARENT = "2e8b091266b39f6c48b31e3d404f0bc944013dec"
ARCHIVE_SHA = "66f7d42607efd1d4528b7fa61285023c876b8a3b94a8d595060424a78faa6d72"
PLAN_SHA = "458e5b6b4317e12b955a3c073091afa6bc63bb811660af50e5a97f811de4dd2e"
SYNTHETIC_PLAN_SHA = "c04b426a5ec9acef22e78c8f2fd36393ee80b7640f1f334aceff8e3f3b31b835"
HOST_PINS = {
    REL + "/hosted_runner.py": "06d55edde7c97b437203f038c02000c3c0b00bb1a405afd042017df98f0cbfb5",
    ".github/workflows/leaderboard-round8-shared-ranking.yml": "31c78975761a2bd25d215cc21597a970f278b87e8b2c9d87ebb41bf7f22cef12",
}
UPSTREAM = "595afd0c78c6721339880a2145b8087db6081310"
ANCESTOR = "da6766dbbc19e1771b7a5bf74b9f99887e8c28a9"
GROUPS = {"privacy_qa": 194, "contractnli": 194, "maud": 194, "cuad": 194}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def json_rows(raw):
    return [json.loads(line) for line in gzip.decompress(raw).splitlines() if line]


def when(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


class Audit:
    def __init__(self):
        self.category = "initialization"
        self.counts = Counter()
        self.report = {"schema": "round8-independent-artifact-audit-v1", "status": "AUDIT_IN_PROGRESS",
                       "source_commit": SOURCE, "source_tree": TREE, "run_id": 49200232525,
                       "unit_tests_executed": 0, "benchmark_executions": 0, "scorer_calls": 0,
                       "ranker_calls": 0, "scope": "Read-only archive, receipt, source-pin and arithmetic audit"}

    def check(self, condition, label):
        self.counts[self.category] += 1
        if not condition:
            raise ValueError(f"{self.category}: {label}")


def audit(repo, artifact, a):
    evidence = artifact / "evidence"
    read = lambda relative: json.loads((evidence / relative).read_bytes())
    raw = lambda relative: (evidence / relative).read_bytes()

    @lru_cache(maxsize=None)
    def committed(relative):
        return subprocess.check_output(["git", "-C", str(repo), "show", TREE + ":" + relative])

    def committed_pin(relative, expected):
        value = committed(relative)
        a.check(digest(value) == expected, "published source/evidence pin: " + relative)
        return value

    a.category = "archive_and_api_provenance"
    archive = artifact / "round8-shared-ranking-49200232525.zip"
    a.check(archive.stat().st_size == 386633, "original ZIP size")
    a.check(digest(archive.read_bytes()) == ARCHIVE_SHA, "original ZIP byte digest")
    api = json.loads((HERE / "github-provenance.json").read_bytes())
    a.check(api["run"]["id"] == 49200232525 and api["run"]["head_sha"] == SOURCE
            and api["run"]["run_attempt"] == 1 and api["run"]["status"] == "completed"
            and api["run"]["conclusion"] == "success" and api["run"]["event"] == "push", "actual run identity")
    a.check(api["public_repository"] is True and api["run"]["path"] == next(
        path for path in HOST_PINS if path.startswith(".github/")), "public standard workflow")
    a.check(api["commit"]["sha"] == SOURCE and api["commit"]["tree"] == TREE
            and api["commit"]["parents"] == [PARENT], "published commit/tree/parent")
    a.check(api["artifact"]["id"] == 16712540828 and api["artifact"]["size_in_bytes"] == 386633
            and api["artifact"]["digest"] == "sha256:" + ARCHIVE_SHA
            and api["artifact"]["workflow_run"]["id"] == 49200232525
            and api["artifact"]["workflow_run"]["head_sha"] == SOURCE, "independent API artifact identity")
    a.check(len(api["jobs"]) == 1 and api["jobs"][0]["id"] == 151355846129
            and api["jobs"][0]["conclusion"] == "success"
            and all(s["status"] == "completed" and s["conclusion"] == "success"
                    for s in api["jobs"][0]["steps"]), "one successful job and all steps")
    with zipfile.ZipFile(archive) as bundle:
        names = bundle.namelist()
        a.check(len(names) == len(set(names)) == 43, "complete nonduplicated archive")
        a.check(bundle.testzip() is None, "all ZIP CRCs")
        for item in bundle.infolist():
            path = PurePosixPath(item.filename)
            a.check(not path.is_absolute() and ".." not in path.parts and "\\" not in item.filename
                    and not stat.S_ISLNK(item.external_attr >> 16) and not item.is_dir(), "safe file member")
            a.check(bundle.read(item) == raw(item.filename), "extraction byte equality: " + item.filename)
    a.check({str(p.relative_to(evidence)) for p in evidence.rglob("*") if p.is_file()} == set(names),
            "evidence contains exactly original archive files")
    manifest = read("artifact-manifest.json")["files"]
    a.check(set(manifest) == set(names) - {"artifact-manifest.json"}, "manifest covers every other file")
    for relative, record in manifest.items():
        value = raw(relative)
        a.check(record == {"sha256": digest(value), "bytes": len(value)}, "manifest record: " + relative)
    provenance = json.loads((artifact / "provenance.json").read_bytes())
    a.check(provenance["archive_sha256"] == ARCHIVE_SHA and provenance["source_commit"] == SOURCE
            and provenance["artifact_id"] == 16712540828 and provenance["workflow_conclusion"] == "success",
            "root transport provenance agrees with independent API")
    a.report["archive"] = {"sha256": ARCHIVE_SHA, "bytes": 386633, "members": 43,
                           "manifest_files": len(manifest), "crc_and_extraction_exact": True}

    a.category = "activation_and_frozen_sources"
    plan = read("plan.json")
    synthetic_plan = read("synthetic-plan.json")
    a.check(raw("plan.json") == committed_pin(REL + "/plan.json", PLAN_SHA), "replay plan bytes")
    a.check(raw("full776-replay/plan.json") == raw("plan.json"), "inner replay plan exact")
    a.check(raw("synthetic-plan.json") == committed_pin(REL + "/synthetic-plan.json", SYNTHETIC_PLAN_SHA),
            "synthetic plan bytes")
    activation = read("hosted-execution.json")
    a.check(raw("hosted-execution.json") == committed(REL + "/hosted-execution.json"), "published activation bytes")
    a.check(activation["execution_authorized"] is True and activation["authorized_parent_commit"] == PARENT
            and activation["plan_sha256"] == PLAN_SHA and activation["synthetic_plan_sha256"] == SYNTHETIC_PLAN_SHA
            and activation["maximum_source_replays"] == activation["maximum_synthetic_attempt2_runs"] == 1
            and activation["full776_replay_invocations_before_dispatch"] == 0, "single reviewed activation")
    a.check(activation["runtime_checkout_commit"] == UPSTREAM and activation["original_fork_ancestor"] == ANCESTOR
            and activation["host_files"] == HOST_PINS, "explicit actual runtime and host pins")
    for relative, expected in {**plan["source_hashes"], **synthetic_plan["source_hashes"],
                               **plan["evidence_hashes"], **HOST_PINS}.items():
        committed_pin(relative, expected)
    host_ast = ast.parse(committed(REL + "/hosted_runner.py").decode())
    extras = next(ast.literal_eval(node.value) for node in host_ast.body if isinstance(node, ast.Assign)
                  and any(isinstance(target, ast.Name) and target.id == "EXTRA_PINS" for target in node.targets))
    for relative, expected in extras.items():
        committed_pin(relative, expected)
    for relative, expected in plan["core_source_hashes"].items():
        committed_pin("src/memory_book/" + relative, expected)
    auth = read("authorization-verification.json")
    a.check(auth["head"] == SOURCE and auth["parent"] == PARENT and auth["run_id"] == "49200232525"
            and auth["run_attempt"] == 1 and auth["prior_failure_preserved"] is True, "executed authorization")
    started = read("workflow-started.json")
    a.check(started["source_sha"] == SOURCE and started["run_id"] == "49200232525"
            and started["run_attempt"] == "1", "workflow start identity")
    for name in ("receipt.json", "results.json", "benchmark.log", "storage-diagnosis.json"):
        a.check(raw("synthetic-attempt1/" + name) == committed(REL + "/synthetic-attempt1/" + name),
                "prior failed attempt preserved: " + name)
    prior = read("synthetic-attempt1/receipt.json")
    a.check(digest(raw("synthetic-attempt1/receipt.json")) == activation["prior_attempt_receipt_sha256"]
            and prior["status"] == "failed" and prior["exit_code"] == 120
            and raw("synthetic-attempt1/results.json") == raw("synthetic-attempt1/benchmark.log") == b"",
            "empty failed attempt is not a successful result")
    a.report["prior_failure"] = {"preserved_exactly": True, "exit_code": 120,
                                  "process_seconds": prior["process_seconds"], "result_bytes": 0, "log_bytes": 0}

    a.category = "runtime_sources_and_inputs"
    bundles = [read(name) for name in ("synthetic-identity-before.json", "synthetic-identity-after.json",
                                      "replay-identity-before.json", "replay-identity-after.json")]
    sources = read("full776-replay/sources-before.json")
    runtime = read("full776-replay/runtime-before.json")
    a.check(all(bundle == {"sources": sources, "runtime": runtime} for bundle in bundles),
            "both phases and all wrapper snapshots have the same actual source/runtime identities")
    a.check(sources == read("full776-replay/sources-after.json") and runtime == read("full776-replay/runtime-after.json"),
            "inner replay source/runtime unchanged")
    field_map = {"project": "source_hashes", "evidence": "evidence_hashes", "upstream": "upstream_source_hashes",
                 "upstream_setup": "upstream_setup_hashes", "benchmark_json": "benchmark_data_hashes",
                 "installed_core": "core_source_hashes"}
    for observed, pinned in field_map.items():
        a.check(set(sources[observed]) == set(plan[pinned]), "source closure: " + observed)
        for relative, expected in plan[pinned].items():
            record = sources[observed][relative]
            a.check(record["sha256"] == expected and type(record["bytes"]) is int and record["bytes"] >= 0,
                    "actual source record: " + relative)
            if observed in {"project", "evidence", "installed_core"}:
                location = "src/memory_book/" + relative if observed == "installed_core" else relative
                a.check(record["bytes"] == len(committed(location)), "source byte length: " + relative)
    combined = {**sources["upstream"], **sources["upstream_setup"]}
    reconstruction = read("upstream-reconstruction.json")
    a.check(reconstruction["checkout"] == UPSTREAM and reconstruction["original_fork_ancestor"] == ANCESTOR
            and reconstruction["source_pins"] == combined and len(combined) == 20, "reconstructed upstream exact")
    for original, target in plan["provider_copies"].items():
        a.check(sources["project"][original] == combined[target], "canonical provider copy: " + target)
    replay_start = read("full776-replay/execution-started.json")
    a.check(replay_start["source_commit"] == SOURCE and replay_start["plan_sha256"] == PLAN_SHA, "inner run identity")
    upstream_root = replay_start["upstream"]
    runner_ast = ast.parse(committed("benchmarks/amb_sections_optimized_replay.py").decode())
    module_targets = next(ast.literal_eval(node.value) for node in runner_ast.body if isinstance(node, ast.Assign)
                          and any(isinstance(target, ast.Name) and target.id == "MODULE_TARGETS" for target in node.targets))
    a.check(set(sources["loaded_modules"]) == set(module_targets), "all loaded module origins captured")
    for name, relative in module_targets.items():
        a.check(sources["loaded_modules"][name] == {"path": upstream_root + "/" + relative,
                    "sha256": combined[relative]["sha256"]}, "actual loaded origin: " + name)
    a.check(runtime["memory_book_backend"] == runtime["requested_backend"] == plan["runtime_policy"]["backend"] == "native"
            and runtime["tiktoken_version"] == "0.12.0" and runtime["encoding"] == plan["runtime_policy"]["encoding"],
            "native backend and complete frozen tokenizer identity")
    a.check(runtime["python"].startswith("3.12.16 ") and runtime["python_executable"] in runtime["runtime_files"]
            and runtime["sqlite_module_origin"] in runtime["runtime_files"], "actual interpreter and SQLite identified")
    runtime_files = runtime["runtime_files"]
    native = [path for path in runtime_files if "/memory_book/_native." in path and path.endswith(".so")]
    token_binary = [path for path in runtime_files if "/tiktoken/_tiktoken." in path and path.endswith(".so")]
    a.check(len(native) == len(token_binary) == 1, "actual native and tokenizer binaries identified")
    for path, record in runtime_files.items():
        a.check(len(record["sha256"]) == 64 and record["bytes"] > 0, "nonempty recorded runtime file")
        if path.startswith(sources["installed_core_root"] + "/") and Path(path).name in plan["core_source_hashes"]:
            a.check(record["sha256"] == plan["core_source_hashes"][Path(path).name], "runtime core source crosscheck")
    source_text = (HERE / "reference/knowledge.py").read_text()
    a.check(digest(source_text.encode()) == plan["upstream_source_hashes"]["src/memory_bench/dataset/knowledge.py"],
            "independent original scorer source reference")
    scorer_class = next(n for n in ast.parse(source_text).body if isinstance(n, ast.ClassDef) and n.name == "LegalBenchRagDataset")
    method = next(n for n in scorer_class.body if isinstance(n, ast.FunctionDef) and n.name == "score_retrieval")
    a.check(runtime["official_scorer"] == {
        "path": upstream_root + "/src/memory_bench/dataset/knowledge.py", "file_sha256": digest(source_text.encode()),
        "class": "LegalBenchRagDataset", "method": "score_retrieval",
        "method_ast_source_sha256": digest(ast.get_source_segment(source_text, method).encode())},
        "unchanged official scorer source and method AST hash; no execution")
    corpus = read("corpus-download.json")
    token = read("tokenizer-download.json")
    a.check(corpus["status"] == "COMPLETE" and corpus["bytes"] == corpus["downloaded_bytes"] == 90591976
            and corpus["sha256"] == plan["public_corpus"]["sha256"] and corpus["url"] == plan["public_corpus"]["url"]
            and corpus["benchmark_json"] == sources["benchmark_json"], "original archive and four JSON input pins")
    a.check(token["status"] == "COMPLETE" and token["bytes"] == token["downloaded_bytes"] == 1681126
            and token["sha256"] == "223921b76ee99bde995b7ff738513eef100fb51d18c93597a113bcffe865b2a7",
            "original tokenizer file identity")
    inputs = read("full776-replay/inputs-before.json")
    a.check(inputs == read("full776-replay/inputs-after.json") and inputs["documents"] == 714 and inputs["queries"] == 776
            and inputs["groups"] == GROUPS and inputs["neutral_filenames"] is True
            and inputs["original_document_receipts_exact"] is True, "complete ordered original inputs unchanged")
    for field in ("corpus_content_receipt_sha256", "original_queries_and_gold_sha256"):
        a.check(inputs[field] == plan[field], "frozen complete original input digest: " + field)
    a.report["identities"] = {"project_pins": len(sources["project"]), "frozen_evidence_pins": len(sources["evidence"]),
        "upstream_pins": len(combined), "installed_core_pins": len(sources["installed_core"]),
        "loaded_module_origins": len(sources["loaded_modules"]), "runtime_file_records": len(runtime_files),
        "all_before_after_equal": True, "native_binary": runtime_files[native[0]], "python": runtime["python"],
        "sqlite": runtime["sqlite_version"], "tiktoken": runtime["tiktoken_version"], "inputs": inputs}

    a.category = "completion_and_serial_execution"
    for phase in ("verify", "install", "prepare", "synthetic", "replay", "archive"):
        checkpoint = read(phase + "-checkpoint.json")
        a.check(checkpoint["phase"] == phase and checkpoint["state"] == "COMPLETE"
                and when(checkpoint["finished_utc"]) >= when(checkpoint["utc"]), "complete phase checkpoint: " + phase)
    receipts = {phase: read(phase + "-receipt.json") for phase in ("synthetic", "replay")}
    for phase, receipt in receipts.items():
        a.check(receipt["phase"] == phase and receipt["status"] == "COMPLETE_AWAITING_ARTIFACT_UPLOAD"
                and receipt["exit_code"] == 0 and when(receipt["finished_utc"]) > when(receipt["started_utc"]),
                "successful child receipt: " + phase)
        for boundary in ("disk_before", "disk_after"):
            a.check(receipt[boundary]["free"] >= receipt[boundary]["minimum"], "sufficient recorded disk: " + phase)
        a.check(len(raw(phase + ".log")) > 0, "nonempty durable log: " + phase)
    a.check(when(receipts["synthetic"]["finished_utc"]) < when(receipts["replay"]["started_utc"]), "strict serial stages")
    a.check(when(receipts["replay"]["finished_utc"]) <= when(api["artifact"]["created_at"]), "upload follows completion")
    a.check(read("compiler.json")["CC"] == "gcc" and read("compiler.json")["LDSHARED"] == "gcc -shared"
            and read("install-command.json")["exit_code"] == 0, "actual native installation completed")
    packages = {line.split("==", 1)[0].lower().replace("_", "-"): line.split("==", 1)[1]
                for line in raw("packages.txt").decode().splitlines() if "==" in line}
    required = committed("benchmarks/reports/amb-20261210/retrieval-requirements.txt").decode().splitlines()
    for line in required + ["setuptools==82.0.1"]:
        name, version = line.split("==", 1)
        a.check(packages.get(name.lower().replace("_", "-")) == version, "actual frozen installed requirement: " + name)

    a.category = "synthetic_completeness_only"
    result_bytes = raw("synthetic-attempt2/results.json")
    timing = json.loads(result_bytes)
    a.check(result_bytes and digest(result_bytes) == receipts["synthetic"]["result_sha256"], "durable synthetic result digest")
    a.check(timing["rounds"] == synthetic_plan["rounds"] == 6
            and timing["repetitions_per_round_per_arm"] == synthetic_plan["repetitions_per_round_per_arm"] == 3
            and len(timing["groups"]) == synthetic_plan["groups"] == 12
            and len(timing["raw_calls"]) == synthetic_plan["timed_calls"] == 432, "full frozen synthetic population")
    expected_groups = {(size, question, mode) for size in (16, 128, 512)
                       for question in ("What records can an auditor inspect?", "Define Register and 12.5% inspection adjustment")
                       for mode in ("cold-normalizer", "warm-normalizer")}
    keys = {(group["sections"], group["question"], group["mode"]) for group in timing["groups"]}
    a.check(keys == expected_groups, "every predetermined synthetic group")
    expected_calls = Counter((size, question, mode, arm, round_number, repetition)
                             for size, question, mode in expected_groups for arm in ("frozen", "shared")
                             for round_number in range(6) for repetition in range(3))
    actual_calls = Counter((row["sections"], row["question"], row["mode"], row["implementation"], row["round"], row["repetition"])
                           for row in timing["raw_calls"])
    a.check(actual_calls == expected_calls, "every timed call exactly once without missing/duplicate samples")
    for row in timing["raw_calls"]:
        a.check(row["order"] == (["frozen", "shared"] if row["round"] % 2 == 0 else ["shared", "frozen"])
                and math.isfinite(row["ms"]) and row["ms"] >= 0, "alternating paired order and finite timing")
    for group in timing["groups"]:
        a.check(group["exact_receipts"] is True and group["k"] == 5
                and group["budget_tokens"] == (384 if group["sections"] == 16 else 4096)
                and set(group["timings"]) == {"frozen", "shared"}
                and all(record["samples"] == 18 for record in group["timings"].values()), "complete exact group receipt")
    a.check(timing["environment"]["text_backend"] == "native" and timing["environment"]["tiktoken"] == "0.12.0"
            and timing["environment"]["native_extension"]["sha256"] == runtime_files[native[0]]["sha256"],
            "timing and replay share actual native runtime")
    a.report["synthetic_integrity"] = {"groups": 12, "timed_calls": 432, "rounds": 6,
        "repetitions": 3, "exact_receipts": True, "timing_statistics_scope": "Separate independent timing review; not recomputed or selected here"}

    a.category = "all776_exact_rows_and_guards"
    rows = json_rows(raw("full776-replay/queries.jsonl.gz"))
    guards = json_rows(raw("full776-replay/guard-decisions.jsonl.gz"))
    original_rows = json_rows(committed(plan["reference_rows"]))
    original_guards = json_rows(committed(plan["guard_reference_rows"]))
    summary = read("full776-replay/summary.json")
    a.check(digest(raw("full776-replay/summary.json")) == receipts["replay"]["result_sha256"], "durable replay result digest")
    a.check(summary["status"] == "PASS_ALL776_EXACT_SOURCE_REPLAY" and summary["source_commit"] == SOURCE
            and summary["plan_sha256"] == PLAN_SHA and summary["completed_queries"] == summary["official_scorer_calls"] == 776,
            "complete unchanged original scoring replay")
    a.check(len(rows) == len(guards) == len(original_rows) == len(original_guards) == 776
            and len({row["id"] for row in rows}) == 776
            and [row["id"] for row in rows] == [guard["id"] for guard in guards]
            and dict(Counter(row["group"] for row in rows)) == GROUPS, "complete ordered four-group population")
    a.check(all(summary[field] is True for field in ("exact_frozen_control_spans_and_guards",
        "exact_optimized_spans_and_guards", "exact_original_official_scored_rows",
        "all_original_source_slices_verified", "source_runtime_inputs_unchanged")), "all frozen runtime verification gates passed")
    for name, record in summary["result_files"].items():
        value = raw("full776-replay/" + name)
        a.check(record == {"sha256": digest(value), "bytes": len(value)}, "compressed journal digest: " + name)
    protected = omitted_adaptive = changed = 0
    decisions = Counter()
    for row, guard, historical, historical_guard in zip(rows, guards, original_rows, original_guards, strict=True):
        a.check(row == historical, "whole historical scored row: " + row["id"])
        a.check(guard == historical_guard, "whole historical guard row: " + row["id"])
        spans = row["spans"]
        a.check(len(spans) <= 5 and type(row["tokens"]) is int and 0 <= row["tokens"] <= 4096
                and all(type(x) is int for pair in spans for x in pair)
                and all(0 <= left < right for left, right in spans)
                and all(not (left < end and start < right) for i, (left, right) in enumerate(spans)
                        for start, end in spans[i + 1:]), "span bounds/nonoverlap/count and token limit: " + row["id"])
        a.check((row["route"] is None or type(row["route"]) is int and 1 <= row["route"] <= 714)
                and row["route"] == guard["route"] and type(row["correct"]) is bool
                and math.isfinite(row["score"]) and 0 <= row["score"] <= 1, "route and scored value validity")
        chosen = guard["adaptive_spans"] if guard["adopted_adaptive"] else guard["baseline_spans"]
        a.check(spans == chosen and guard["output_changed_from_v2"] == (spans != guard["baseline_spans"]),
                "selected spans follow the recorded guard decision")
        anchors = guard["query_anchor_occurrences"]
        contained = lambda anchor, selected: any(left <= anchor["start"] < anchor["end"] <= right for left, right in selected)
        a.check(all(contained(anchor, spans) for anchor in anchors), "all protected occurrences in final output")
        a.check(all(anchor["retained"] == contained(anchor, guard["adaptive_spans"]) for anchor in anchors),
                "retained flags describe the candidate adaptive spans")
        missing = [anchor for anchor in anchors if not anchor["retained"]]
        a.check(guard["baseline_query_anchor_count"] == len(anchors)
                and guard["omitted_anchor_count"] == len(missing)
                and guard["baseline_anchor_counts_by_kind"] == dict(Counter(anchor["kind"] for anchor in anchors))
                and guard["omitted_anchor_counts_by_kind"] == dict(Counter(anchor["kind"] for anchor in missing)),
                "independent occurrence/omission arithmetic")
        protected += len(anchors)
        omitted_adaptive += len(missing)
        changed += bool(guard["output_changed_from_v2"])
        decisions["adopted" if guard["adopted_adaptive"] else "fallback"] += 1
    a.check(protected == summary["protected_occurrences"] == 36616 and dict(decisions) == summary["guard_decisions"]
            == {"adopted": 512, "fallback": 264}, "all guard population totals")
    a.check(max(row["tokens"] for row in rows) == summary["joined_token_max"] == 4096, "actual joined-token maximum")
    a.check(all(summary[field] == 0 for field in ("model_inference_calls", "paid_model_calls",
        "official_cli_invocations", "native_store_ingestions")), "zero model/paid/officialCLI/store budgets")

    a.category = "independent_score_arithmetic"
    development = set(json.loads(committed(plan["split_path"]))["dev_query_ids"])
    a.check(len(development) == 267 and development <= {row["id"] for row in rows}, "fixed historical partition")
    def arithmetic(selected):
        return {"questions": len(selected), "score": statistics.mean(row["score"] for row in selected),
                "positive_overlap": sum(row["score"] > 0 for row in selected),
                "complete_coverage": sum(row["score"] == 1 for row in selected),
                "groups": {group: {"questions": sum(row["group"] == group for row in selected),
                                   "score": statistics.mean(row["score"] for row in selected if row["group"] == group)}
                           for group in sorted({row["group"] for row in selected})}}
    partitions = {"all776": arithmetic(rows), "development267": arithmetic([r for r in rows if r["id"] in development]),
                  "historical509": arithmetic([r for r in rows if r["id"] not in development])}
    a.check(partitions == summary["partitions"], "all group/partition means and coverage counts recomputed from rows")
    scores = [row["score"] for row in rows]
    mean = statistics.mean(scores)
    legacy_mean = sum(scores) / len(scores)
    a.check(abs(mean - legacy_mean) <= math.ulp(mean), "one-ULP legacy aggregation difference only")
    a.report["all776"] = {"exact_historical_scored_rows": 776, "exact_historical_guards": 776,
        "partition_arithmetic": partitions, "source_replay_seconds": summary["execution_seconds"],
        "joined_token_max": 4096, "protected_occurrences": protected, "unguarded_adaptive_omissions": omitted_adaptive,
        "changed_from_v2": changed, "guard_decisions": dict(decisions), "quality_change_from_frozen": 0,
        "mean_reconciliation": {"statistics_mean": mean, "legacy_sum_divide": legacy_mean,
            "math_fsum_divide": math.fsum(scores) / len(scores), "absolute_difference": abs(mean - legacy_mean),
            "ulp": math.ulp(mean), "reason": "Same exact per-query scores; different floating-point aggregation rounding"}}
    a.report["verification_limits"] = [
        "This audit rechecks archived recorded identities and committed source bytes. Host binary/corpus bytes are not bundled in the artifact; it does not reconstruct the remote host.",
        "The full714-source and776-question/gold ordered digests are checked against the frozen plan and before/after receipts; original corpus loading/tokenization/scoring is not repeated.",
        "Source-layer historical parity is established. No new official CLI, persisted-store, hidden-holdout, organizer acceptance, ranking or end-to-end speed result is claimed.",
        "Data assertions below are audit checks, not unit tests. No benchmark, scorer or ranker was executed by this auditor.",
    ]
    a.report["status"] = "PASS_INDEPENDENT_HOSTED_ARTIFACT_AUDIT"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    default_repo = next(parent for parent in HERE.parents if (parent / "pyproject.toml").is_file())
    parser.add_argument("--repo", type=Path, default=default_repo)
    parser.add_argument("--artifact", type=Path, default=HERE.parent)
    parser.add_argument("--output", type=Path, default=HERE / "audit.json")
    args = parser.parse_args()
    result = Audit()
    try:
        audit(args.repo.resolve(), args.artifact.resolve(), result)
    except BaseException as error:
        result.report["status"] = "AUDIT_FAILED_OR_INCOMPLETE"
        result.report["error"] = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
        raise
    finally:
        result.report["data_assertions"] = sum(result.counts.values())
        result.report["data_assertions_by_category"] = dict(result.counts)
        result.report["auditor_sha256"] = digest(Path(__file__).read_bytes())
        result.report["completed_at_utc"] = datetime.now(timezone.utc).isoformat()
        args.output.write_text(json.dumps(result.report, indent=2, allow_nan=False) + "\n")
        print(json.dumps({key: result.report[key] for key in ("status", "data_assertions", "unit_tests_executed",
                                                             "benchmark_executions", "scorer_calls", "ranker_calls")}))


if __name__ == "__main__":
    main()
