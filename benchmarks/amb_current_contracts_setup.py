"""Prepare an isolated AMB runtime for the current checkout's native contracts.

This helper installs no packages and runs no tests, scorer or benchmark. It
reads an immutable upstream Git commit, defers two unused optional imports,
and copies the current project's canonical adapters without editing either
source checkout. The returned runtime can also be reused by local validation.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import traceback


UPSTREAM_URL = "https://github.com/Afloat16/agent-memory-benchmark.git"
UPSTREAM_COMMIT = "595afd0c78c6721339880a2145b8087db6081310"
OPTIONAL_PATCH = "benchmarks/reports/amb-20261210/optional-imports.patch"
OPTIONAL_PATCH_SHA256 = "7b2aad690e11da07f0a13922a9f42f2b48c096b2f30392bbc1f984032b611185"
CANONICAL_COPIES = {
    "benchmarks/amb_provider.py": "src/memory_bench/memory/ai_memory_book.py",
    "benchmarks/amb_routed_provider.py": "src/memory_bench/memory/ai_memory_book_routed.py",
    "benchmarks/amb_subject_provider.py": "src/memory_bench/memory/ai_memory_book_subject.py",
    "benchmarks/amb_tagged_provider.py": "src/memory_bench/memory/ai_memory_book_tagged.py",
    "benchmarks/amb_identity_provider.py": "src/memory_bench/memory/ai_memory_book_identity.py",
    "benchmarks/amb_passage_provider.py": "src/memory_bench/memory/ai_memory_book_passage.py",
    "benchmarks/amb_sections_provider.py": "src/memory_bench/memory/ai_memory_book_sections.py",
    "benchmarks/amb_sections_v2_provider.py": "src/memory_bench/memory/ai_memory_book_sections_v2.py",
    "benchmarks/amb_sections_v3_provider.py": "src/memory_bench/memory/ai_memory_book_sections_v3.py",
    "benchmarks/amb_sections_guarded_core.py": "src/memory_bench/memory/ai_memory_book_sections_guard_core.py",
    "benchmarks/amb_sections_guarded_provider.py": "src/memory_bench/memory/ai_memory_book_sections_guarded.py",
    "benchmarks/amb_sections_optimized_core.py": "src/memory_bench/memory/ai_memory_book_sections_optimized_core.py",
    "benchmarks/amb_sections_optimized_provider.py": "src/memory_bench/memory/ai_memory_book_sections_optimized.py",
    "benchmarks/amb_sections_batched_core.py": "src/memory_bench/memory/ai_memory_book_sections_batched_core.py",
    "benchmarks/amb_sections_batched_provider.py": "src/memory_bench/memory/ai_memory_book_sections_batched.py",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def file_identity(path):
    data = Path(path).read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def inventory(root, directories):
    """Source/fixture files only; interpreter caches are not source evidence."""
    root = Path(root)
    paths = sorted({p for directory in directories for p in (root / directory).rglob("*")
                    if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"})
    return {str(p.relative_to(root)): file_identity(p) for p in paths}


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".pending")
    with temporary.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def git(root, *arguments):
    return subprocess.check_output(["git", "-C", str(root), *arguments])


def extract_pinned_sources(checkout, destination, log):
    """Archive only src/tests, then compare every extracted file to its Git blob."""
    commit = git(checkout, "rev-parse", UPSTREAM_COMMIT + "^{commit}").decode().strip()
    require(commit == UPSTREAM_COMMIT, "Pinned upstream commit is unavailable")
    expected = {}
    for entry in git(checkout, "ls-tree", "-r", "-z", UPSTREAM_COMMIT, "--", "src", "tests").split(b"\0"):
        if not entry:
            continue
        metadata, name = entry.split(b"\t", 1)
        mode, kind, blob = metadata.decode().split()
        require(kind == "blob" and mode in {"100644", "100755"}, "Unexpected upstream file type")
        expected[name.decode()] = blob
    require(expected and any(p.startswith("tests/test_ai_memory_book") for p in expected),
            "Pinned upstream provider tests are missing")
    destination.mkdir()
    seen = set()
    command = ["git", "-C", str(checkout), "archive", "--format=tar", UPSTREAM_COMMIT, "src", "tests"]
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=log) as process:
        try:
            with tarfile.open(fileobj=process.stdout, mode="r|") as archive:
                for member in archive:
                    target = (destination / member.name).resolve()
                    require(destination.resolve() in target.parents, "Unsafe upstream archive path")
                    if member.isdir():
                        target.mkdir(parents=True, exist_ok=True)
                        continue
                    require(member.isfile() and member.name in expected and member.name not in seen,
                            "Unexpected or duplicate upstream archive member")
                    seen.add(member.name)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with archive.extractfile(member) as source, target.open("xb") as output:
                        shutil.copyfileobj(source, output)
                    content = target.read_bytes()
                    blob = hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()
                    require(blob == expected[member.name], "Upstream archive changed " + member.name)
        except BaseException:
            process.kill()
            raise
        require(process.wait(timeout=60) == 0, "Pinned upstream archive failed")
    require(seen == set(expected), "Upstream archive omitted tracked src/tests files")
    return expected


def prepare_runtime(project, work, upstream_checkout, log):
    project, work = Path(project).resolve(), Path(work).resolve()
    require((project / "src/memory_book/__init__.py").is_file(), "Project source checkout is missing")
    require(not work.exists(), "Runtime directory must be new; prior attempts are never overwritten")
    require(file_identity(project / OPTIONAL_PATCH)["sha256"] == OPTIONAL_PATCH_SHA256,
            "The disclosed optional-import patch changed")
    copies = {source: {"destination": target, **file_identity(project / source)}
              for source, target in CANONICAL_COPIES.items()}
    work.mkdir(parents=True)
    if upstream_checkout is None:
        checkout = work / "pinned-checkout"
        checkout.mkdir()
        for command in (
            ["git", "-C", str(checkout), "init", "-q"],
            ["git", "-C", str(checkout), "remote", "add", "origin", UPSTREAM_URL],
            ["git", "-C", str(checkout), "fetch", "--no-tags", "--filter=blob:none", "--depth=1", "origin", UPSTREAM_COMMIT],
        ):
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=300)
    else:
        checkout = Path(upstream_checkout).resolve()
    upstream = work / "upstream"
    original_blobs = extract_pinned_sources(checkout, upstream, log)
    original_files = inventory(upstream, ("src", "tests"))
    patch_environment = os.environ.copy()
    patch_environment["GIT_CEILING_DIRECTORIES"] = str(upstream.parent)
    subprocess.run(["git", "apply", "--check", str(project / OPTIONAL_PATCH)], cwd=upstream,
                   env=patch_environment, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=60)
    subprocess.run(["git", "apply", str(project / OPTIONAL_PATCH)], cwd=upstream,
                   env=patch_environment, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=60)
    for source, record in copies.items():
        target = upstream / record["destination"]
        shutil.copyfile(project / source, target)
        require(file_identity(target) == {k: record[k] for k in ("bytes", "sha256")},
                "Canonical copy differs: " + source)
    prepared_files = inventory(upstream, ("src", "tests"))
    for relative in original_files:
        if relative.startswith("tests/"):
            require(prepared_files[relative] == original_files[relative], "Pinned test or fixture was changed")
    result = {
        "schema": "amb-current-contracts-runtime-v1", "status": "PREPARED",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "project": str(project), "project_head": git(project, "rev-parse", "HEAD").decode().strip(),
        "upstream": str(upstream), "upstream_repository": UPSTREAM_URL, "upstream_commit": UPSTREAM_COMMIT,
        "copies": copies, "optional_patch": {"path": OPTIONAL_PATCH, **file_identity(project / OPTIONAL_PATCH)},
        "upstream_original_blobs": original_blobs, "upstream_original_files": original_files,
        "prepared_files": prepared_files, "tests_or_benchmarks_executed": 0,
        "pythonpath": [str(upstream / "src"), str(project), str(project / "src")],
    }
    write_json(work / "runtime.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True, help="New directory for isolated upstream src/tests")
    parser.add_argument("--receipt", type=Path, required=True, help="New JSON receipt outside the runtime directory")
    parser.add_argument("--upstream-checkout", type=Path, help="Read the pinned commit from an existing Git checkout")
    args = parser.parse_args()
    require(not args.receipt.exists(), "Setup receipt already exists")
    require(not args.receipt.resolve().is_relative_to(args.work.resolve()), "Receipt must be outside runtime directory")
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    record = {"schema": "amb-current-contracts-setup-v1", "status": "STARTED"}
    write_json(args.receipt, record)
    with args.receipt.with_suffix(".log").open("x", encoding="utf-8") as log:
        try:
            record = prepare_runtime(args.project, args.work, args.upstream_checkout, log)
        except BaseException:
            record.update(status="FAILED", error=traceback.format_exc())
            log.write(record["error"])
            raise
        finally:
            log.flush()
            os.fsync(log.fileno())
            write_json(args.receipt, record)
    print(json.dumps({"status": record["status"], "runtime": str(args.work.resolve()),
                      "pythonpath": record["pythonpath"]}))


if __name__ == "__main__":
    main()
