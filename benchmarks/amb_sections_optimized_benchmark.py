"""Paired synthetic timings and exact receipts for shared guarded rankings.

This measures the window/guard function with an already constructed source
index.  It does not measure provider ingestion, routing, disk access, an LLM,
or an official benchmark.  The sources are deterministic authored fixtures.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import sqlite3
import statistics
import sys
import time

from memory_bench.memory import ai_memory_book_sections_guard_core as frozen
from benchmarks import amb_sections_optimized_core as optimized
from memory_book.token_budget import TokenCounter


def source(section_count):
    """No benchmark material or random state enters the workload."""
    paragraphs = ["Juniper Observatory operations charter.\n"]
    for index in range(section_count):
        heading = ("Archive Retention", "Inspection Rights", "Equipment Rotation", "Ordinary Operations")[index % 4]
        paragraphs.append(
            f"Section {index % 90 + 1}.1 {heading}.\n"
            f'The "Register {index}" means the original dated ledger for station {index}. '
            "During ordinary operations the custodian retains signed observations for twelve moons. "
            "An independent auditor may inspect those records and copy the original inspection notes. "
            "A keeper rotates instruments after routine calibration and records the change. "
            f"The permitted inspection adjustment is {index % 17 + 1}.5% of its initial quantity.\n"
        )
    return "\n".join(paragraphs)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


def summary(values):
    ordered = sorted(values)
    return {"samples": len(values), "p50_ms": statistics.median(values),
            "p95_ms": ordered[math.ceil(.95 * len(ordered)) - 1],
            "min_ms": ordered[0], "max_ms": ordered[-1]}


def environment():
    import memory_book
    from memory_book import _text_backend
    import tiktoken

    cpu_model = platform.processor() or None
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            key, separator, value = line.partition(":")
            if separator and key.strip() == "model name":
                cpu_model = value.strip()
                break
    except OSError:
        pass
    native = getattr(_text_backend, "NATIVE", None)
    native_file = getattr(native, "__file__", None)
    native_record = None
    if native_file is not None and Path(native_file).is_file():
        native_record = {"path": str(native_file),
                         "sha256": hashlib.sha256(Path(native_file).read_bytes()).hexdigest()}
    return {"python": sys.version, "platform": platform.platform(), "machine": platform.machine(),
            "cpu_model": cpu_model, "logical_cpus": os.cpu_count(), "sqlite": sqlite3.sqlite_version,
            "tiktoken": tiktoken.__version__, "memory_book_version": memory_book.__version__,
            "memory_book_module": memory_book.__file__, "text_backend": _text_backend.BACKEND_NAME,
            "native_extension": native_record}


def run(rounds, repetitions):
    initialization = time.perf_counter_ns()
    counter = TokenCounter("cl100k_base")
    initialization_ms = (time.perf_counter_ns() - initialization) / 1e6
    results, raw = [], []
    implementations = {"frozen": frozen.windows, "shared": optimized.windows}
    porter = frozen.previous.baseline.PORTER
    for sections, budget in ((16, 384), (128, 4096), (512, 4096)):
        text = source(sections)
        porter.cache.clear()
        start = time.perf_counter_ns()
        index = frozen.previous._index(text, counter)
        index_ms = (time.perf_counter_ns() - start) / 1e6
        for question in ("What records can an auditor inspect?", "Define Register and 12.5% inspection adjustment"):
            expected = frozen.windows(text, index, question, 5, budget, counter)
            actual = optimized.windows(text, index, question, 5, budget, counter)
            if expected != actual:
                raise RuntimeError("Synthetic preflight span/receipt mismatch")
            # Warm state is exactly the same before both arms.  Cold clears
            # the Porter normalization dictionary only, not OS/SQLite caches.
            warm_cache = porter.cache.copy()
            identity = {"sections": sections, "source_sha256": hashlib.sha256(text.encode()).hexdigest(),
                        "source_characters": len(text), "source_tokens": len(index[0]) - 1,
                        "source_blocks": len(index[1]), "question": question, "k": 5, "budget_tokens": budget}
            for mode in ("cold-normalizer", "warm-normalizer"):
                values = {name: [] for name in implementations}
                for round_number in range(rounds):
                    order = ("frozen", "shared") if round_number % 2 == 0 else ("shared", "frozen")
                    for repetition in range(repetitions):
                        for name in order:
                            porter.cache.clear()
                            if mode == "warm-normalizer":
                                porter.cache.update(warm_cache)
                            started = time.perf_counter_ns()
                            output = implementations[name](text, index, question, 5, budget, counter)
                            milliseconds = (time.perf_counter_ns() - started) / 1e6
                            if output != expected:
                                raise RuntimeError("Timed synthetic span/receipt mismatch")
                            values[name].append(milliseconds)
                            raw.append({"sections": sections, "question": question, "mode": mode,
                                        "round": round_number, "repetition": repetition,
                                        "order": list(order), "implementation": name, "ms": milliseconds})
                summaries = {name: summary(timings) for name, timings in values.items()}
                results.append({**identity, "mode": mode, "source_index_build_ms": index_ms,
                                "complete_receipt_sha256": digest(expected), "exact_receipts": True,
                                "timings": summaries,
                                "shared_to_frozen_p50_ratio": summaries["shared"]["p50_ms"] / summaries["frozen"]["p50_ms"],
                                "shared_to_frozen_p95_ratio": summaries["shared"]["p95_ms"] / summaries["frozen"]["p95_ms"]})
    return {"schema": "amb-shared-ranking-synthetic-v1", "quality_claim": "exact frozen synthetic spans/receipts only",
            "timed_boundary": "prepared source index -> both allocations and complete occurrence guard",
            "excluded": ["source index construction (reported separately)", "ingestion", "routing", "provider source reads",
                         "official benchmark execution", "LLM inference", "end-to-end task latency"],
            "cache_protocol": {"cold-normalizer": "Porter dictionary cleared outside each timed call",
                               "warm-normalizer": "identical saved Porter dictionary restored outside each timed call",
                               "result_cache": "none", "operating_system_cache": "not cleared"},
            "rounds": rounds, "repetitions_per_round_per_arm": repetitions,
            "tokenizer_initialization_ms": initialization_ms,
            "environment": environment(),
            "source_files": {name: {"path": module.__file__,
                                    "sha256": hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()}
                             for name, module in (("frozen_guard", frozen), ("shared_guard", optimized),
                                                  ("v2", frozen.previous), ("sections", frozen.previous.baseline))},
            "groups": results, "raw_calls": raw}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--rounds", type=int, default=6)
    parser.add_argument("--repetitions", type=int, default=3)
    args = parser.parse_args()
    if args.rounds < 2 or args.rounds % 2 or args.repetitions < 1:
        parser.error("use an even number of at least two rounds and positive repetitions")
    if args.output.exists():
        parser.error("output already exists; preserve prior attempts")
    result = run(args.rounds, args.repetitions)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf8") as output:
        json.dump(result, output, ensure_ascii=False, indent=2)
        output.write("\n")
    print(json.dumps({"output": str(args.output), "groups": len(result["groups"]),
                      "timed_calls": len(result["raw_calls"]), "all_exact": True,
                      "shared_faster_p50_groups": sum(group["shared_to_frozen_p50_ratio"] < 1 for group in result["groups"])}))


if __name__ == "__main__":
    main()
