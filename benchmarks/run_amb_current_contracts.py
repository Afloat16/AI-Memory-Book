"""Run mandatory native AMB contracts against this project's current source.

The frozen upstream suite and current shared/batched suites are separate
groups. Import errors, empty/incomplete collection, every skip, expected
failure and missing native code fail the gate. No dataset scorer or timing
benchmark is invoked. Preparation and dependency installation are separate.
"""
from __future__ import annotations

import argparse
import contextlib
from datetime import datetime, timezone
import importlib
import importlib.machinery
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import platform
import sqlite3
import sys
import traceback
import unittest

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchmarks.amb_current_contracts_setup import (
    CANONICAL_COPIES, UPSTREAM_COMMIT, file_identity, git, inventory, require, write_json,
)


PROJECT_SUITES = (
    ("shared-ranking", "tests/test_amb_sections_optimized.py", 7),
    ("batched-anchors", "tests/test_amb_sections_batched.py", 13),
)
RUNNER_FILES = (
    "benchmarks/run_amb_current_contracts.py", "benchmarks/amb_current_contracts_setup.py",
    "tests/test_amb_current_contracts_runner.py", "setup.py", "pyproject.toml",
)


def flatten(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from flatten(test)
        else:
            yield test


def collect_files(paths, namespace, minimum, exact=None):
    """Load explicit files without unittest's import-error placeholder tests."""
    require(bool(paths), "No contract test files were selected")
    collected = unittest.TestSuite()
    for path in paths:
        path = Path(path).resolve()
        require(path.is_file(), "Required contract file is missing: " + str(path))
        name = "_amb_current_" + namespace.replace("-", "_") + "_" + path.stem
        require(name not in sys.modules, "Contract module was already loaded: " + name)
        spec = importlib.util.spec_from_file_location(name, path)
        require(spec is not None and spec.loader is not None, "Contract module cannot be loaded")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        try:
            spec.loader.exec_module(module)
        except BaseException:
            sys.modules.pop(name, None)
            raise
        loader = unittest.TestLoader()
        group = loader.loadTestsFromModule(module)
        require(not loader.errors, "Contract collection errors: " + "\n".join(loader.errors))
        collected.addTests(group)
    tests = list(flatten(collected))
    ids = [test.id() for test in tests]
    require(len(ids) > 0 and len(ids) >= minimum, "Contract collection is empty or below its required count")
    require(exact is None or len(ids) == exact, "Pinned contract test count changed")
    require(len(set(ids)) == len(ids), "Duplicate contract test IDs")
    return unittest.TestSuite(tests), ids


class ContractResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.started_ids = []
        self.success_ids = []

    def startTest(self, test):
        self.started_ids.append(test.id())
        super().startTest(test)

    def addSuccess(self, test):
        self.success_ids.append(test.id())
        super().addSuccess(test)


def execute_suite(suite, collected_ids, stream):
    result = unittest.TextTestRunner(stream=stream, verbosity=2, resultclass=ContractResult).run(suite)
    issues = []
    if not collected_ids or result.testsRun != len(collected_ids):
        issues.append("empty or incomplete execution")
    if result.started_ids != collected_ids or result.success_ids != collected_ids:
        issues.append("not every collected test completed successfully, in order")
    if len(set(collected_ids)) != len(collected_ids):
        issues.append("duplicate test IDs")
    for label, entries in (("failures", result.failures), ("errors", result.errors),
                           ("skips", result.skipped), ("expected failures", result.expectedFailures),
                           ("unexpected successes", result.unexpectedSuccesses)):
        if entries:
            issues.append(label)
    return {
        "status": "PASS" if not issues else "FAIL", "gate_issues": issues,
        "collected": len(collected_ids), "tests_run": result.testsRun,
        "successes": len(result.success_ids), "failures": len(result.failures),
        "errors": len(result.errors), "skips": len(result.skipped),
        "expected_failures": len(result.expectedFailures),
        "unexpected_successes": len(result.unexpectedSuccesses),
        "collected_ids": collected_ids, "started_ids": result.started_ids,
        "success_ids": result.success_ids,
        "failure_details": [{"id": test.id(), "traceback": detail} for test, detail in result.failures],
        "error_details": [{"id": test.id(), "traceback": detail} for test, detail in result.errors],
        "skip_details": [{"id": test.id(), "reason": reason} for test, reason in result.skipped],
    }


def verify_prepared_runtime(project, runtime):
    manifest = json.loads((runtime / "runtime.json").read_text(encoding="utf-8"))
    upstream = runtime / "upstream"
    require(manifest["status"] == "PREPARED" and manifest["upstream_commit"] == UPSTREAM_COMMIT,
            "Runtime does not use the pinned upstream")
    require(Path(manifest["project"]).resolve() == project and Path(manifest["upstream"]).resolve() == upstream,
            "Runtime belongs to another checkout or directory")
    require(set(manifest["copies"]) == set(CANONICAL_COPIES), "Runtime canonical mapping changed")
    require(inventory(upstream, ("src", "tests")) == manifest["prepared_files"],
            "Prepared upstream source, tests or fixtures changed")
    for source, destination in CANONICAL_COPIES.items():
        expected = manifest["copies"][source]
        require(expected["destination"] == destination, "Canonical destination changed")
        require(file_identity(project / source) == file_identity(upstream / destination)
                == {key: expected[key] for key in ("bytes", "sha256")},
                "Prepared adapter is stale or from another source: " + source)
    for relative, original in manifest["upstream_original_files"].items():
        if relative.startswith("tests/"):
            require(file_identity(upstream / relative) == original, "Pinned upstream test or fixture changed")
    return manifest


def project_sources(project, require_committed=False):
    paths = {str(path.relative_to(project)) for path in (project / "src/memory_book").rglob("*")
             if path.is_file() and path.suffix in {".py", ".c", ".h"}}
    paths.update(CANONICAL_COPIES)
    paths.update(path for _, path, _ in PROJECT_SUITES)
    paths.update(RUNNER_FILES)
    result = {relative: file_identity(project / relative) for relative in sorted(paths)}
    if require_committed:
        for relative in result:
            require(git(project, "show", "HEAD:" + relative) == (project / relative).read_bytes(),
                    "Contract source differs from the checkout commit: " + relative)
    return result


def module_origins(project, upstream):
    result = {}
    for name, module in sorted(sys.modules.items()):
        if name == "memory_book" or name.startswith("memory_book."):
            allowed = project / "src/memory_book"
        elif name == "memory_bench" or name.startswith("memory_bench."):
            allowed = upstream / "src/memory_bench"
        elif name.startswith("benchmarks.amb_") or name == "benchmarks.run_amb_current_contracts":
            allowed = project / "benchmarks"
        else:
            continue
        origin = getattr(module, "__file__", None)
        require(origin is not None, "Required module has no source origin: " + name)
        path = Path(origin).resolve()
        require(path.is_relative_to(allowed), "Module was loaded from another checkout: " + name)
        result[name] = {"path": str(path), **file_identity(path)}
    return result


def native_preflight(project, upstream):
    require(os.environ.get("MEMORY_BOOK_TEXT_BACKEND", "native") == "native", "Native backend is required")
    os.environ["MEMORY_BOOK_TEXT_BACKEND"] = "native"
    os.environ["AI_MEMORY_BOOK_REPO"] = str(project)
    for location in reversed((upstream / "src", project, project / "src")):
        sys.path.insert(0, str(location))
    importlib.invalidate_caches()
    backend = importlib.import_module("memory_book._text_backend")
    native = importlib.import_module("memory_book._native")
    require(backend.BACKEND_NAME == "native", "MemoryBook silently selected a non-native backend")
    require(isinstance(native.__spec__.loader, importlib.machinery.ExtensionFileLoader),
            "Native module is not a compiled extension")
    require(Path(native.__file__).resolve().is_relative_to(project / "src/memory_book"),
            "Native extension is not from the current project source")
    for destination in CANONICAL_COPIES.values():
        importlib.import_module(destination.removeprefix("src/").removesuffix(".py").replace("/", "."))
    for module in ("benchmarks.amb_sections_optimized_core", "benchmarks.amb_sections_optimized_provider",
                   "benchmarks.amb_sections_batched_core", "benchmarks.amb_sections_batched_provider"):
        importlib.import_module(module)
    tokens = importlib.import_module("memory_book.token_budget")
    require(tokens.TokenCounter("cl100k_base").count("Original source records.") > 0,
            "Required real tokenizer did not initialize")
    require(importlib.metadata.version("tiktoken") == "0.12.0", "Pinned tokenizer version changed")
    return {
        "python": sys.version, "executable": sys.executable, "platform": platform.platform(),
        "sqlite": sqlite3.sqlite_version, "backend": backend.BACKEND_NAME,
        "tiktoken": importlib.metadata.version("tiktoken"),
        "native_extension": {"path": str(Path(native.__file__).resolve()), **file_identity(native.__file__)},
        "environment": {key: os.environ.get(key) for key in (
            "MEMORY_BOOK_TEXT_BACKEND", "AI_MEMORY_BOOK_REPO", "TIKTOKEN_CACHE_DIR", "PYTHONHASHSEED",
            "CC", "LDSHARED", "GITHUB_REPOSITORY", "GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="New directory for results and failure logs")
    parser.add_argument("--require-committed", action="store_true")
    args = parser.parse_args()
    project, runtime, output = args.project.resolve(), args.runtime.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    summary = {"schema": "amb-current-contracts-result-v1", "status": "STARTED", "stage": "preflight",
               "started_utc": datetime.now(timezone.utc).isoformat(), "groups": [],
               "benchmark_or_scorer_invocations": 0}
    write_json(output / "summary.json", summary)
    exit_code = 1
    with (output / "tests.log").open("x", encoding="utf-8", buffering=1) as log:
        with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
            try:
                prepared = verify_prepared_runtime(project, runtime)
                upstream = runtime / "upstream"
                summary["project_head"] = git(project, "rev-parse", "HEAD").decode().strip()
                summary["project_tree"] = git(project, "rev-parse", "HEAD^{tree}").decode().strip()
                summary["tracked_worktree_changes"] = git(project, "diff", "--name-only", "HEAD").decode().splitlines()
                summary["prepared_runtime_sha256"] = file_identity(runtime / "runtime.json")["sha256"]
                before = project_sources(project, args.require_committed)
                write_json(output / "project-sources-before.json", before)
                summary["runtime"] = native_preflight(project, upstream)
                origins = module_origins(project, upstream)
                write_json(output / "module-origins-before.json", origins)
                targets = [("upstream-guarded", sorted((upstream / "tests").glob("test_ai_memory_book*.py")), 52, 52)]
                targets.extend((name, [project / path], minimum, None) for name, path, minimum in PROJECT_SUITES)
                for name, paths, minimum, exact in targets:
                    summary["stage"] = "collect:" + name
                    write_json(output / "summary.json", summary)
                    suite, ids = collect_files(paths, name, minimum, exact)
                    print("\n=== " + name + ": " + str(len(ids)) + " mandatory tests ===")
                    summary["stage"] = "run:" + name
                    write_json(output / "summary.json", summary)
                    result = execute_suite(suite, ids, log)
                    result.update(name=name, files=[str(path) for path in paths], minimum_tests=minimum,
                                  exact_tests=exact)
                    summary["groups"].append(result)
                    write_json(output / "summary.json", summary)
                summary["stage"] = "source-check-after"
                after = project_sources(project, args.require_committed)
                write_json(output / "project-sources-after.json", after)
                require(before == after, "Current project source changed during contracts")
                require(verify_prepared_runtime(project, runtime) == prepared,
                        "Prepared upstream source or test identity changed during contracts")
                after_origins = module_origins(project, upstream)
                write_json(output / "module-origins-after.json", after_origins)
                require(all(after_origins.get(name) == record for name, record in origins.items()),
                        "Loaded module origins or bytes changed during contracts")
                require(importlib.import_module("memory_book._text_backend").BACKEND_NAME == "native",
                        "Native backend changed during contracts")
                summary["tests_run"] = sum(group["tests_run"] for group in summary["groups"])
                require(all(group["status"] == "PASS" for group in summary["groups"]),
                        "At least one required contract group failed its zero-skip gate")
                summary.update(status="PASS_CURRENT_NATIVE_CONTRACTS_NO_SKIPS", stage="complete")
                exit_code = 0
            except BaseException:
                summary.update(status="FAILED", error=traceback.format_exc())
                print(summary["error"])
            finally:
                summary["completed_utc"] = datetime.now(timezone.utc).isoformat()
                log.flush()
                os.fsync(log.fileno())
                write_json(output / "summary.json", summary)
    print(json.dumps({"status": summary["status"], "tests_run": summary.get("tests_run"),
                      "output": str(output), "stage": summary["stage"]}))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
