"""One separately activated official CLI/native-store validation, with failure evidence.

Draft preparation never authorizes execution. This host accepts only a later
own-branch push immediately after the passing hosted source-validation commit.
Archive is read-only with respect to the official result/store and never runs
ingestion, retrieval or scoring.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import time
import traceback
import urllib.request
import zipfile

from audit_common import (ADAPTER_VERSION, COPIES, HERE, IMPLEMENTATION, PROVIDER_NAME,
                          ROOT, UPSTREAM_COMMIT, child, git, load_originals, load_plan,
                          loaded_module_origins, read, require, sha, verify_project_files,
                          verify_sources, write)

REPOSITORY = "Afloat16/AI-Memory-Book"
BRANCH = "refs/heads/optimization/leaderboard-round9-20261214"
PHASES = ("verify", "install", "prepare", "run", "archive")
PLAN = HERE / "plan.json"
ACTIVATION = HERE / "execution-freeze.json"
MIN_FREE_BYTES = 8 * 1024**3
PATCH = "benchmarks/reports/amb-20261210/optional-imports.patch"


def utc():
    return datetime.now(timezone.utc).isoformat()


def disk(path, minimum=MIN_FREE_BYTES):
    usage = shutil.disk_usage(path)
    require(usage.free >= minimum, "Insufficient free disk for the bounded official run")
    return {"free_bytes": usage.free, "total_bytes": usage.total, "minimum_free_bytes": minimum}


def verify_prerequisite_records(records, validation, plan):
    """Validate pinned prior reports without rerunning either benchmark."""
    contracts, synthetic, replay = (records[key] for key in ("contracts", "synthetic", "replay"))
    require(contracts["project_head"] == synthetic["source_head"] == replay["source_commit"] == validation["source_commit"],
            "Prerequisite summaries refer to another source commit")
    require(contracts["status"] == "PASS_CURRENT_NATIVE_CONTRACTS_NO_SKIPS" and contracts["tests_run"] == 72,
            "Prerequisite native contracts incomplete")
    require({group["name"]: group["tests_run"] for group in contracts["groups"]} ==
            {"upstream-guarded": 52, "shared-ranking": 7, "batched-anchors": 13}, "Prerequisite test population changed")
    require(all(group["status"] == "PASS" and group["successes"] == group["tests_run"] and
                all(group[key] == 0 for key in ("failures", "errors", "skips", "expected_failures", "unexpected_successes"))
                for group in contracts["groups"]) and contracts["runtime"]["backend"] == "native" and
                contracts["benchmark_or_scorer_invocations"] == 0,
            "Prerequisite contracts contain a failure/skip/non-native result")
    require(synthetic["status"] == "PASS_COMPLETE_SYNTHETIC_PARITY" and synthetic["total_timed_calls"] == 1440 and
            synthetic["rounds"] == 12 and synthetic["repetitions_per_round_per_arm"] == 5 and
            len(synthetic["groups"]) == 12, "Prerequisite 1440-call timing/parity run incomplete")
    require(all(group["exact_receipts"] is True and set(group["timings"]) == {"shared", "batched"} and
                all(arm["samples"] == 60 for arm in group["timings"].values()) and
                len(group["paired_rounds"]) == 12 for group in synthetic["groups"]),
            "Prerequisite synthetic groups or parity incomplete")
    expected_groups = {f"{sections}/Q{query}/{mode}" for sections in (16, 128, 512)
                       for query in (1, 2) for mode in ("cold-normalizer", "warm-normalizer")}
    require({group["group"] for group in synthetic["groups"]} == expected_groups and
            synthetic["runtime"]["text_backend"] == "native" and synthetic["runtime"]["tiktoken"] == "0.12.0" and
            all(math.isfinite(arm[key]) and arm[key] >= 0 for group in synthetic["groups"]
                for arm in group["timings"].values() for key in ("p50_ms", "p95_ms", "min_ms", "max_ms")),
            "Prerequisite synthetic population/runtime/timing summary changed")
    require(replay["status"] == "PASS_ALL776_EXACT_SOURCE_REPLAY" and
            replay["completed_queries"] == replay["official_scorer_calls"] == 776 and
            replay["candidate_implementation"] == IMPLEMENTATION and replay["joined_token_max"] <= 4096 and
            all(replay[key] is True for key in ("exact_frozen_control_spans_and_guards", "exact_optimized_spans_and_guards",
                "exact_original_official_scored_rows", "all_original_source_slices_verified", "source_runtime_inputs_unchanged")),
            "Prerequisite complete776 source equivalence failed")
    require(all(replay[key] == 0 for key in ("model_inference_calls", "paid_model_calls", "official_cli_invocations",
                                            "native_store_ingestions")), "Prerequisite replay scope changed")
    prior = records["replay_plan"]
    require(prior["draft"] is False and prior["execution_authorized"] is True and
            prior["core_source_hashes"] == plan["core_source_hashes"] and
            replay["plan_sha256"] == validation["replay_plan"]["sha256"], "Candidate core/replay-plan identity changed")
    for source in COPIES:
        require(prior["source_hashes"][source] == plan["source_hashes"][source],
                "Candidate differs from the previously validated source: " + source)
    timing_plan = records["synthetic_plan"]
    require(timing_plan["status"] == "frozen" and timing_plan["execution_authorized"] is True and
            timing_plan["total_timed_calls"] == 1440, "Prerequisite timing plan was not frozen")
    for source in COPIES:
        require(timing_plan["source_hashes"][source] == plan["source_hashes"][source],
                "Candidate differs from previously timed source: " + source)
    authorization = records["authorization"]
    require(authorization["head"] == validation["source_commit"] and
            str(authorization["run_id"]) == str(validation["workflow_run_id"]), "Prior hosted source/run receipt differs")
    manifest = records["artifact_manifest"]["files"]
    paths = {"contracts": "contracts/summary.json", "synthetic": "synthetic/results.json",
             "replay": "full776-replay/summary.json", "authorization": "authorization-verification.json"}
    for key, relative in paths.items():
        require(manifest[relative]["sha256"] == validation[key]["sha256"], "Prerequisite artifact digest differs: " + key)
    require(manifest["synthetic/raw-calls.jsonl"]["sha256"] == synthetic["raw_calls_sha256"],
            "Prior raw timing digest is absent from its artifact manifest")


def authorization():
    freeze = read(ACTIVATION)
    require(freeze["schema"] == "ai-memory-book-round9-legal-official-execution-v1" and
            freeze["execution_authorized"] is True, "No published official execution authorization")
    require(freeze["repository"] == REPOSITORY and freeze["branch_ref"] == BRANCH, "Undeclared repository/branch")
    require(os.environ.get("GITHUB_REPOSITORY") == REPOSITORY and os.environ.get("GITHUB_REF") == BRANCH and
            os.environ.get("GITHUB_EVENT_NAME") == "push", "Only the authorized own-branch push may execute")
    require(os.environ.get("GITHUB_RUN_ATTEMPT") == "1", "No automatic repeat of one frozen official run")
    parent = freeze["authorized_parent_commit"]
    require(isinstance(parent, str) and re.fullmatch(r"[0-9a-f]{40}", parent), "Unfilled authorized parent commit")
    require(git(ROOT, "rev-parse", "HEAD").decode().strip() == os.environ["GITHUB_SHA"] and
            git(ROOT, "show", "-s", "--format=%P", "HEAD").decode().strip() == parent,
            "Official activation is not a single child of the authorized published source")
    event = read(os.environ["GITHUB_EVENT_PATH"])
    require(event["before"] == parent and event["after"] == os.environ["GITHUB_SHA"] and event["ref"] == BRANCH,
            "Only the reviewed fast-forward activation push may execute")
    require(freeze["maximum_official_runs"] == 1 and freeze["official_invocations_before_activation"] == 0,
            "Official run budget was already used or changed")
    require(git(ROOT, "show", "HEAD:" + str(ACTIVATION.relative_to(ROOT))) == ACTIVATION.read_bytes(),
            "Activation differs from published source")
    plan = load_plan(PLAN, freeze["plan_sha256"])
    require(git(ROOT, "show", "HEAD:" + str(PLAN.relative_to(ROOT))) == PLAN.read_bytes(),
            "Plan differs from published source")
    verify_project_files(plan)
    validation = freeze["source_validation"]
    require(validation["source_commit"] == parent and str(validation["workflow_run_id"]).isdigit(),
            "Official run must follow the passing hosted source-validation commit")
    records = {}
    for key in ("contracts", "synthetic", "replay", "authorization", "artifact_manifest", "replay_plan", "synthetic_plan"):
        entry = validation[key]
        require(isinstance(entry["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]),
                "Unfilled prerequisite digest: " + key)
        path = child(ROOT, entry["path"])
        require(sha(path) == entry["sha256"] and git(ROOT, "show", "HEAD:" + entry["path"]) == path.read_bytes(),
                "Prerequisite evidence differs from published HEAD: " + key)
        if key.endswith("_plan"):
            require(git(ROOT, "show", parent + ":" + entry["path"]) == path.read_bytes(),
                    "Prior benchmark plan differs from the actual passing source commit")
        records[key] = read(path)
    verify_prerequisite_records(records, validation, plan)
    return freeze, plan


def checked_archive_members(bundle, destination):
    """Allow only the pinned empty root marker and distinct safe regular paths."""
    destination = Path(destination).resolve()
    members, skipped, seen = [], [], set()
    for member in bundle.infolist():
        if member.filename == "/":
            require(member.is_dir() and member.file_size == 0 and not skipped, "Unexpected ZIP root marker")
            skipped.append(member.filename)
            continue
        require(not member.filename.startswith("/") and "\\" not in member.filename,
                "Unexpected absolute/alternate ZIP path")
        target = (destination / member.filename).resolve()
        require(target != destination and destination in target.parents and target not in seen,
                "Archive member escapes/duplicates a corpus path")
        require(not stat.S_ISLNK(member.external_attr >> 16), "Unexpected archive symlink")
        seen.add(target)
        members.append(member)
    return members, skipped


def download(pin, destination, receipt_path):
    destination = Path(destination)
    require(not destination.exists(), "Fresh download path required")
    record = {"url": pin["url"], "expected_bytes": pin["bytes"], "expected_sha256": pin["sha256"],
              "status": "STARTED", "started_at": utc(), "automatic_retries": 0}
    began, downloaded = time.monotonic(), 0
    write(receipt_path, record)
    try:
        with urllib.request.urlopen(pin["url"], timeout=60) as response, destination.open("xb") as target:
            if response.headers.get("Content-Length"):
                require(int(response.headers["Content-Length"]) == pin["bytes"], "Public download size changed")
            while True:
                require(time.monotonic() - began <= 600, "Public download exceeded wall-time bound")
                block = response.read(min(1024 * 1024, pin["bytes"] - downloaded + 1))
                if not block:
                    break
                downloaded += len(block)
                require(downloaded <= pin["bytes"], "Public download exceeded pinned size")
                target.write(block)
            target.flush()
            os.fsync(target.fileno())
        require(downloaded == pin["bytes"] and sha(destination) == pin["sha256"], "Public archive identity changed")
        record["status"] = "PASS_EXACT_PUBLIC_BYTES"
    except BaseException:
        record.update(status="FAILED", error=traceback.format_exc())
        raise
    finally:
        record.update(downloaded_bytes=downloaded, elapsed_seconds=time.monotonic() - began, completed_at=utc())
        if destination.is_file():
            record["partial_or_complete_sha256"] = sha(destination)
        write(receipt_path, record)


def stage(argv, cwd, output, name, timeout, ledger):
    began = time.monotonic()
    entry = {"stage": name, "argv": list(map(str, argv)), "cwd": str(cwd), "started_at": utc(), "timeout_seconds": timeout}
    ledger.append(entry)
    write(output / "process-exits.json", ledger)
    try:
        with (output / (name + ".log")).open("xb") as log:
            try:
                result = subprocess.run(list(map(str, argv)), cwd=cwd, stdout=log, stderr=subprocess.STDOUT, timeout=timeout)
                entry["exit_code"] = result.returncode
            finally:
                log.flush()
                os.fsync(log.fileno())
        require(result.returncode == 0, name + " failed; preserved exit and log")
    except BaseException:
        entry.update(error=traceback.format_exc(), status="FAILED")
        raise
    else:
        entry["status"] = "COMPLETE"
    finally:
        entry.update(duration_seconds=time.monotonic() - began, completed_at=utc())
        write(output / "process-exits.json", ledger)


def install(plan, output):
    base = ROOT / "benchmarks/reports/amb-20261210"
    commands = [
        [sys.executable, "-m", "pip", "install", "--no-cache-dir", "-r", base / "retrieval-requirements.txt",
         "-c", base / "upstream-constraints.txt", "setuptools==82.0.1"],
        [sys.executable, "-m", "pip", "install", "--no-cache-dir", "--no-deps", "--no-build-isolation", "--editable", ROOT],
    ]
    ledger = []
    for index, command in enumerate(commands, 1):
        stage(command, ROOT, output, "install-" + str(index), plan["process_timeouts_seconds"]["install"], ledger)
    with (output / "packages.txt").open("xb") as stream:
        subprocess.run([sys.executable, "-m", "pip", "freeze", "--all"], stdout=stream, check=True, timeout=60)
    write(output / "install-exits.json", ledger)


def prepare(plan, upstream, cache, output):
    require(git(upstream, "rev-parse", "HEAD").decode().strip() == UPSTREAM_COMMIT,
            "Pristine official upstream checkout differs")
    require(not git(upstream, "status", "--porcelain").strip(), "Official upstream must start clean")
    require(not cache.exists() and not Path(os.environ["TIKTOKEN_CACHE_DIR"]).exists(), "Fresh public caches required")
    require(not (upstream / "outputs/legalbench-rag" / PROVIDER_NAME).exists(), "Fresh candidate result/store path required")
    for entry in plan["provider_files"]:
        require(not child(upstream, entry["target"]).exists(), "Candidate source already exists in official runtime")
    subprocess.run(["git", "-C", str(upstream), "apply", "--check", str(ROOT / PATCH)], check=True, timeout=30)
    subprocess.run(["git", "-C", str(upstream), "apply", str(ROOT / PATCH)], check=True, timeout=30)
    for source, target in COPIES.items():
        shutil.copyfile(ROOT / source, upstream / target)
    token_cache = Path(os.environ["TIKTOKEN_CACHE_DIR"])
    token_cache.mkdir(parents=True, exist_ok=False)
    token_file = token_cache / hashlib.sha1(plan["tokenizer_archive"]["url"].encode()).hexdigest()
    download(plan["tokenizer_archive"], token_file, output / "tokenizer-download.json")
    checks = verify_sources(plan, upstream)
    write(output / "portable-source-checks.json", checks)
    write(output / "module-origins-prepared.json", loaded_module_origins(upstream))
    from runtime_identity import snapshot
    write(output / "runtime-prepared.json", snapshot(upstream, plan))


def prepare_public_corpus(plan, cache, output):
    from memory_bench.dataset.knowledge_data import LEGALBENCH_URL, CACHE
    require(Path(CACHE).resolve() == cache and LEGALBENCH_URL == plan["data_archive"]["url"], "Original loader URL/cache changed")
    require(not cache.exists(), "Fresh original corpus cache required")
    cache.mkdir(parents=True)
    archive = cache / "original-legalbenchrag.zip"
    download(plan["data_archive"], archive, output / "public-data-download.json")
    destination = cache / "legalbench_rag"
    destination.mkdir()
    with zipfile.ZipFile(archive) as bundle:
        require(len(bundle.infolist()) == plan["data_archive"]["zip_members"] and
                sum(item.file_size for item in bundle.infolist()) == plan["data_archive"]["uncompressed_bytes"],
                "Original archive population or extraction size differs")
        members, skipped = checked_archive_members(bundle, destination)
        for member in members:
            target = destination / member.filename
            if member.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with bundle.open(member) as source, target.open("xb") as stream:
                    shutil.copyfileobj(source, stream, 1024 * 1024)
    for relative, expected in plan["benchmark_data_hashes"].items():
        require(sha(child(cache, relative)) == expected, "Original benchmark annotation changed: " + relative)
    (destination / ".complete").touch(exist_ok=False)
    _, documents, queries = load_originals(plan)
    write(output / "original-population.json", {"documents": len(documents), "queries": len(queries),
          "neutral_filenames": True, "full_original_content_and_query_gold_identity_verified": True,
          "skipped_empty_directory_markers": skipped,
          "scope": "Original public data verification in host only; no query or gold metadata is added to provider routing."})


def run(plan, upstream, cache, output):
    run_root = upstream / "outputs/legalbench-rag" / PROVIDER_NAME
    require(not run_root.exists() and not cache.exists(), "Fresh official result/store and corpus cache required")
    started = {"source_commit": os.environ["GITHUB_SHA"], "started_at": utc(), "plan_sha256": sha(PLAN),
               "execution_freeze_sha256": sha(ACTIVATION), "workflow_run": os.environ["GITHUB_RUN_ID"],
               "workflow_attempt": 1, "fresh_run_path_absent": True, "fresh_corpus_cache_absent": True,
               "official_run_limit": 1, "disk_before": disk(output), "maximum_paid_model_calls": 0}
    write(output / "execution-started.json", started)
    ledger, began, passed = [], time.monotonic(), False
    try:
        from runtime_identity import snapshot
        sources_before = verify_sources(plan, upstream)
        before = snapshot(upstream, plan)
        write(output / "source-checks-before.json", sources_before)
        write(output / "runtime-before.json", before)
        for name in ("audit-contracts", "host-contracts"):
            script = "test_" + name.replace("-", "_") + ".py"
            stage([sys.executable, "-B", HERE / script, "--report", output / (name + ".json")],
                  ROOT, output, name, plan["process_timeouts_seconds"][name], ledger)
        stage([sys.executable, "-B", HERE / "test_provider_contracts.py", "--plan", PLAN, "--upstream", upstream,
               "--output", output / "provider-contracts"], ROOT, output, "provider-contracts",
              plan["process_timeouts_seconds"]["provider-contracts"], ledger)
        contracts = read(output / "provider-contracts/summary.json")
        require(contracts["status"] == "PASS_OFFICIAL_NATIVE_CONTRACTS_NO_SKIPS" and contracts["tests_run"] == 65,
                "Mandatory official candidate contracts failed")
        prepare_public_corpus(plan, cache, output)
        disk(output)
        official = [sys.executable, "-B", HERE / "run_official.py", "run", "--dataset", "legalbench-rag",
                    "--split", "mini", "--memory", PROVIDER_NAME, "--name", PROVIDER_NAME]
        stage(official, upstream, output, "official-cli", plan["process_timeouts_seconds"]["official-cli"], ledger)
        store, result = run_root / "_store/mini/all", run_root / "retrieval/mini.json"
        stage([sys.executable, "-B", HERE / "audit_official.py", "--receipts", store / "ai-memory-book-retrieval.jsonl",
               "--result", result, "--plan", PLAN, "--upstream", upstream, "--output", output / "response-audit"],
              ROOT, output, "response-audit", plan["process_timeouts_seconds"]["response-audit"], ledger)
        stage([sys.executable, "-B", HERE / "audit_store.py", "--store", store, "--plan", PLAN,
               "--upstream", upstream, "--output", output / "store-audit"],
              ROOT, output, "store-audit", plan["process_timeouts_seconds"]["store-audit"], ledger)
        after = snapshot(upstream, plan)
        sources_after = verify_sources(plan, upstream)
        write(output / "runtime-after.json", after)
        write(output / "source-checks-after.json", sources_after)
        write(output / "module-origins-after.json", loaded_module_origins(upstream))
        require(before == after and sources_before == sources_after, "Source/runtime bytes changed during official execution")
        response_audit = read(output / "response-audit/source-audit.json")
        store_audit = read(output / "store-audit/full-store-audit.json")
        require(response_audit["status"] == "PASS_ALL776_ACTUAL_OFFICIAL_RESPONSES" and
                response_audit["guard_receipts_retained"] == 776 and
                store_audit["status"] == "PASS_COMPLETE_ACTUAL_NATIVE_STORE", "Complete original-content audits did not pass")
        write(output / "observed-official-result.json", {
            "provider": PROVIDER_NAME, "adapter_version": ADAPTER_VERSION,
            "candidate_implementation": IMPLEMENTATION, "result_sha256": sha(result),
            "current_run_cost": response_audit["current_run_cost"],
            "partitions": response_audit["partitions"], "individual_losses": response_audit["individual_losses"],
            "scope": "One actual official CLI run, including real fresh native ingestion and retrieval receipt overhead. Mean retrieval latency is an observation on this host only; it is not a controlled speedup versus any previous run. Old guarded results remain unchanged.",
            "organizer_acceptance_claimed": False, "new_hidden_holdout_claimed": False,
        })
        passed = True
    except BaseException:
        write(output / "execution-failure.json", {"error": traceback.format_exc()})
        raise
    finally:
        write(output / "execution-completed.json", {
            **started, "completed_at": utc(), "duration_seconds": time.monotonic() - began,
            "status": "PASS_FRESH_BATCHED_OFFICIAL_CLI_STORE_RESPONSE_PARITY" if passed else "FAILED_OR_INCOMPLETE",
            "processes": ledger, "official_cli_invocations": sum(item["stage"] == "official-cli" for item in ledger),
            "paid_model_calls": 0, "organizer_acceptance_claimed": False,
            "disk_free_after_bytes": shutil.disk_usage(output).free,
        })


def compress_exact(source, target):
    with Path(source).open("rb") as incoming, Path(target).open("xb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=9) as outgoing:
            shutil.copyfileobj(incoming, outgoing, 1024 * 1024)
    actual = hashlib.sha256()
    with gzip.open(target, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            actual.update(block)
    expected = sha(source)
    require(actual.hexdigest() == expected, "Lossless evidence compression failed")
    return {"source_bytes": Path(source).stat().st_size, "source_sha256": expected,
            "compressed_bytes": Path(target).stat().st_size, "compressed_sha256": sha(target)}


def archive(upstream, output):
    run_root = upstream / "outputs/legalbench-rag" / PROVIDER_NAME
    store, compressed = run_root / "_store/mini/all", {}
    for source, name in ((run_root / "retrieval/mini.json", "official-result.json.gz"),
                         (store / "ai-memory-book-retrieval.jsonl", "retrieval-receipts.jsonl.gz"),
                         (store / "ai-memory-book-sources.json", "source-mapping.json.gz")):
        if source.is_file():
            compressed[name] = compress_exact(source, output / name)
    native_files = {}
    if store.is_dir():
        for path in sorted(store.rglob("*")):
            require(not path.is_symlink(), "Unexpected store symlink")
            if path.is_file():
                native_files[str(path.relative_to(store))] = {"bytes": path.stat().st_size, "sha256": sha(path)}
    write(output / "lossless-archive.json", {"files": compressed, "store_file_identities": native_files,
          "scope": "Exact original result/receipt/mapping bytes and this run's costs. SQLite files are audited in place; identities and all714 original-content receipts are retained. Partial files are retained after failure. No old latency substitution or result rewriting."})
    for source in (PLAN, ACTIVATION):
        if source.is_file():
            shutil.copyfile(source, output / source.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=PHASES)
    phase = parser.parse_args().phase
    output = Path(os.environ["EVALUATION_OUTPUT"]).resolve()
    output.mkdir(parents=True, exist_ok=True)
    bootstrap = Path(os.environ["ROUND9_OFFICIAL_BOOTSTRAP"]) / "workflow-started.json"
    if bootstrap.is_file() and not (output / bootstrap.name).exists():
        shutil.copyfile(bootstrap, output / bootstrap.name)
    checkpoint_path = output / (phase + "-checkpoint.json")
    require(not checkpoint_path.exists(), "Phase was already attempted; no automatic retry")
    checkpoint = {"phase": phase, "status": "STARTED", "started_at": utc(),
                  "source_commit": os.getenv("GITHUB_SHA"), "workflow_run": os.getenv("GITHUB_RUN_ID")}
    try:
        write(checkpoint_path, checkpoint)
        upstream = Path(os.environ["ROUND9_OFFICIAL_UPSTREAM"]).resolve()
        if phase == "archive":
            archive(upstream, output)
        else:
            freeze, plan = authorization()
            require(sys.version_info[:3] == (3, 12, 16), "Frozen Python patch version required")
            require(not any(os.getenv(name) for name in ("AI_MEMORY_BOOK_REPO", "AMB_LEGALBENCH_NAMES", "HINDSIGHT_EVAL_KNOWLEDGE_CACHE")),
                    "Undeclared core/data/filename override")
            require(os.getenv("PYTHONOPTIMIZE") == "0" and os.getenv("MEMORY_BOOK_TEXT_BACKEND") == "native",
                    "Native unoptimized-Python protocol environment required")
            if phase != "verify":
                previous = PHASES[PHASES.index(phase) - 1]
                require(read(output / (previous + "-checkpoint.json"))["status"] == "COMPLETE", "Previous serial phase incomplete")
            checkpoint["disk_before"] = disk(output)
            if phase == "verify":
                require(not (upstream / "outputs/legalbench-rag" / PROVIDER_NAME).exists(), "Fresh official output required")
                write(output / "authorization-verification.json", {"source_commit": os.environ["GITHUB_SHA"],
                      "authorized_parent_commit": freeze["authorized_parent_commit"], "plan_sha256": sha(PLAN),
                      "activation_sha256": sha(ACTIVATION), "prerequisites": freeze["source_validation"],
                      "scope": "Single candidate, fresh714 native ingestion and full776 original official CLI; no external publication."})
            elif phase == "install":
                install(plan, output)
            elif phase == "prepare":
                prepare(plan, upstream, Path(os.environ["AMB_KNOWLEDGE_CACHE"]).resolve(), output)
            else:
                run(plan, upstream, Path(os.environ["AMB_KNOWLEDGE_CACHE"]).resolve(), output)
        checkpoint["status"] = "COMPLETE"
    except BaseException:
        checkpoint.update(status="FAILED", error=traceback.format_exc())
        raise
    finally:
        checkpoint["completed_at"] = utc()
        write(checkpoint_path, checkpoint)
        if phase == "archive":
            files = {}
            for path in sorted(output.rglob("*")):
                require(not path.is_symlink(), "Unexpected artifact symlink")
                if path.is_file() and path.name != "artifact-inventory.json":
                    files[str(path.relative_to(output))] = {"bytes": path.stat().st_size, "sha256": sha(path)}
            write(output / "artifact-inventory.json", {"source_commit": os.getenv("GITHUB_SHA"),
                  "workflow_run": os.getenv("GITHUB_RUN_ID"), "files": files,
                  "scope": "Complete or partial single-run evidence; success requires the official/store/response gates and successful artifact upload."})


if __name__ == "__main__":
    main()
