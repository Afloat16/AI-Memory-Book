"""One reviewed hosted recovery; no benchmark runs when this module is imported."""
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
import urllib.request
import zipfile

REL = "benchmarks/reports/round8-20261214/shared-ranking"
PLAN_SHA = "458e5b6b4317e12b955a3c073091afa6bc63bb811660af50e5a97f811de4dd2e"
SYNTHETIC_PLAN_SHA = "c04b426a5ec9acef22e78c8f2fd36393ee80b7640f1f334aceff8e3f3b31b835"
UPSTREAM_COMMIT = "595afd0c78c6721339880a2145b8087db6081310"
UPSTREAM_ANCESTOR = "da6766dbbc19e1771b7a5bf74b9f99887e8c28a9"
BPE_URL = "https://openaipublic.blob.core.windows.net/encodings/cl100k_base.tiktoken"
BPE_SHA = "223921b76ee99bde995b7ff738513eef100fb51d18c93597a113bcffe865b2a7"
EXTRA_PINS = {
    "benchmarks/reports/amb-20261210/retrieval-requirements.txt": "d3a80f25ddb47d2b8619ac0f42eb3c84ea35699a270b8597e6084408c781c6f7",
    "benchmarks/reports/amb-20261210/upstream-constraints.txt": "377aa743399a4acddc79a03640256b5df14f056233b04f533bfcc1e2d6ddf329",
    "benchmarks/reports/amb-20261210/optional-imports.patch": "7b2aad690e11da07f0a13922a9f42f2b48c096b2f30392bbc1f984032b611185",
    "setup.py": "37dceaec5a013a4ed8edc1f1c11dd2c8ee9ff14d3095157c4706ddfbe39cf2f4",
    "pyproject.toml": "6fc7e3d3a1e1afbfd5230e6a319070fae4e5fa70baa2a808fc9536645d1eaa11",
    "benchmarks/reports/round8-20261214/official-recovery/round7-legal-official-49075657672.zip": "3d001e097f8f45eb21f105d2a95c3edd9b837b4584d34e92888b2ace9b4d47c2",
}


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
    path = Path(path)
    temporary = path.with_name(path.name + ".pending")
    with temporary.open("w", encoding="utf-8") as stream:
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


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args])


def pins(root, expected, committed=False):
    observed = {}
    for relative, wanted in sorted(expected.items()):
        path = root / relative
        actual = sha(path)
        require(actual == wanted, "Changed bytes: " + relative)
        if committed:
            require(hashlib.sha256(git(root, "show", "HEAD:" + relative)).hexdigest() == wanted,
                    "Uncommitted bytes: " + relative)
        observed[relative] = {"sha256": actual, "bytes": path.stat().st_size}
    return observed


def disk_record(folder, minimum):
    use = shutil.disk_usage(folder)
    require(use.free >= minimum, f"Insufficient disk space: {use.free} bytes; need {minimum}")
    return {"total": use.total, "used": use.used, "free": use.free, "minimum": minimum}


