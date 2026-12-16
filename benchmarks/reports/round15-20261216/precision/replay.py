"""Run both stock AVA suites on a disposable local checkout with the Python wrapper."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen


def helper(path):
    spec = importlib.util.spec_from_file_location("reproduction", path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def read(path):
    return json.loads(path.read_bytes())


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def stats(path):
    data = read(path)
    score = data["retrieval"]
    rows = data["cases"]
    check = {
        "total": len(rows),
        "passes": sum(row["passed"] for row in rows),
        "active_passes": score["activeRetrievalPasses"],
        "mean_precision": score["meanPrecision"],
        "mean_recall": score["meanRecall"],
        "passed_mask": "".join("1" if row["passed"] else "0" for row in rows),
        "identity_order": digest([[r["caseId"], r.get("turnIndex")] for r in rows]),
        "results_sha256": digest(
            [
                {k: v for k, v in row.items() if k != "retrievalLatencyMs"}
                for row in rows
            ]
        ),
    }
    check["precision_denominator"] = sum(
        r["retrievalPrecision"] is not None for r in rows
    )
    check["recall_denominator"] = sum(r["retrievalRecall"] is not None for r in rows)
    if "driftScore" not in rows[0]:
        active = [
            row["retrievalPrecision"]
            for row in rows
            if row["retrievalRecall"] is not None
        ]
        check["fixed_active_precision"] = round(sum(active) / len(active), 6)
    if "driftScore" in rows[0]:
        check["mean_drift"] = round(
            sum(row["driftScore"] for row in rows) / len(rows), 6
        )
    return check


def provider_summary(folder):
    lines = (folder / "server.log").read_text().splitlines()
    ops = "".join(
        "A"
        if "POST /add " in line
        else "S"
        if "POST /search " in line
        else "R"
        if "DELETE /reset " in line
        else ""
        for line in lines
    )
    session = ops.rsplit("R", 1)[-1]
    return {
        "single": stats(folder / "retrieval-report-ai-memory-book.json"),
        "session": stats(folder / "session-retrieval-report-ai-memory-book.json"),
        "session_http_order": session,
    }


def run(upstream, wrapper, provider, out, main_control=False):
    checks = helper(wrapper / "run_official.py")
    bundle = checks.verify_bundle()
    if checks.git(upstream, "rev-parse", "HEAD") != checks.BENCHMARK_COMMIT:
        raise ValueError("wrong upstream")
    if (provider / ".git").exists():
        if checks.git(
            provider,
            "status",
            "--porcelain",
            "--",
            "src/memory_book",
            "benchmarks/precisionmem_service.py",
        ):
            raise ValueError("provider source changed")
        commit = checks.git(provider, "rev-parse", "HEAD")
    elif not main_control:
        commit = helper(wrapper / "fetch_source.py").verify(provider)["commit"]
    else:
        raise ValueError("the main control requires a clean checkout")
    if main_control:
        if commit != "696fb46c4193fa3cb7ff124e29385f93a4393588":
            raise ValueError("wrong control revision")
        service = provider / "benchmarks/precisionmem_service.py"
    else:
        if commit != bundle["provider_commit"]:
            raise ValueError("wrong provider revision")
        for path, entry in read(wrapper / "source-manifest.json")["files"].items():
            if checks.sha(provider / path) != entry["sha256"]:
                raise ValueError(f"changed provider file {path}")
        service = wrapper / "ai_memory_book_service.py"
    if checks.sha(service) != bundle["service_sha256"]:
        raise ValueError("service mismatch")
    out.mkdir(parents=True)
    cfg = json.loads(checks.git(upstream, "show", "HEAD:providers.config.json"))
    cfg.update(read(wrapper / "providers_config.json"))
    checks.write_json(upstream / "providers.config.json", cfg)
    protocol = checks.protocol_snapshot(upstream)
    coverage = checks.expected_coverage(upstream)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = str(sock.getsockname()[1])
    url = f"http://127.0.0.1:{port}"
    env = dict(
        os.environ,
        PYTHONPATH=os.pathsep.join([str(provider / "src"), str(service.parent)]),
        MEMORY_BOOK_TEXT_BACKEND="python",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONUNBUFFERED="1",
        MEMORY_PROVIDER=checks.PROVIDER,
        AI_MEMORY_BOOK_URL=url,
        RESEED="true",
        FORCE_COLOR="0",
        TMPDIR=str(out),
    )
    checks.write_json(
        out / "freeze.json",
        {"wrapper": bundle, "protocol": protocol, "provider": commit},
    )
    with (out / "server.log").open("w") as file:
        proc = subprocess.Popen(
            [
                sys.executable,
                "-B",
                "-m",
                "uvicorn",
                service.stem + ":create_app",
                "--factory",
                "--host",
                "127.0.0.1",
                "--port",
                port,
            ],
            cwd=service.parent,
            env=env,
            stdout=file,
            stderr=subprocess.STDOUT,
        )
        try:
            for _ in range(150):
                if proc.poll() is not None:
                    raise RuntimeError("provider exited")
                try:
                    with urlopen(url + "/openapi.json", timeout=2) as response:
                        if "/search" in json.load(response)["paths"]:
                            break
                except OSError:
                    pass
                time.sleep(0.2)
            else:
                raise TimeoutError("provider startup")
            for suite, test, filename in checks.SUITES:
                path = upstream / "test-results" / filename
                path.unlink(missing_ok=True)
                tap = out / (suite + ".tap")
                with tap.open("w") as log:
                    ctrl = subprocess.run(
                        [
                            "node",
                            "node_modules/ava/entrypoints/cli.js",
                            "--tap",
                            "--timeout",
                            "10m",
                            test,
                        ],
                        cwd=upstream,
                        env=env,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                        timeout=900,
                        check=False,
                    )
                row = checks.validate_report(read(path), suite, coverage)
                checks.validate_tap(
                    tap.read_text(),
                    row["ava_tests"],
                    row["ava_failed_tests"],
                    ctrl.returncode,
                )
                (out / filename).write_bytes(path.read_bytes())
        finally:
            if proc.poll() is None:
                proc.terminate()
            proc.wait(timeout=30)
    checks.audit_service_log(
        (out / "server.log").read_text(), len(coverage["belief_ids"])
    )
    if (
        protocol != checks.protocol_snapshot(upstream)
        or bundle != checks.verify_bundle()
    ):
        raise ValueError("protocol or adapter drift")
    return provider_summary(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("upstream", "wrapper", "provider", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--main-control", action="store_true")
    args = parser.parse_args()
    result = run(
        args.upstream.resolve(),
        args.wrapper.resolve(),
        args.provider.resolve(),
        args.output.resolve(),
        args.main_control,
    )
    print(json.dumps(result, indent=2, sort_keys=True))
