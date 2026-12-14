"""Frozen paired synthetic measurements for batched guard normalization.

The complete allocation/guard call is timed after source-index construction.
Both arms get identical normalizer state; all request-local batching work is
inside the call. Real SQLite connection counts are measured separately with
no mock instrumentation in timed calls. No benchmark answers are loaded.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
from importlib.machinery import ExtensionFileLoader
import json
import math
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
import time
from unittest.mock import patch

from memory_bench.memory import ai_memory_book_sections_guard_core as frozen
from memory_bench.memory import ai_memory_book_sections_optimized_core as shared
from memory_book.token_budget import TokenCounter
from memory_book import _text_backend
from benchmarks import amb_sections_batched_core as batched
from benchmarks import amb_sections_optimized_benchmark as fixtures

ROOT = Path(__file__).resolve().parents[1]
MODES = ("cold-normalizer", "warm-normalizer")
QUERIES = ("What records can an auditor inspect?", "Define Register and 12.5% inspection adjustment")
SOURCES = ((16, 384), (128, 4096), (512, 4096))
MODULE_SOURCES = {
    "frozen": (frozen, "benchmarks/amb_sections_guarded_core.py"),
    "shared": (shared, "benchmarks/amb_sections_optimized_core.py"),
    "batched": (batched, "benchmarks/amb_sections_batched_core.py"),
    "v2": (frozen.previous, "benchmarks/amb_sections_v2_provider.py"),
    "sections": (frozen.previous.baseline, "benchmarks/amb_sections_provider.py"),
    "fixtures": (fixtures, "benchmarks/amb_sections_optimized_benchmark.py"),
    "token_budget": (sys.modules[TokenCounter.__module__], "src/memory_book/token_budget.py"),
    "text_backend": (_text_backend, "src/memory_book/_text_backend.py"),
}


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def git(*arguments):
    return subprocess.check_output(["git", "-C", str(ROOT), *arguments], stderr=subprocess.PIPE)


def write_json(path, value, *, exclusive=False):
    with path.open("x" if exclusive else "w", encoding="utf8") as output:
        json.dump(value, output, ensure_ascii=False, indent=2)
        output.write("\n")
        output.flush()
        os.fsync(output.fileno())


def identities(plan):
    files = {}
    for relative, expected in plan["source_hashes"].items():
        path = ROOT / relative
        actual = path.read_bytes()
        if sha256(actual) != expected:
            raise RuntimeError("Source hash mismatch: " + relative)
        if git("show", "HEAD:" + relative) != actual:
            raise RuntimeError("Source is not the committed freeze: " + relative)
        files[relative] = {"bytes": len(actual), "sha256": expected}
    modules = {}
    for name, (module, canonical) in MODULE_SOURCES.items():
        path = Path(module.__file__).resolve()
        data = path.read_bytes()
        if sha256(data) != plan["source_hashes"][canonical]:
            raise RuntimeError("Loaded module differs from canonical source: " + name)
        modules[name] = {"path": str(path), "bytes": len(data), "sha256": sha256(data)}
    runtime = fixtures.environment()
    if runtime["text_backend"] != "native" or runtime["native_extension"] is None:
        raise RuntimeError("The actual native backend is required")
    core_root = ROOT / "src/memory_book"
    if (Path(runtime["memory_book_module"]).resolve() != core_root / "__init__.py" or
            not Path(runtime["native_extension"]["path"]).resolve().is_relative_to(core_root) or
            not isinstance(_text_backend.NATIVE.__spec__.loader, ExtensionFileLoader)):
        raise RuntimeError("Native/core modules must belong to this current source checkout")
    if runtime["tiktoken"] != plan["runtime"]["tiktoken"]:
        raise RuntimeError("Tokenizer version differs from the frozen plan")
    return {"head": git("rev-parse", "HEAD").decode().strip(), "source_files": files,
            "loaded_modules": modules, "runtime": runtime}


def encoding_identity(counter):
    encoding = counter.encoding
    digest = hashlib.sha256()
    for token, rank in sorted(encoding._mergeable_ranks.items()):
        digest.update(len(token).to_bytes(4, "big"))
        digest.update(token)
        digest.update(rank.to_bytes(4, "big"))
    return {"name": encoding.name, "mergeable_token_count": len(encoding._mergeable_ranks),
            "mergeable_ranks_sha256": digest.hexdigest(),
            "pattern_sha256": sha256(encoding._pat_str.encode()),
            "special_tokens": encoding._special_tokens}


def reset_normalizer(porter, mode, warm_cache):
    porter.cache.clear()
    if mode == "warm-normalizer":
        porter.cache.update(warm_cache)


def timing_summary(values):
    ordered = sorted(values)
    return {"samples": len(values), "p50_ms": statistics.median(values) / 1e6,
            "p95_ms": ordered[math.ceil(.95 * len(ordered)) - 1] / 1e6,
            "min_ms": ordered[0] / 1e6, "max_ms": ordered[-1] / 1e6}


def run(plan, destination):
    before = identities(plan)
    write_json(destination / "identity-before.json", before, exclusive=True)
    start = time.perf_counter_ns()
    counter = TokenCounter("cl100k_base")
    initialization_ms = (time.perf_counter_ns() - start) / 1e6
    encoding = encoding_identity(counter)
    if encoding != plan["runtime"]["encoding"]:
        raise RuntimeError("Tokenizer contents differ from the frozen plan")
    if counter._memo is not None:
        raise RuntimeError("The synthetic calls must not use a token-count memo")
    implementations = {"shared": shared.windows, "batched": batched.windows}
    porter = frozen.previous.baseline.PORTER
    database = frozen.previous.baseline.sqlite3
    groups, total_calls = [], 0
    with (destination / "raw-calls.jsonl").open("x", encoding="utf8") as journal:
        for sections, budget in SOURCES:
            text = fixtures.source(sections)
            porter.cache.clear()
            start = time.perf_counter_ns()
            index = frozen.previous._index(text, counter)
            index_ms = (time.perf_counter_ns() - start) / 1e6
            for query_index, question in enumerate(QUERIES):
                expected = frozen.windows(text, index, question, 5, budget, counter)
                for implementation in implementations.values():
                    if implementation(text, index, question, 5, budget, counter) != expected:
                        raise RuntimeError("Synthetic preflight full-receipt mismatch")
                warm_cache = porter.cache.copy()
                receipt_digest = fixtures.digest(expected)
                for mode in MODES:
                    group_id = f"{sections}/Q{query_index + 1}/{mode}"
                    values = {name: [] for name in implementations}
                    round_values = []
                    connection_counts = {}
                    # Diagnostic calls are deliberately outside all timing.
                    real_connect = database.connect
                    for name, implementation in implementations.items():
                        reset_normalizer(porter, mode, warm_cache)
                        with patch.object(database, "connect", wraps=real_connect) as connect:
                            output = implementation(text, index, question, 5, budget, counter)
                        if output != expected:
                            raise RuntimeError("Instrumented full-receipt mismatch")
                        connection_counts[name] = connect.call_count
                    for round_number in range(plan["rounds"]):
                        order = ("shared", "batched") if round_number % 2 == 0 else ("batched", "shared")
                        paired = {name: [] for name in implementations}
                        for repetition in range(plan["repetitions_per_round_per_arm"]):
                            for name in order:
                                reset_normalizer(porter, mode, warm_cache)
                                cpu_start = time.process_time_ns()
                                start = time.perf_counter_ns()
                                output = implementations[name](text, index, question, 5, budget, counter)
                                elapsed_ns = time.perf_counter_ns() - start
                                cpu_ns = time.process_time_ns() - cpu_start
                                if output != expected:
                                    write_json(destination / "mismatch.json", {
                                        "group": group_id, "round": round_number, "repetition": repetition,
                                        "implementation": name, "expected": expected, "actual": output}, exclusive=True)
                                    raise RuntimeError("Timed synthetic full-receipt mismatch")
                                record = {"group": group_id, "round": round_number, "repetition": repetition,
                                          "order": list(order), "implementation": name, "elapsed_ns": elapsed_ns,
                                          "process_cpu_ns": cpu_ns, "complete_receipt_sha256": receipt_digest}
                                journal.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
                                journal.flush()
                                total_calls += 1
                                values[name].append(elapsed_ns)
                                paired[name].append(elapsed_ns)
                        os.fsync(journal.fileno())
                        round_values.append({"round": round_number, "order": list(order),
                                             "shared_p50_ns": statistics.median(paired["shared"]),
                                             "batched_p50_ns": statistics.median(paired["batched"]),
                                             "batched_to_shared_p50_ratio": statistics.median(paired["batched"]) /
                                                 statistics.median(paired["shared"])})
                        write_json(destination / "checkpoint.json", {
                            "status": "RUNNING", "group": group_id, "completed_round": round_number,
                            "completed_timed_calls": total_calls, "updated_utc": utc_now()})
                    summaries = {name: timing_summary(value) for name, value in values.items()}
                    groups.append({"group": group_id, "sections": sections, "question": question, "mode": mode,
                                   "source_sha256": sha256(text.encode()), "source_characters": len(text),
                                   "source_tokens": len(index[0]) - 1, "source_blocks": len(index[1]),
                                   "source_index_build_ms": index_ms, "k": 5, "budget_tokens": budget,
                                   "complete_receipt_sha256": receipt_digest, "exact_receipts": True,
                                   "sqlite_connections_untimed": connection_counts, "timings": summaries,
                                   "batched_to_shared_p50_ratio": summaries["batched"]["p50_ms"] / summaries["shared"]["p50_ms"],
                                   "batched_to_shared_p95_ratio": summaries["batched"]["p95_ms"] / summaries["shared"]["p95_ms"],
                                   "paired_rounds": round_values})
    if len(groups) != plan["groups"] or total_calls != plan["total_timed_calls"]:
        raise RuntimeError("Incomplete synthetic workload")
    after = identities(plan)
    if before != after or encoding_identity(counter) != encoding:
        raise RuntimeError("Source/runtime/tokenizer identity changed during execution")
    write_json(destination / "identity-after.json", after, exclusive=True)
    result = {"schema": plan["schema"], "status": "PASS_COMPLETE_SYNTHETIC_PARITY",
              "source_head": before["head"], "groups": groups, "total_timed_calls": total_calls,
              "rounds": plan["rounds"], "repetitions_per_round_per_arm": plan["repetitions_per_round_per_arm"],
              "tokenizer_initialization_ms": initialization_ms, "encoding": encoding,
              "runtime": before["runtime"], "timed_boundary": plan["timed_boundary"], "excluded": plan["excluded"],
              "cache_protocol": {"cold-normalizer": "Porter dictionary cleared outside every timed call",
                                 "warm-normalizer": "Same saved dictionary restored outside every timed call",
                                 "query_answer_result_cache": "none", "token_count_memo": "none",
                                 "operating_system_cache": "not cleared"},
              "diagnostics": {"sqlite_connections": "Separate untimed real calls; wrappers absent during timing",
                              "process_cpu_ns": "Diagnostic process CPU interval includes the adjacent clock calls"},
              "raw_calls_sha256": sha256((destination / "raw-calls.jsonl").read_bytes()),
              "quality_claim": "Exact synthetic spans and complete guard receipts only",
              "not_established": ["Historical 776-query equivalence", "new quality score", "end-to-end latency", "leaderboard rank"]}
    write_json(destination / "results.json", result, exclusive=True)
    write_json(destination / "checkpoint.json", {"status": "COMPLETE", "completed_timed_calls": total_calls,
                                                "updated_utc": utc_now()})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    plan_path = args.plan.resolve()
    plan_bytes = plan_path.read_bytes()
    plan = json.loads(plan_bytes)
    relative = plan_path.relative_to(ROOT).as_posix()
    if plan.get("status") != "frozen" or plan.get("execution_authorized") is not True:
        parser.error("freeze and authorize the complete plan before execution")
    if git("show", "HEAD:" + relative) != plan_bytes:
        parser.error("the plan must match the committed freeze")
    if (plan["rounds"] != 12 or plan["repetitions_per_round_per_arm"] != 5 or
            plan["groups"] != 12 or plan["total_timed_calls"] != 1440 or
            plan["cache_modes"] != list(MODES) or plan["fixtures"]["queries"] != list(QUERIES) or
            plan["fixtures"]["sections"] != [section for section, _ in SOURCES] or
            plan["fixtures"]["k"] != 5 or
            plan["fixtures"]["budgets_by_sections"] != {str(section): budget for section, budget in SOURCES}):
        parser.error("the fixed complete workload cannot be changed at execution")
    destination = args.output.resolve()
    if destination != (ROOT / plan["output_directory"]).resolve():
        parser.error("use the one output directory fixed in the plan")
    if destination.exists():
        parser.error("output already exists; preserve the prior attempt")
    disk = shutil.disk_usage(ROOT)
    if disk.free < plan["minimum_free_bytes"]:
        parser.error("insufficient free disk space for the frozen run")
    destination.mkdir(parents=True, exist_ok=False)
    write_json(destination / "plan.json", plan, exclusive=True)
    receipt = {"schema": "amb-batched-anchor-execution-v1", "started_utc": utc_now(),
               "plan_sha256": sha256(plan_bytes), "head": git("rev-parse", "HEAD").decode().strip(),
               "disk_free_before": disk.free, "status": "RUNNING", "argv": sys.argv}
    write_json(destination / "execution.json", receipt, exclusive=True)
    try:
        result = run(plan, destination)
        receipt.update(status="PASS", completed_timed_calls=result["total_timed_calls"],
                       results_sha256=sha256((destination / "results.json").read_bytes()))
    except BaseException as exc:
        receipt.update(status="FAILED", exception_type=type(exc).__name__, message=str(exc))
        raise
    finally:
        receipt.update(finished_utc=utc_now(), disk_free_after=shutil.disk_usage(ROOT).free)
        write_json(destination / "execution.json", receipt)
    print(json.dumps({"status": result["status"], "groups": len(result["groups"]),
                      "timed_calls": result["total_timed_calls"], "output": str(destination)}))


if __name__ == "__main__":
    main()
