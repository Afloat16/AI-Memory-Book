"""Execute one authorized hosted official run and preserve complete evidence.

An immutable root-published execution-freeze is required before real ingestion
or full evaluation. Preparation, import, or possession of a digest is not an
execution authorization. The archive mode never starts retrieval or ingestion.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time
import traceback
import urllib.request
import zipfile

from audit_common import (HERE, ROOT, PROVIDER_NAME, child, load_originals, load_plan, read,
                          require, sha, verify_sources, write)

REPOSITORY = "Afloat16/AI-Memory-Book"
BRANCH = "refs/heads/validation/leaderboard-round6-20261212"
MIN_FREE_BYTES = 8 * 1024**3


def utc():
    return datetime.now(timezone.utc).isoformat()


def git_head(root):
    return subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()


def runtime(upstream, plan):
    helper = HERE.parent / "runtime_identity.py"
    spec = importlib.util.spec_from_file_location("round7_official_runtime_identity", helper)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    snapshot = module.snapshot(upstream)
    snapshot["scope"] = "Actual official-stage runtime observation; stored-source and response truth are independently audited."
    policy = plan["runtime_policy"]
    require(list(sys.version_info[:2]) == policy["python_major_minor"] == [3, 12], "Undeclared Python major/minor")
    require(list(sys.version_info[:3]) == policy["python_version"] == [3, 12, 16], "Frozen Python patch version changed")
    require(snapshot["memory_book_backend"] == policy["backend"] == "native", "Native runtime required")
    require(snapshot["tiktoken_version"] == policy["tiktoken_version"] == "0.12.0", "Tokenizer version changed")
    require(snapshot["encoding"] == policy["encoding"], "Actual cl100k table/pattern/special tokens changed")
    snapshot["python_compiler"] = platform.python_compiler()
    snapshot["native_build_environment"] = {name: os.getenv(name) for name in ("CC", "LDSHARED", "MEMORY_BOOK_BUILD_NATIVE")}
    require(os.getenv("MEMORY_BOOK_BUILD_NATIVE") == "1", "Required native build flag missing")
    snapshot["native_compiler_version"] = subprocess.check_output([os.environ["CC"], "--version"], text=True)
    snapshot["machine"] = platform.machine()
    cpu = Path("/proc/cpuinfo")
    if cpu.is_file():
        first = cpu.read_text().split("\n\n", 1)[0]
        snapshot["cpu"] = {key.strip(): value.strip() for line in first.splitlines() if ":" in line
                           for key, value in [line.split(":", 1)] if key.strip() in
                           ("vendor_id", "cpu family", "model", "model name", "stepping", "microcode", "flags")}
    return snapshot


def checked_archive_members(bundle, destination):
    """The pinned upstream ZIP has one empty '/' directory marker; no content."""
    destination = Path(destination).resolve()
    members, skipped = [], []
    for member in bundle.infolist():
        if member.filename == "/":
            require(member.is_dir() and member.file_size == 0, "Unexpected nonempty ZIP root marker")
            skipped.append(member.filename)
            continue
        target = (destination / member.filename).resolve()
        require(target == destination or destination in target.parents, "Archive member escapes fresh corpus cache")
        members.append(member)
    return members, skipped


def prepare_public_corpus(plan, cache, output):
    """Acquire the previously verified official public archive with an exact hash."""
    from memory_bench.dataset.knowledge_data import LEGALBENCH_URL, CACHE
    require(Path(CACHE).resolve() == cache.resolve(), "Official loader cache differs")
    archive_pin = plan["data_archive"]
    require(LEGALBENCH_URL == archive_pin["url"], "Public dataset URL changed from original loader")
    require(not cache.exists(), "Fresh empty hosted corpus cache required")
    cache.mkdir(parents=True)
    archive = cache / "original-legalbenchrag.zip"
    started = time.perf_counter()
    with urllib.request.urlopen(LEGALBENCH_URL, timeout=600) as response, archive.open("xb") as stream:
        shutil.copyfileobj(response, stream, 1024 * 1024)
    require(archive.stat().st_size == archive_pin["bytes"] and sha(archive) == archive_pin["sha256"],
            "Downloaded original public corpus archive changed")
    destination = cache / "legalbench_rag"
    destination.mkdir()
    with zipfile.ZipFile(archive) as bundle:
        members, skipped = checked_archive_members(bundle, destination)
        for member in members:
            bundle.extract(member, destination)
        member_count = len(bundle.infolist())
    for relative, expected in plan["benchmark_data_hashes"].items():
        require(sha(child(cache, relative)) == expected, "Original benchmark data changed: " + relative)
    (destination / ".complete").touch(exist_ok=False)
    _, documents, queries = load_originals(plan)
    receipt = {"public_url": LEGALBENCH_URL, "bytes": archive.stat().st_size, "sha256": sha(archive),
               "zip_members": member_count, "skipped_empty_directory_markers": skipped,
               "duration_seconds": time.perf_counter() - started,
               "documents": len(documents), "queries": len(queries),
               "neutral_filenames": all(d.filename == d.id + ".txt" for d in documents),
               "complete_original_content_receipts_verified": True,
               "original_query_gold_order_verified": True,
               "source": "Official zeroentropy-ai/legalbenchrag README public download, identical pinned AMB loader URL; no private account/credentials."}
    write(output / "public-data-download.json", receipt)
    return receipt


def stage(argv, cwd, output, name, ledger):
    began = time.perf_counter()
    entry = {"stage": name, "argv": list(map(str, argv)), "cwd": str(cwd), "started_at": utc()}
    ledger.append(entry)
    write(output / "process-exits.json", ledger)
    with (output / (name + ".log")).open("xb") as log:
        process = subprocess.run(list(map(str, argv)), cwd=cwd, stdout=log, stderr=subprocess.STDOUT)
    entry.update(exit_code=process.returncode, duration_seconds=time.perf_counter() - began, completed_at=utc())
    write(output / "process-exits.json", ledger)
    require(process.returncode == 0, name + " failed; preserved log and process exit")


def run(plan_path, execution_freeze, upstream, cache, output):
    plan_path, execution_freeze, upstream, cache, output = map(lambda p: Path(p).resolve(),
                                                             (plan_path, execution_freeze, upstream, cache, output))
    freeze = read(execution_freeze)
    require(freeze["schema"] == "ai-memory-book-round7-legal-official-execution-v1" and
            freeze["execution_authorized"] is True, "Root has not published an authorized execution freeze")
    require(freeze["repository"] == REPOSITORY and freeze["branch_ref"] == BRANCH,
            "Execution freeze repository/branch differs")
    require(os.environ.get("GITHUB_REPOSITORY") == REPOSITORY and os.environ.get("GITHUB_REF") == BRANCH
            and os.environ.get("GITHUB_EVENT_NAME") == "push", "Only the frozen own-repository branch push may execute")
    require(os.environ.get("GITHUB_RUN_ATTEMPT") == "1", "No automatic repeat of a frozen full official run")
    require(git_head(ROOT) == os.environ["GITHUB_SHA"], "Actual project checkout differs from workflow source SHA")
    require(freeze["maximum_official_runs"] == 1, "Unexpected official run budget")
    plan = load_plan(plan_path, freeze["plan_sha256"])
    require(not output.exists(), "Fresh evidence output directory required")
    require(all(not os.getenv(name) for name in
                ("AMB_LEGALBENCH_NAMES", "HINDSIGHT_EVAL_KNOWLEDGE_CACHE", "AI_MEMORY_BOOK_REPO")),
            "Undeclared filename/cache/core-source override")
    require(Path(os.environ["AMB_KNOWLEDGE_CACHE"]).resolve() == cache, "Frozen cache environment differs")
    run_root = upstream / "outputs/legalbench-rag" / PROVIDER_NAME
    require(not run_root.exists(), "Fresh official run/store/response path required")
    require(not cache.exists(), "Fresh original corpus cache required")
    free = shutil.disk_usage(output.parent).free
    require(free >= MIN_FREE_BYTES, "Insufficient hosted disk before download/ingestion")
    output.mkdir(parents=True)
    started = {"source_commit": git_head(ROOT), "plan_sha256": sha(plan_path),
               "execution_freeze_sha256": sha(execution_freeze), "started_at": utc(),
               "workflow_run": os.environ["GITHUB_RUN_ID"], "workflow_attempt": os.environ["GITHUB_RUN_ATTEMPT"],
               "repository": REPOSITORY, "ref": BRANCH, "fresh_run_path_absent": True,
               "fresh_cache_path_absent": True, "disk_free_before_bytes": free,
               "minimum_disk_bytes": MIN_FREE_BYTES, "official_run_limit": 1,
               "scope": "Fresh714 original neutral documents into actual native persisted store, then unchanged original CLI full776. Exposed historical regression/provider verification only."}
    write(output / "execution-started.json", started)
    ledger, began, passed = [], time.perf_counter(), False
    try:
        source_checks = verify_sources(plan, upstream)
        write(output / "source-checks-before.json", source_checks)
        before = runtime(upstream, plan)
        write(output / "runtime-before.json", before)
        stage([sys.executable, "-B", HERE / "test_audit_contracts.py", "--report", output / "audit-contracts.json"],
              ROOT, output, "audit-contracts", ledger)
        stage([sys.executable, "-B", HERE / "test_provider_contracts.py",
               "--temporary-root", os.environ["RUNNER_TEMP"]],
              ROOT, output, "provider-contracts", ledger)
        write(output / "provider-contracts.json", read(output / "provider-contracts.log"))
        prepare_public_corpus(plan, cache, output)
        require(shutil.disk_usage(output).free >= MIN_FREE_BYTES, "Insufficient hosted disk before actual fresh native ingestion")
        official = [sys.executable, "-B", HERE / "run_official.py", "run",
                    "--dataset", "legalbench-rag", "--split", "mini", "--memory", PROVIDER_NAME,
                    "--name", PROVIDER_NAME]
        stage(official, upstream, output, "official-cli", ledger)
        store, result = run_root / "_store/mini/all", run_root / "retrieval/mini.json"
        receipts = store / "ai-memory-book-retrieval.jsonl"
        stage([sys.executable, "-B", HERE / "audit_official.py", "--receipts", receipts, "--result", result,
               "--plan", plan_path, "--upstream", upstream, "--output", output / "response-audit"],
              ROOT, output, "response-audit", ledger)
        stage([sys.executable, "-B", HERE / "audit_store.py", "--store", store, "--plan", plan_path,
               "--upstream", upstream, "--output", output / "store-audit"],
              ROOT, output, "store-audit", ledger)
        after = runtime(upstream, plan)
        write(output / "runtime-after.json", after)
        require(after == before, "Actual runtime bytes/settings changed during official execution")
        require(verify_sources(plan, upstream) == source_checks, "Source closure changed during official execution")
        source_audit = read(output / "response-audit/source-audit.json")
        store_audit = read(output / "store-audit/full-store-audit.json")
        require(source_audit["status"] == "PASS_ALL776_ACTUAL_OFFICIAL_RESPONSES" and
                store_audit["status"] == "PASS_COMPLETE_ACTUAL_NATIVE_STORE", "Required actual audits incomplete")
        passed = True
    except BaseException as exc:
        write(output / "failure.json", {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()})
        raise
    finally:
        write(output / "execution-completed.json",
              {**started, "completed_at": utc(), "duration_seconds": time.perf_counter() - began,
               "status": "PASS_FRESH_OFFICIAL_CLI_STORE_RESPONSE_PARITY" if passed else "FAILED_OR_INCOMPLETE",
               "processes": ledger, "official_cli_invocations": sum(row["stage"] == "official-cli" for row in ledger),
               "paid_model_calls": 0, "organizer_acceptance_claimed": False,
               "disk_free_after_bytes": shutil.disk_usage(output).free})


def compress_exact(source, target):
    with Path(source).open("rb") as incoming, Path(target).open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=9) as outgoing:
            shutil.copyfileobj(incoming, outgoing, 1024 * 1024)
    actual = hashlib.sha256()
    with gzip.open(target, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            actual.update(block)
    expected = sha(source)
    require(actual.hexdigest() == expected, "Lossless compression verification failed")
    return {"source_bytes": Path(source).stat().st_size, "source_sha256": expected,
            "compressed_bytes": Path(target).stat().st_size, "compressed_sha256": sha(target)}


def archive(upstream, output):
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    run_root = Path(upstream).resolve() / "outputs/legalbench-rag" / PROVIDER_NAME
    store, compressed = run_root / "_store/mini/all", {}
    for source, name in ((run_root / "retrieval/mini.json", "official-result.json.gz"),
                         (store / "ai-memory-book-retrieval.jsonl", "retrieval-receipts.jsonl.gz"),
                         (store / "ai-memory-book-sources.json", "source-mapping.json.gz")):
        if source.is_file():
            compressed[name] = compress_exact(source, output / name)
    write(output / "lossless-archive.json", {"files": compressed,
          "scope": "Exact original official/result/receipt bytes, every returned source slice and current-run timing. No result rewriting or old cost substitution. SQLite files audited in place; hashes and all714 original-content receipts retained."})
    copied = {}
    for name in ("plan.json", "execution-freeze.json"):
        source = HERE / name
        if source.is_file():
            destination = output / name
            shutil.copyfile(source, destination)
            copied[name] = sha(destination)
    inventory = {str(path.relative_to(output)): {"bytes": path.stat().st_size, "sha256": sha(path)}
                 for path in sorted(output.rglob("*")) if path.is_file()
                 and path.name not in ("artifact-inventory.json", "SHA256SUMS")}
    write(output / "artifact-inventory.json", {"source_commit": os.getenv("GITHUB_SHA"),
          "workflow_run": os.getenv("GITHUB_RUN_ID"), "frozen_files": copied, "files": inventory})
    lines = [sha(path) + "  " + str(path.relative_to(output)) for path in sorted(output.rglob("*"))
             if path.is_file() and path.name != "SHA256SUMS"]
    (output / "SHA256SUMS").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    execute = commands.add_parser("run")
    execute.add_argument("--plan", type=Path, required=True)
    execute.add_argument("--execution-freeze", type=Path, required=True)
    execute.add_argument("--upstream", type=Path, required=True)
    execute.add_argument("--cache", type=Path, required=True)
    execute.add_argument("--output", type=Path, required=True)
    preserve = commands.add_parser("archive")
    preserve.add_argument("--upstream", type=Path, required=True)
    preserve.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "run":
        run(args.plan, args.execution_freeze, args.upstream, args.cache, args.output)
    else:
        archive(args.upstream, args.output)
