"""Freeze and compare opt-in retrieval using both unchanged official suites.

The controller can read fixtures to verify completeness; the separate HTTP
provider cannot. Public benchmark outcomes must not select a revised policy.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

from benchmarks.competitors.precisionmembench import run_official as official


ROOT = Path(__file__).resolve().parents[1]


def _source_files() -> list[Path]:
    names = sorted((ROOT / "src" / "memory_book").rglob("*.py"))
    names += [ROOT / name for name in (
        "benchmarks/precisionmem_service.py",
        "benchmarks/precisionmem_experimental_service.py",
        "benchmarks/precisionmem_experiment.py",
        "benchmarks/competitors/precisionmembench/run_official.py",
        "benchmarks/competitors/precisionmembench/providers_config.json",
        "tests/test_precision_recall.py",
        "tests/test_precisionmem_experimental_service.py",
    )]
    if not (ROOT / "src/memory_book/precision_recall.py").is_file():
        raise ValueError("candidate implementation is missing")
    if any(not p.is_file() for p in names):
        raise ValueError("a required implementation or validation file is missing")
    return names


def source_hashes() -> dict:
    return {p.relative_to(ROOT).as_posix(): official.sha(p) for p in _source_files()}


def _environment() -> dict:
    temporary = ROOT / ".artifacts" / "precision-recall-temp"
    temporary.mkdir(parents=True, exist_ok=True)
    return {**os.environ, "PYTHONPATH": os.pathsep.join((str(ROOT / "src"), str(ROOT))),
            "MEMORY_BOOK_TEXT_BACKEND": "python", "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONUNBUFFERED": "1", "MEMORY_PROVIDER": official.PROVIDER,
            "TMPDIR": str(temporary),
            "AI_MEMORY_BOOK_URL": "http://127.0.0.1:8080", "RESEED": "true",
            "FORCE_COLOR": "0"}


def _port_is_free() -> bool:
    with socket.socket() as stream:
        return stream.connect_ex(("127.0.0.1", 8080)) != 0


def _ready(process: subprocess.Popen, strategy: str) -> None:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("temporary provider exited during startup")
        try:
            with urllib.request.urlopen("http://127.0.0.1:8080/health", timeout=1) as response:
                if json.load(response) == {"ok": True, "strategy": strategy}:
                    return
        except (OSError, urllib.error.URLError):
            pass
        time.sleep(0.1)
    raise TimeoutError("temporary provider did not become ready")


def _terminate(process: subprocess.Popen) -> None:
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=10)


def evaluate(upstream: Path, output: Path, strategies: list[str]) -> dict:
    if output.exists() and any(output.iterdir()):
        raise ValueError("use a new empty output directory for a frozen run")
    if official.git(upstream, "rev-parse", "HEAD") != official.BENCHMARK_COMMIT:
        raise ValueError("official checkout is not at the required revision")
    if not _port_is_free():
        raise RuntimeError("port 8080 is already in use; no existing service was touched")
    configuration = json.loads(official.git(upstream, "show", "HEAD:providers.config.json"))
    configuration.update(official.read_json(official.ROOT / "providers_config.json"))
    official.write_json(upstream / "providers.config.json", configuration)
    protocol = official.protocol_snapshot(upstream)
    coverage = official.expected_coverage(upstream)
    frozen = source_hashes()
    output.mkdir(parents=True, exist_ok=True)
    receipt = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "source_base_commit": official.git(ROOT, "rev-parse", "HEAD"),
        "source_files": frozen,
        "benchmark_commit": official.BENCHMARK_COMMIT,
        "strategies": strategies,
        "backend": "python",
        "candidate_parameters": "library defaults; no benchmark-specific parameters",
        "public_benchmark_exposure": "prior native aggregate and category diagnostics were reviewed",
        "development": "independent synthetic lexical-frontier fixtures; no numeric threshold search",
        "evaluation_status": "running",
        "official_leaderboard_accepted": False,
        "python": sys.version,
        "platform": platform.platform(),
        "node": subprocess.check_output(["node", "--version"], text=True).strip(),
    }
    official.write_json(output / "source-freeze.json", receipt)
    official.write_json(output / "protocol-snapshot.json", protocol)
    official.write_json(output / "coverage.json", coverage)
    matrix = []
    for strategy in strategies:
        destination = output / strategy
        destination.mkdir()
        service_log = destination / "service.log"
        process = None
        service_error = None
        with service_log.open("w", encoding="utf-8") as stream:
            try:
                if source_hashes() != frozen:
                    raise ValueError("provider or controller changed after freeze")
                process = subprocess.Popen(
                    [sys.executable, "-m", "benchmarks.precisionmem_experimental_service",
                     "--strategy", strategy], cwd=ROOT, env=_environment(),
                    stdout=stream, stderr=subprocess.STDOUT,
                )
                _ready(process, strategy)
                for suite, test_file, report_name in official.SUITES:
                    row = {"strategy": strategy, "suite": suite, "status": "running"}
                    matrix.append(row)
                    official.write_json(output / "matrix.json", matrix)
                    log = destination / f"{suite}.tap"
                    report_path = upstream / "test-results" / report_name
                    report_path.unlink(missing_ok=True)
                    command = ["node", "node_modules/ava/entrypoints/cli.js", "--tap",
                               "--timeout", "10m", test_file]
                    try:
                        with log.open("w", encoding="utf-8") as run_log:
                            result = subprocess.run(command, cwd=upstream, env=_environment(),
                                                    stdout=run_log, stderr=subprocess.STDOUT,
                                                    timeout=900, check=False)
                        row["exit_code"] = result.returncode
                        report = official.read_json(report_path)
                        (destination / report_name).write_bytes(report_path.read_bytes())
                        measured = official.validate_report(report, suite, coverage)
                        official.validate_tap(log.read_text(encoding="utf-8"),
                                              measured["ava_tests"], measured["ava_failed_tests"],
                                              result.returncode)
                        if (official.protocol_snapshot(upstream) != protocol
                                or source_hashes() != frozen):
                            raise ValueError("frozen provider, controller, or protocol changed")
                        row.update(measured, status="complete", report_sha256=official.sha(report_path))
                    except Exception as exc:
                        row.update(status="incomplete", error=f"{type(exc).__name__}: {exc}")
                        if report_path.is_file():
                            (destination / report_name).write_bytes(report_path.read_bytes())
                    finally:
                        row["command"] = command
                        if log.exists():
                            row["log_sha256"] = official.sha(log)
                        official.write_json(output / "matrix.json", matrix)
                        print(json.dumps(row, sort_keys=True), flush=True)
            except Exception as exc:
                service_error = f"{type(exc).__name__}: {exc}"
            finally:
                if process is not None:
                    _terminate(process)
        if service_error:
            matrix.append({"strategy": strategy, "suite": "service", "status": "incomplete",
                           "error": service_error})
        else:
            try:
                access = official.audit_service_log(service_log.read_text(encoding="utf-8"),
                                                    len(coverage["belief_ids"]))
                official.write_json(destination / "http-audit.json", access)
            except Exception as exc:
                matrix.append({"strategy": strategy, "suite": "http-audit", "status": "incomplete",
                               "error": f"{type(exc).__name__}: {exc}"})
        official.write_json(output / "matrix.json", matrix)
    complete = len(matrix) == 2 * len(strategies) and all(r["status"] == "complete" for r in matrix)
    if source_hashes() != frozen or official.protocol_snapshot(upstream) != protocol:
        complete = False
    receipt.update(evaluation_status="complete" if complete else "incomplete",
                   finished_at=datetime.now(timezone.utc).isoformat())
    # The original freeze is kept byte-for-byte, separately from this completion receipt.
    official.write_json(output / "completion.json", {**receipt, "matrix": matrix})
    manifest = {p.relative_to(output).as_posix(): official.sha(p)
                for p in sorted(output.rglob("*")) if p.is_file()}
    official.write_json(output / "artifact-manifest.json", manifest)
    return {"complete": complete, "matrix": matrix}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--strategy", choices=("all", "native", "precision"), default="all")
    args = parser.parse_args()
    strategies = ["native", "precision"] if args.strategy == "all" else [args.strategy]
    result = evaluate(args.upstream.resolve(), args.output.resolve(), strategies)
    if not result["complete"]:
        raise SystemExit("experiment incomplete; partial evidence retained")


if __name__ == "__main__":
    main()