def runner_module(root):
    path = root / "benchmarks/amb_sections_optimized_replay.py"
    spec = importlib.util.spec_from_file_location("_frozen_round8_replay", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_plans(root):
    require(sha(root / REL / "plan.json") == PLAN_SHA, "Replay plan changed")
    require(sha(root / REL / "synthetic-plan.json") == SYNTHETIC_PLAN_SHA, "Synthetic plan changed")
    replay = json.loads((root / REL / "plan.json").read_bytes())
    synthetic = json.loads((root / REL / "synthetic-plan.json").read_bytes())
    pins(root, {REL + "/plan.json": PLAN_SHA, REL + "/synthetic-plan.json": SYNTHETIC_PLAN_SHA}, True)
    pins(root, {**replay["source_hashes"], **synthetic["source_hashes"], **EXTRA_PINS}, True)
    pins(root, replay["evidence_hashes"], True)
    pins(root / "src/memory_book", replay["core_source_hashes"])
    require(synthetic["rounds"] == 6 and synthetic["repetitions_per_round_per_arm"] == 3
            and synthetic["timed_calls"] == 432 and synthetic["groups"] == 12, "Synthetic bounds changed")
    runner_module(root).validate_plan(root / REL / "plan.json")
    return replay, synthetic


def authorize(root, output):
    activation_bytes = (root / REL / "hosted-execution.json").read_bytes()
    require(git(root, "show", "HEAD:" + REL + "/hosted-execution.json") == activation_bytes,
            "Activation differs from the published commit")
    activation = json.loads(activation_bytes)
    require(activation["execution_authorized"] is True, "Inactive draft")
    require(activation["plan_sha256"] == PLAN_SHA and
            activation["synthetic_plan_sha256"] == SYNTHETIC_PLAN_SHA, "Activation plan differs")
    require(activation["maximum_source_replays"] == 1 and activation["maximum_synthetic_attempt2_runs"] == 1
            and activation["full776_replay_invocations_before_dispatch"] == 0, "Execution bounds differ")
    require(activation["runtime_checkout_commit"] == UPSTREAM_COMMIT
            and activation["original_fork_ancestor"] == UPSTREAM_ANCESTOR, "Runtime provenance differs")
    require(os.environ["GITHUB_REPOSITORY"] == "Afloat16/AI-Memory-Book"
            and os.environ["GITHUB_REF"] == "refs/heads/validation/leaderboard-round6-20261212"
            and os.environ["GITHUB_RUN_ATTEMPT"] == "1", "Wrong event or repeated run")
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    require(event["repository"]["private"] is False, "Standard free public runner required")
    head = git(root, "rev-parse", "HEAD").decode().strip()
    parents = [line[7:] for line in git(root, "cat-file", "-p", "HEAD").decode().split("\n\n", 1)[0].splitlines()
               if line.startswith("parent ")]
    require(head == os.environ["GITHUB_SHA"], "Checkout differs from event")
    require(parents == [activation["authorized_parent_commit"]] and
            event["before"] == parents[0], "Activation must be one reviewed commit on the recorded parent")
    pins(root, activation["host_files"], True)
    prior = root / REL / "synthetic-attempt1"
    pins(root, {REL + "/synthetic-attempt1/receipt.json": activation["prior_attempt_receipt_sha256"]}, True)
    failed = json.loads((prior / "receipt.json").read_bytes())
    require(failed["status"] == "failed" and failed["exit_code"] == 120, "Missing prior failure record")
    require((prior / "results.json").stat().st_size == 0, "Prior result must remain the recorded empty file")
    shutil.copytree(prior, output / "synthetic-attempt1")
    shutil.copyfile(root / REL / "plan.json", output / "plan.json")
    shutil.copyfile(root / REL / "synthetic-plan.json", output / "synthetic-plan.json")
    shutil.copyfile(root / REL / "hosted-execution.json", output / "hosted-execution.json")
    return {"head": head, "parent": parents[0], "run_id": os.environ["GITHUB_RUN_ID"],
            "run_attempt": 1, "prior_failure_preserved": True,
            "scope": "432 synthetic timed calls recovery, then one all776 original-source replay; no official CLI or store run"}


def download(url, destination, expected, expected_bytes, receipt_path):
    require(not destination.exists(), "Download destination already exists")
    receipt = {"url": url, "expected_sha256": expected, "expected_bytes": expected_bytes,
               "downloaded_bytes": 0, "status": "STARTED"}
    write(receipt_path, receipt)
    deadline = time.monotonic() + 420
    try:
        with urllib.request.urlopen(url, timeout=60) as response, destination.open("xb") as stream:
            while True:
                require(time.monotonic() < deadline, "Public download exceeded seven-minute limit")
                block = response.read(1024 * 1024)
                if not block:
                    break
                receipt["downloaded_bytes"] += len(block)
                require(receipt["downloaded_bytes"] <= expected_bytes, "Public download exceeded pinned length")
                stream.write(block)
            stream.flush()
            os.fsync(stream.fileno())
        require(destination.stat().st_size == expected_bytes, "Downloaded length changed")
        require(sha(destination) == expected, "Downloaded bytes changed")
        receipt.update(status="COMPLETE", sha256=expected, bytes=destination.stat().st_size)
    except BaseException:
        receipt.update(status="FAILED", error=traceback.format_exc())
        raise
    finally:
        write(receipt_path, receipt)
    return receipt


def install(root, output):
    base = root / "benchmarks/reports/amb-20261210"
    commands = [
        [sys.executable, "-m", "pip", "install", "--no-cache-dir", "-r", str(base / "retrieval-requirements.txt"),
         "-c", str(base / "upstream-constraints.txt"), "setuptools==82.0.1"],
        [sys.executable, "-m", "pip", "install", "--no-cache-dir", "--no-deps", "--no-build-isolation", str(root)],
    ]
    with (output / "install.log").open("xb") as log:
        try:
            for command in commands:
                write(output / "install-command.json", {"command": command, "state": "STARTED"})
                process = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, timeout=600)
                write(output / "install-command.json", {"command": command, "exit_code": process.returncode})
                require(process.returncode == 0, "Pinned package/native installation failed")
        finally:
            log.flush()
            os.fsync(log.fileno())
    with (output / "packages.txt").open("xb") as stream:
        subprocess.run([sys.executable, "-m", "pip", "freeze", "--all"], stdout=stream, check=True)
        stream.flush()
        os.fsync(stream.fileno())
    write(output / "compiler.json", {"CC": os.environ["CC"], "LDSHARED": os.environ["LDSHARED"],
          "gcc_version": subprocess.check_output(["gcc", "--version"], text=True)})


