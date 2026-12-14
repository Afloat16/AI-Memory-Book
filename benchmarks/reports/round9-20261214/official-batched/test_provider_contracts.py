"""Mandatory 52 upstream and 13 current candidate contracts; no benchmark data."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys
import traceback

from audit_common import (HERE, ROOT, PROVIDER_MODULE, PROVIDER_NAME, load_plan,
                          loaded_module_origins, require, verify_sources, write)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.exists(), "New contract output required; no automatic repeat")
    args.output.mkdir(parents=True)
    report = {"status": "STARTED", "groups": [], "official_cli_invocations": 0,
              "benchmark_data_loaded": False, "model_inference_calls": 0,
              "scope": "52 frozen upstream and 13 authored batched provider tests. Tiny real native stores; no full benchmark run."}
    try:
        plan = load_plan(args.plan)
        before = verify_sources(plan, args.upstream)
        from benchmarks.run_amb_current_contracts import collect_files, execute_suite
        # The production wrapper only adds this key in its own CLI process.
        import importlib
        from memory_bench.memory import REGISTRY, get_memory_provider
        provider = importlib.import_module(PROVIDER_MODULE).AIMemoryBookSectionsBatchedProvider
        require(PROVIDER_NAME not in REGISTRY, "Unexpected preexisting candidate registry override")
        spec = importlib.util.spec_from_file_location("_round9_official_registration_contract", HERE / "run_official.py")
        wrapper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(wrapper)
        require(REGISTRY[PROVIDER_NAME] is provider and type(get_memory_provider(PROVIDER_NAME)) is provider,
                "Official wrapper did not register the actual portable provider")
        groups = (("upstream-guarded", sorted((args.upstream / "tests").glob("test_ai_memory_book*.py")), 52),
                  ("batched-anchors", [HERE / "test_batched_portable.py"], 13))
        with (args.output / "tests.log").open("x", encoding="utf-8") as stream:
            for name, paths, count in groups:
                suite, ids = collect_files(paths, "official_" + name, minimum=count, exact=count)
                result = execute_suite(suite, ids, stream)
                report["groups"].append({"name": name, **result})
                write(args.output / "summary.json", report)
                require(result["status"] == "PASS", "Mandatory complete zero-skip contracts failed: " + name)
        report["tests_run"] = sum(group["tests_run"] for group in report["groups"])
        require(report["tests_run"] == 65, "Official candidate contract population changed")
        require(verify_sources(plan, args.upstream) == before, "Contract execution changed sources/native identity")
        report["source_checks"] = before
        report["module_origins"] = loaded_module_origins(args.upstream)
        report["status"] = "PASS_OFFICIAL_NATIVE_CONTRACTS_NO_SKIPS"
    except BaseException:
        report.update(status="FAILED", error=traceback.format_exc())
        raise
    finally:
        write(args.output / "summary.json", report)
    print(report["status"])


if __name__ == "__main__":
    main()
