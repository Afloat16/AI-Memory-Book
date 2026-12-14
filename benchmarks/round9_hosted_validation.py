"""One committed native-contract, synthetic and all776 hosted validation.

Every execution phase is serial and single-use. Importing this helper runs
no tests, downloads, ranker or scorer. Original round8 download safeguards
are imported from their unchanged pinned source; corpus extraction retains
the same exact-archive, path, duplicate and symlink checks.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import time
import traceback
import zipfile

ROOT = Path(__file__).resolve().parents[1]
REL = "benchmarks/reports/round9-20261214/batched-guard"
SELF = "benchmarks/round9_hosted_validation.py"
WORKFLOW = ".github/workflows/leaderboard-round9-batched.yml"
LEGACY = "benchmarks/reports/round8-20261214/shared-ranking/hosted_runner.py"
LEGACY_SHA = "06d55edde7c97b437203f038c02000c3c0b00bb1a405afd042017df98f0cbfb5"
SETUP = "benchmarks/amb_current_contracts_setup.py"
CONTRACTS = "benchmarks/run_amb_current_contracts.py"
REPLAY = "benchmarks/amb_sections_batched_replay.py"
PARENT = "54b9f8b5e46ddbbaf9710fc5673bf009577af4b8"
UPSTREAM = "595afd0c78c6721339880a2145b8087db6081310"
BRANCH = "refs/heads/optimization/leaderboard-round9-20261214"
OUTPUT_REL = ".artifacts/round9-validation"
PHASES = ("verify", "install", "prepare", "contracts", "synthetic", "replay", "archive")
EXTRA_PATHS = (
    "benchmarks/reports/amb-20261210/retrieval-requirements.txt",
    "benchmarks/reports/amb-20261210/upstream-constraints.txt",
    "benchmarks/reports/amb-20261210/optional-imports.patch", "setup.py", "pyproject.toml",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def write(path, value):
    temporary = path.with_name(path.name + ".pending")
    with temporary.open("w", encoding="utf8") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)
    descriptor = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def read(path):
    return json.loads(path.read_bytes())


def git(*arguments):
    return subprocess.check_output(["git", "-C", str(ROOT), *arguments])


def module(relative, name):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    require(spec is not None and spec.loader is not None, "Source helper unavailable: " + relative)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def legacy():
    require(sha(ROOT / LEGACY) == LEGACY_SHA and
            hashlib.sha256(git("show", "HEAD:" + LEGACY)).hexdigest() == LEGACY_SHA,
            "Original bounded-download helper changed")
    return module(LEGACY, "_round9_original_host_helpers")


def merge_pins(*collections):
    merged = {}
    for collection in collections:
        for path, digest in collection.items():
            require(path not in merged or merged[path] == digest, "Conflicting source pins: " + path)
            merged[path] = digest
    return merged


def read_activation():
    path = ROOT / REL / "hosted-execution.json"
    require(git("show", "HEAD:" + REL + "/hosted-execution.json") == path.read_bytes(),
            "Activation differs from committed source")
    activation = read(path)
    require(activation["schema"] == "ai-memory-book-round9-hosted-execution-v1"
            and activation["execution_authorized"] is True, "Inactive hosted execution")
    require(activation["authorized_parent_commit"] == PARENT
            and activation["runtime_checkout_commit"] == UPSTREAM, "Activation provenance changed")
    require(activation["maximum_contract_runs"] == activation["maximum_synthetic_runs"] ==
            activation["maximum_source_replays"] == 1, "Execution bounds changed")
    require(activation["synthetic_invocations_before_dispatch"] ==
            activation["full776_replay_invocations_before_dispatch"] == 0, "Previous execution not declared")
    require(activation["python_version"] == "3.12.16" and sys.version_info[:3] == (3, 12, 16),
            "The pinned Python interpreter is required")
    required = {SELF, WORKFLOW, LEGACY, SETUP, CONTRACTS, "tests/test_amb_current_contracts_runner.py"}
    require(required <= set(activation["host_files"]), "Hosted source closure incomplete")
    require(os.environ["GITHUB_REPOSITORY"] == "Afloat16/AI-Memory-Book" and
            os.environ["GITHUB_EVENT_NAME"] == "push" and os.environ["GITHUB_REF"] == BRANCH and
            os.environ["GITHUB_RUN_ATTEMPT"] == "1", "Wrong event, branch or repeated run")
    event = read(Path(os.environ["GITHUB_EVENT_PATH"]))
    require(event["repository"]["private"] is False, "Public standard runner required")
    head = git("rev-parse", "HEAD").decode().strip()
    parents = [line[7:] for line in git("cat-file", "-p", "HEAD").decode().split("\n\n", 1)[0].splitlines()
               if line.startswith("parent ")]
    require(head == os.environ["GITHUB_SHA"] and parents == [PARENT] and event["before"] == PARENT,
            "Expected one reviewed activation commit on the recorded parent")
    return activation


def read_plans(activation):
    old = legacy()
    names = {REL + "/replay-plan.json": activation["replay_plan_sha256"],
             REL + "/synthetic-plan.json": activation["synthetic_plan_sha256"]}
    old.pins(ROOT, names, committed=True)
    replay = read(ROOT / REL / "replay-plan.json")
    synthetic = read(ROOT / REL / "synthetic-plan.json")
    require(synthetic["status"] == "frozen" and synthetic["execution_authorized"] is True and
            synthetic["rounds"] == 12 and synthetic["repetitions_per_round_per_arm"] == 5 and
            synthetic["groups"] == 12 and synthetic["total_timed_calls"] == 1440 and
            synthetic["output_directory"] == OUTPUT_REL + "/synthetic", "Synthetic freeze differs")
    source_pins = merge_pins(replay["source_hashes"], synthetic["source_hashes"],
                             activation["host_files"], {name: old.EXTRA_PINS[name] for name in EXTRA_PATHS})
    old.pins(ROOT, source_pins, committed=True)
    old.pins(ROOT, replay["evidence_hashes"], committed=True)
    old.pins(ROOT / "src/memory_book", replay["core_source_hashes"])
    setup = module(SETUP, "_round9_current_runtime_setup")
    require(setup.UPSTREAM_COMMIT == UPSTREAM, "Runtime setup pins another upstream")
    # The contracts also cover canonical adapters beyond the ranker's closure.
    current = set(setup.CANONICAL_COPIES) | {SETUP, CONTRACTS, "tests/test_amb_current_contracts_runner.py",
              "tests/test_amb_sections_optimized.py", "tests/test_amb_sections_batched.py"}
    for relative in current:
        require(git("show", "HEAD:" + relative) == (ROOT / relative).read_bytes(),
                "Uncommitted current-contract source: " + relative)
    module(REPLAY, "_round9_frozen_replay_check").validate_plan(ROOT / REL / "replay-plan.json")
    return replay, synthetic


def clean_environment(runtime, cache):
    environment = os.environ.copy()
    for name in ("AI_MEMORY_BOOK_REPO", "AMB_LEGALBENCH_NAMES", "HINDSIGHT_EVAL_KNOWLEDGE_CACHE"):
        environment.pop(name, None)
    environment["PYTHONPATH"] = os.pathsep.join(map(str, (runtime / "upstream/src", ROOT, ROOT / "src")))
    environment["AMB_KNOWLEDGE_CACHE"] = str(cache)
    environment["MEMORY_BOOK_TEXT_BACKEND"] = "native"
    return environment


def install(output):
    base = ROOT / "benchmarks/reports/amb-20261210"
    commands = [
        [sys.executable, "-m", "pip", "install", "--no-cache-dir", "-r", str(base / "retrieval-requirements.txt"),
         "-c", str(base / "upstream-constraints.txt"), "setuptools==82.0.1"],
        [sys.executable, "-m", "pip", "install", "--no-cache-dir", "--no-deps", "--no-build-isolation",
         "--editable", str(ROOT)],
    ]
    with (output / "install.log").open("xb") as log:
        try:
            for command in commands:
                write(output / "install-command.json", {"command": command, "state": "STARTED"})
                result = subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, timeout=600)
                write(output / "install-command.json", {"command": command, "exit_code": result.returncode})
                require(result.returncode == 0, "Pinned native installation failed")
        finally:
            log.flush()
            os.fsync(log.fileno())
    with (output / "packages.txt").open("xb") as stream:
        subprocess.run([sys.executable, "-m", "pip", "freeze", "--all"], stdout=stream, check=True)
        stream.flush()
        os.fsync(stream.fileno())
    write(output / "compiler.json", {"CC": os.environ["CC"], "LDSHARED": os.environ["LDSHARED"],
          "gcc_version": subprocess.check_output(["gcc", "--version"], text=True)})


def prepare(runtime, checkout, cache, output, plan):
    actual = subprocess.check_output(["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True).strip()
    require(actual == UPSTREAM, "Pristine upstream checkout differs")
    command = [sys.executable, "-B", str(ROOT / SETUP), "--project", str(ROOT), "--work", str(runtime),
               "--receipt", str(output / "setup.json"), "--upstream-checkout", str(checkout)]
    with (output / "setup-console.log").open("xb") as log:
        try:
            result = subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, timeout=600)
        finally:
            log.flush()
            os.fsync(log.fileno())
    require(result.returncode == 0 and read(output / "setup.json")["status"] == "PREPARED",
            "Current native-contract runtime setup failed")
    old = legacy()
    observed = old.pins(runtime / "upstream", merge_pins(plan["upstream_source_hashes"], plan["upstream_setup_hashes"]))
    write(output / "upstream-reconstruction.json", {"checkout": UPSTREAM, "source_pins": observed,
          "setup_receipt_sha256": sha(output / "setup.json"),
          "adaptation": "Pinned source/tests archive, unchanged optional-imports.patch, current canonical copies"})
    cache.mkdir(parents=True, exist_ok=False)
    original = plan["public_corpus"]
    archive = cache / "legalbench-rag-original.zip"
    corpus_receipt = old.download(original["url"], archive, original["sha256"], original["bytes"],
                                  output / "corpus-download.json")
    destination = cache / "legalbench_rag"
    destination.mkdir()
    names = set()
    with zipfile.ZipFile(archive) as bundle:
        require(len(bundle.infolist()) == 725, "Original ZIP member count differs")
        for info in bundle.infolist():
            if info.filename == "/" and info.is_dir():
                continue
            require(not info.filename.startswith("/") and "\\" not in info.filename,
                    "Unexpected absolute or alternate ZIP path")
            path = (destination / info.filename).resolve()
            require(destination.resolve() in path.parents and path not in names, "Unsafe/duplicate ZIP path")
            require(not stat.S_ISLNK(info.external_attr >> 16), "Unexpected ZIP symlink")
            names.add(path)
            if info.is_dir():
                path.mkdir(parents=True, exist_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                with bundle.open(info) as source, path.open("xb") as target:
                    shutil.copyfileobj(source, target)
    corpus_receipt["benchmark_json"] = old.pins(cache, plan["benchmark_data_hashes"])
    (destination / ".complete").touch(exist_ok=False)
    write(output / "corpus-download.json", corpus_receipt)
    token_cache = Path(os.environ["TIKTOKEN_CACHE_DIR"])
    token_cache.mkdir(parents=True, exist_ok=False)
    token_file = token_cache / hashlib.sha1(old.BPE_URL.encode()).hexdigest()
    old.download(old.BPE_URL, token_file, old.BPE_SHA, 1681126, output / "tokenizer-download.json")


def identity(runtime, cache, plan, activation):
    for location in reversed((runtime / "upstream/src", ROOT, ROOT / "src")):
        sys.path.insert(0, str(location))
    replay = module(REPLAY, "_round9_identity_replay")
    observed_runtime = replay.runtime_snapshot(runtime / "upstream")
    replay.verify_runtime(observed_runtime, plan)
    sources = replay.source_snapshot(plan, runtime / "upstream", cache, with_core=True)
    read_plans(activation)
    return {"runtime": observed_runtime, "sources": sources}


def validate_synthetic(stage):
    result = read(stage / "results.json")
    raw = [json.loads(line) for line in (stage / "raw-calls.jsonl").read_text().splitlines()]
    require(result["status"] == "PASS_COMPLETE_SYNTHETIC_PARITY" and
            result["rounds"] == 12 and result["repetitions_per_round_per_arm"] == 5 and
            len(result["groups"]) == 12 and result["total_timed_calls"] == len(raw) == 1440,
            "Incomplete synthetic timings")
    require(sha(stage / "raw-calls.jsonl") == result["raw_calls_sha256"], "Raw timing digest differs")
    require(all(group["exact_receipts"] is True and set(group["timings"]) == {"shared", "batched"} and
                all(arm["samples"] == 60 for arm in group["timings"].values()) and
                len(group["paired_rounds"]) == 12 for group in result["groups"]), "Incomplete exact groups")
    expected_groups = {f"{sections}/Q{query}/{mode}" for sections in (16, 128, 512)
                       for query in (1, 2) for mode in ("cold-normalizer", "warm-normalizer")}
    group_receipts = {group["group"]: group["complete_receipt_sha256"] for group in result["groups"]}
    require(set(group_receipts) == expected_groups and {row["group"] for row in raw} == expected_groups,
            "Synthetic source/query/cache population changed")
    require(all(all(math.isfinite(arm[key]) and arm[key] >= 0 for key in ("p50_ms", "p95_ms", "min_ms", "max_ms"))
                for group in result["groups"] for arm in group["timings"].values()), "Invalid timing summary")
    counts = Counter((row["group"], row["implementation"]) for row in raw)
    unique = {(row["group"], row["round"], row["repetition"], row["implementation"]) for row in raw}
    require(len(counts) == 24 and set(counts.values()) == {60} and len(unique) == 1440,
            "Incomplete or duplicate raw calls")
    for row in raw:
        require(type(row["elapsed_ns"]) is int and row["elapsed_ns"] >= 0 and
                type(row["process_cpu_ns"]) is int and row["process_cpu_ns"] >= 0 and
                0 <= row["round"] < 12 and 0 <= row["repetition"] < 5 and
                row["implementation"] in {"shared", "batched"} and
                row["complete_receipt_sha256"] == group_receipts[row["group"]] and
                row["order"] == (["shared", "batched"] if row["round"] % 2 == 0 else ["batched", "shared"]),
                "Invalid raw timing call")
    require(result["runtime"]["text_backend"] == "native" and result["runtime"]["tiktoken"] == "0.12.0",
            "Wrong synthetic runtime")
    return stage / "results.json"


def validate_contracts(stage):
    summary = read(stage / "summary.json")
    require(summary["status"] == "PASS_CURRENT_NATIVE_CONTRACTS_NO_SKIPS" and summary["tests_run"] == 72,
            "Current native contracts did not complete")
    require({group["name"]: group["tests_run"] for group in summary["groups"]} ==
            {"upstream-guarded": 52, "shared-ranking": 7, "batched-anchors": 13}, "Contract population changed")
    for group in summary["groups"]:
        require(group["status"] == "PASS" and group["successes"] == group["tests_run"] and
                all(group[name] == 0 for name in ("failures", "errors", "skips", "expected_failures", "unexpected_successes")),
                "A native contract failed the complete zero-skip gate")
    require(summary["runtime"]["backend"] == "native" and summary["benchmark_or_scorer_invocations"] == 0,
            "Contract execution scope changed")
    return stage / "summary.json"


def validate_replay(stage, plan, activation):
    summary = read(stage / "summary.json")
    require(summary["status"] == "PASS_ALL776_EXACT_SOURCE_REPLAY" and
            summary["completed_queries"] == summary["official_scorer_calls"] == 776 and
            summary["joined_token_max"] <= 4096 and summary["plan_sha256"] == activation["replay_plan_sha256"] and
            summary["candidate_implementation"] == "shared-ranking-batched-anchors-v1" and
            all(summary[name] is True for name in ("exact_frozen_control_spans_and_guards", "exact_optimized_spans_and_guards",
                "exact_original_official_scored_rows", "all_original_source_slices_verified", "source_runtime_inputs_unchanged")),
            "Incomplete all776 source replay")
    require(all(summary[name] == 0 for name in ("model_inference_calls", "paid_model_calls",
                "official_cli_invocations", "native_store_ingestions")), "Unexpected replay execution scope")
    replay = module(REPLAY, "_round9_journal_verifier")
    for filename, reference in (("queries.jsonl.gz", "reference_rows"), ("guard-decisions.jsonl.gz", "guard_reference_rows")):
        actual = replay.rows(stage / filename)
        require(len(actual) == 776 and actual == replay.rows(ROOT / plan[reference]) and
                sha(stage / filename) == summary["result_files"][filename]["sha256"], "Persisted replay journal differs")
    return stage / "summary.json"


def execute(phase, runtime, cache, output, plan, activation):
    stage = output / ("full776-replay" if phase == "replay" else phase)
    require(not stage.exists(), "Execution output exists; repeated attempts are not allowed")
    if phase == "contracts":
        command = [sys.executable, "-B", str(ROOT / CONTRACTS), "--project", str(ROOT),
                   "--runtime", str(runtime), "--output", str(stage), "--require-committed"]
        timeout = 900
    elif phase == "synthetic":
        validate_contracts(output / "contracts")
        command = [sys.executable, "-B", "-m", "benchmarks.amb_sections_batched_benchmark", "--plan",
                   str(ROOT / REL / "synthetic-plan.json"), "--output", str(stage)]
        timeout = 1200
    else:
        validate_contracts(output / "contracts")
        validate_synthetic(output / "synthetic")
        command = [sys.executable, "-B", str(ROOT / REPLAY), "--upstream", str(runtime / "upstream"),
                   "--cache", str(cache), "--output", str(stage), "--plan", str(ROOT / REL / "replay-plan.json")]
        timeout = 2400
    before = identity(runtime, cache, plan, activation)
    write(output / (phase + "-identity-before.json"), before)
    receipt = {"phase": phase, "status": "STARTED", "command": command,
               "started_utc": datetime.now(timezone.utc).isoformat(), "started_monotonic": time.monotonic(),
               "disk_before": legacy().disk_record(output, 2 * 1024**3), "overlap": "No concurrent validation phase"}
    receipt_path = output / (phase + "-receipt.json")
    write(receipt_path, receipt)
    try:
        with (output / (phase + ".log")).open("xb") as log:
            try:
                process = subprocess.run(command, cwd=ROOT, env=clean_environment(runtime, cache),
                                         stdout=log, stderr=subprocess.STDOUT, timeout=timeout)
            finally:
                log.flush()
                os.fsync(log.fileno())
        receipt["exit_code"] = process.returncode
        require(process.returncode == 0, f"{phase} failed with exit {process.returncode}")
        result_path = (validate_contracts(stage) if phase == "contracts" else
                       validate_synthetic(stage) if phase == "synthetic" else validate_replay(stage, plan, activation))
        receipt["result_sha256"] = sha(result_path)
        after = identity(runtime, cache, plan, activation)
        write(output / (phase + "-identity-after.json"), after)
        require(before == after, "Actual source/runtime identity changed during phase")
        receipt["disk_after"] = legacy().disk_record(output, 512 * 1024**2)
        receipt["status"] = "COMPLETE_AWAITING_ARTIFACT_UPLOAD"
    except BaseException:
        receipt.update(status="FAILED_NO_SUCCESS_CLAIM", error=traceback.format_exc())
        try:
            write(output / (phase + "-identity-after-failure.json"), identity(runtime, cache, plan, activation))
        except BaseException:
            receipt["after_failure_identity_error"] = traceback.format_exc()
        raise
    finally:
        receipt["finished_utc"] = datetime.now(timezone.utc).isoformat()
        receipt["process_seconds_including_identity_checks"] = time.monotonic() - receipt["started_monotonic"]
        write(receipt_path, receipt)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=PHASES)
    phase = parser.parse_args().phase
    output = ROOT / OUTPUT_REL
    output.mkdir(parents=True, exist_ok=True)
    bootstrap = Path(os.environ["ROUND9_BOOTSTRAP"]) / "workflow-started.json"
    if bootstrap.is_file() and not (output / bootstrap.name).exists():
        shutil.copyfile(bootstrap, output / bootstrap.name)
    checkpoint_path = output / (phase + "-checkpoint.json")
    require(not checkpoint_path.exists(), "Phase was already attempted; no automatic rerun")
    checkpoint = {"phase": phase, "state": "STARTED", "started_utc": datetime.now(timezone.utc).isoformat()}
    try:
        write(checkpoint_path, checkpoint)
        if phase != "archive":
            activation = read_activation()
            plan, _ = read_plans(activation)
            if phase != "verify":
                previous = PHASES[PHASES.index(phase) - 1]
                require(read(output / (previous + "-checkpoint.json"))["state"] == "COMPLETE",
                        "Previous serial phase did not complete")
            if phase == "verify":
                for name in ("replay-plan.json", "synthetic-plan.json", "hosted-execution.json"):
                    shutil.copyfile(ROOT / REL / name, output / name)
                write(output / "authorization-verification.json", {
                    "head": git("rev-parse", "HEAD").decode().strip(), "parent": PARENT,
                    "run_id": os.environ["GITHUB_RUN_ID"], "run_attempt": 1,
                    "disk": legacy().disk_record(output, 3 * 1024**3),
                    "scope": "72 native contracts, 1440 synthetic calls, then one all776 source-layer replay"})
            elif phase == "install":
                legacy().disk_record(output, 3 * 1024**3)
                install(output)
            else:
                runtime = Path(os.environ["ROUND9_RUNTIME"]).resolve()
                cache = Path(os.environ["AMB_KNOWLEDGE_CACHE"]).resolve()
                if phase == "prepare":
                    legacy().disk_record(output, 3 * 1024**3)
                    prepare(runtime, Path(os.environ["ROUND9_PRISTINE"]).resolve(), cache, output, plan)
                else:
                    execute(phase, runtime, cache, output, plan, activation)
        checkpoint["state"] = "COMPLETE"
    except BaseException:
        checkpoint.update(state="FAILED", error=traceback.format_exc())
        raise
    finally:
        checkpoint["finished_utc"] = datetime.now(timezone.utc).isoformat()
        write(checkpoint_path, checkpoint)
        if phase == "archive":
            files = {}
            for path in sorted(output.rglob("*")):
                require(not path.is_symlink(), "Unexpected artifact symlink")
                if path.is_file() and path.name != "artifact-manifest.json":
                    with path.open("rb") as stream:
                        os.fsync(stream.fileno())
                    files[str(path.relative_to(output))] = {"sha256": sha(path), "bytes": path.stat().st_size}
            write(output / "artifact-manifest.json", {"files": files,
                  "scope": "Complete or partial serial validation. Success requires contracts, synthetic, replay and artifact upload."})


if __name__ == "__main__":
    main()