def prepare(root, upstream, cache, output, plan):
    require(git(upstream, "rev-parse", "HEAD").decode().strip() == UPSTREAM_COMMIT, "Upstream commit differs")
    subprocess.run(["git", "-C", str(upstream), "apply",
                    str(root / "benchmarks/reports/amb-20261210/optional-imports.patch")], check=True)
    for source, target in plan["provider_copies"].items():
        shutil.copyfile(root / source, upstream / target)
    observed = pins(upstream, {**plan["upstream_source_hashes"], **plan["upstream_setup_hashes"]})
    write(output / "upstream-reconstruction.json", {"checkout": UPSTREAM_COMMIT,
          "original_fork_ancestor": UPSTREAM_ANCESTOR, "source_pins": observed,
          "adaptation": "Existing optional-imports.patch plus six canonical provider/core copies; no initializer edit"})
    cache.mkdir(parents=True, exist_ok=False)
    archive = cache / "legalbench-rag-original.zip"
    original = plan["public_corpus"]
    corpus_receipt = download(original["url"], archive, original["sha256"], original["bytes"],
                              output / "corpus-download.json")
    destination = cache / "legalbench_rag"
    destination.mkdir()
    names = set()
    with zipfile.ZipFile(archive) as bundle:
        require(len(bundle.infolist()) == 725, "Original ZIP member count differs")
        for info in bundle.infolist():
            # This exact public ZIP contains one harmless root directory marker.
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
    corpus_receipt["benchmark_json"] = pins(cache, plan["benchmark_data_hashes"])
    (destination / ".complete").touch(exist_ok=False)
    write(output / "corpus-download.json", corpus_receipt)
    token_cache = Path(os.environ["TIKTOKEN_CACHE_DIR"])
    token_cache.mkdir(parents=True, exist_ok=False)
    token_file = token_cache / hashlib.sha1(BPE_URL.encode()).hexdigest()
    download(BPE_URL, token_file, BPE_SHA, 1681126, output / "tokenizer-download.json")


def identity(root, upstream, cache, plan):
    runner = runner_module(root)
    runtime = runner.runtime_snapshot(upstream)
    runner.verify_runtime(runtime, plan)
    sources = runner.source_snapshot(plan, upstream, cache, with_core=True)
    read_plans(root)
    return {"runtime": runtime, "sources": sources}


def execute(phase, root, upstream, cache, output, plan):
    stage = output / ("synthetic-attempt2" if phase == "synthetic" else "full776-replay")
    require(not stage.exists(), "Attempt output already exists; no reruns")
    if phase == "synthetic":
        stage.mkdir()
        command = [sys.executable, "-B", "-m", "benchmarks.amb_sections_optimized_benchmark",
                   "--output", str(stage / "results.json"), "--rounds", "6", "--repetitions", "3"]
    else:
        complete = json.loads((output / "synthetic-receipt.json").read_bytes())
        require(complete["status"] == "COMPLETE_AWAITING_ARTIFACT_UPLOAD", "Synthetic recovery incomplete")
        command = [sys.executable, "-B", str(root / "benchmarks/amb_sections_optimized_replay.py"),
                   "--upstream", str(upstream), "--cache", str(cache), "--output", str(stage),
                   "--plan", str(root / REL / "plan.json")]
    before = identity(root, upstream, cache, plan)
    write(output / (phase + "-identity-before.json"), before)
    receipt_path = output / (phase + "-receipt.json")
    receipt = {"phase": phase, "status": "STARTED", "command": command,
               "started_utc": datetime.now(timezone.utc).isoformat(), "started_monotonic": time.monotonic(),
               "disk_before": disk_record(output, 2 * 1024**3), "overlap": "No concurrent benchmark phase"}
    write(receipt_path, receipt)
    try:
        with (output / (phase + ".log")).open("xb") as log:
            process = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT,
                                     timeout=1200 if phase == "synthetic" else 2400)
            log.flush()
            os.fsync(log.fileno())
        receipt["exit_code"] = process.returncode
        require(process.returncode == 0, f"{phase} child failed with exit {process.returncode}")
        if phase == "synthetic":
            result_path = stage / "results.json"
            require(result_path.stat().st_size > 0, "Empty synthetic result is not success")
            result = json.loads(result_path.read_bytes())
            require(result["rounds"] == 6 and result["repetitions_per_round_per_arm"] == 3
                    and len(result["groups"]) == 12 and len(result["raw_calls"]) == 432,
                    "Incomplete synthetic timings")
            require(all(group["exact_receipts"] is True and all(arm["samples"] == 18
                    for arm in group["timings"].values()) for group in result["groups"]),
                    "Incomplete exact synthetic receipts")
            counts = Counter((row["sections"], row["question"], row["mode"], row["implementation"])
                             for row in result["raw_calls"])
            require(len(counts) == 24 and set(counts.values()) == {18}
                    and all(math.isfinite(row["ms"]) and row["ms"] >= 0 for row in result["raw_calls"]),
                    "Invalid or incomplete raw synthetic calls")
            require(result["environment"]["text_backend"] == "native"
                    and result["environment"]["tiktoken"] == "0.12.0", "Wrong synthetic runtime")
            receipt["groups"], receipt["timed_calls"] = 12, 432
        else:
            result_path = stage / "summary.json"
            result = json.loads(result_path.read_bytes())
            require(result["status"] == "PASS_ALL776_EXACT_SOURCE_REPLAY"
                    and result["completed_queries"] == 776 and result["official_scorer_calls"] == 776
                    and result["joined_token_max"] <= 4096 and result["plan_sha256"] == PLAN_SHA
                    and all(result[name] is True for name in ("exact_frozen_control_spans_and_guards",
                        "exact_optimized_spans_and_guards", "exact_original_official_scored_rows",
                        "all_original_source_slices_verified", "source_runtime_inputs_unchanged")),
                    "Incomplete all776 source replay")
            require(all(result[name] == 0 for name in ("model_inference_calls", "paid_model_calls",
                        "official_cli_invocations", "native_store_ingestions")), "Unexpected execution scope")
            frozen = runner_module(root)
            for name, reference in (("queries.jsonl.gz", "reference_rows"),
                                    ("guard-decisions.jsonl.gz", "guard_reference_rows")):
                require(len(frozen.rows(stage / name)) == 776
                        and frozen.rows(stage / name) == frozen.rows(root / plan[reference])
                        and sha(stage / name) == result["result_files"][name]["sha256"],
                        "Incomplete or changed persisted replay journal")
        with result_path.open("rb") as stream:
            os.fsync(stream.fileno())
        receipt["result_sha256"] = sha(result_path)
        after = identity(root, upstream, cache, plan)
        write(output / (phase + "-identity-after.json"), after)
        require(before == after, "Actual source/runtime identity changed during phase")
        receipt["disk_after"] = disk_record(output, 512 * 1024**2)
        receipt["status"] = "COMPLETE_AWAITING_ARTIFACT_UPLOAD"
    except BaseException:
        receipt["status"] = "FAILED_NO_SUCCESS_CLAIM"
        receipt["error"] = traceback.format_exc()
        try:
            write(output / (phase + "-identity-after-failure.json"), identity(root, upstream, cache, plan))
        except BaseException:
            receipt["after_failure_identity_error"] = traceback.format_exc()
        raise
    finally:
        receipt["finished_utc"] = datetime.now(timezone.utc).isoformat()
        receipt["process_seconds_including_identity_checks"] = time.monotonic() - receipt["started_monotonic"]
        write(receipt_path, receipt)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["verify", "install", "prepare", "synthetic", "replay", "archive"])
    phase = parser.parse_args().phase
    root = Path(os.environ["SUBMISSION_ROOT"]).resolve()
    upstream = Path(os.environ["UPSTREAM_ROOT"]).resolve()
    cache = Path(os.environ["AMB_KNOWLEDGE_CACHE"]).resolve()
    output = Path(os.environ["ROUND8_OUTPUT"]).resolve()
    output.mkdir(parents=True, exist_ok=True)
    checkpoint = {"phase": phase, "state": "STARTED", "utc": datetime.now(timezone.utc).isoformat()}
    try:
        write(output / (phase + "-checkpoint.json"), checkpoint)
        if phase == "archive":
            pass
        else:
            plan, _ = read_plans(root)
            if phase == "verify":
                record = authorize(root, output)
                record["disk"] = disk_record(output, 3 * 1024**3)
                write(output / "authorization-verification.json", record)
            elif phase == "install":
                disk_record(output, 3 * 1024**3)
                install(root, output)
            elif phase == "prepare":
                disk_record(output, 3 * 1024**3)
                prepare(root, upstream, cache, output, plan)
            else:
                execute(phase, root, upstream, cache, output, plan)
        checkpoint["state"] = "COMPLETE"
    except BaseException:
        checkpoint["state"] = "FAILED"
        checkpoint["error"] = traceback.format_exc()
        raise
    finally:
        checkpoint["finished_utc"] = datetime.now(timezone.utc).isoformat()
        write(output / (phase + "-checkpoint.json"), checkpoint)
        if phase == "archive":
            files = {}
            for path in sorted(output.rglob("*")):
                if path.is_file() and path.name != "artifact-manifest.json":
                    with path.open("rb") as stream:
                        os.fsync(stream.fileno())
                    files[str(path.relative_to(output))] = {"sha256": sha(path), "bytes": path.stat().st_size}
            write(output / "artifact-manifest.json", {"files": files,
                  "scope": "Source replay and synthetic recovery; acceptance requires both complete receipts and successful full artifact upload"})


if __name__ == "__main__":
    main()
