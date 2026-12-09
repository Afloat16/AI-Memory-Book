"""Complete-payload regression and paired timing for an equivalent packer.

These public questions have already been observed. This is an implementation
equivalence/performance check, not a new held-out quality experiment. The
reference policy, source corpus, query, final budget and ranking parameters
are identical in both arms. No reader or judge is called.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import gzip
import inspect
import json
import math
import os
from pathlib import Path
import random
import statistics
import sys
import time

from memory_book import MemoryBook
from benchmarks.public_memory import (
    canonical, data_fingerprint, digest, file_digest, group_id, load_data,
    locomo_corpus, longmemeval_corpus, runtime_manifest,
)


ROOT = Path(__file__).resolve().parents[1]
FREEZE_SCHEMA = "complete-turn-equivalence-performance-v1"
SOURCE_INPUTS = (
    "benchmarks/__init__.py",
    "benchmarks/evidence_pack_equivalence.py",
    "benchmarks/public_memory.py",
    "benchmarks/public_memory_download.py",
    "benchmarks/public_memory_qa.py",
    "benchmarks/longmemeval_v2.py",
    "benchmarks/public_memory_protocol.json",
    "benchmarks/public_memory_protocol_addendum.json",
    "benchmarks/longmemeval_family_strata.json",
    "benchmarks/memory_candidate_freeze_v2.json",
    "tests/test_evidence_pack.py",
    "tests/test_evidence_pack_review.py",
    "tests/test_evidence_pack_fast.py",
    "tests/test_evidence_pack_equivalence.py",
    "tests/test_public_memory.py",
    "tests/test_public_memory_download.py",
    "tests/test_public_memory_qa.py",
    "tests/test_aml.py",
    "tests/test_longmemeval_v2.py",
    "docs/aml.md",
    "docs/longmemeval-v2.md",
    ".github/workflows/evidence-pack-equivalence.yml",
    "pyproject.toml",
    "setup.py",
)


class PayloadMismatch(ValueError):
    def __init__(self, phase, arm, round_number, order, expected, actual):
        super().__init__(f"{arm} payload differs during {phase} round {round_number}")
        self.details = {"phase": phase, "arm": arm, "round": round_number,
                        "order": order, "expected": expected, "actual": actual,
                        "expected_sha256": digest(canonical(expected)),
                        "actual_sha256": digest(canonical(actual))}


def without_latency(response: dict) -> dict:
    """Only the documented top-level elapsed-time field is non-semantic."""
    return {key: value for key, value in response.items() if key != "latency_ms"}


def snapshot(response: dict) -> dict:
    # Copy immediately, before the other arm runs. A shared mutable response
    # object must not retroactively change the expected reference payload.
    return json.loads(canonical(without_latency(response)))


def paired_query(book, query, options, reference, candidate, repeats, rng):
    if type(repeats) is not int or repeats < 2 or repeats % 2:
        raise ValueError("repeats must be a positive even number of at least two")
    warm = {}
    warm_order = ["reference", "candidate"]
    rng.shuffle(warm_order)
    functions = {"reference": reference, "candidate": candidate}
    for arm in warm_order:
        warm[arm] = snapshot(functions[arm](book, query, **options))
    expected = canonical(warm["reference"])
    if canonical(warm["candidate"]) != expected:
        raise PayloadMismatch("warmup", "candidate", 0, warm_order,
                              warm["reference"], warm["candidate"])
    orders = ["reference", "candidate"] * (repeats // 2)
    rng.shuffle(orders)
    rounds = []
    for round_number, first in enumerate(orders, 1):
        timing = {}
        order = (first, "candidate" if first == "reference" else "reference")
        for arm in order:
            start = time.perf_counter()
            response = functions[arm](book, query, **options)
            timing[arm + "_seconds"] = time.perf_counter() - start
            actual = snapshot(response)
            if canonical(actual) != expected:
                raise PayloadMismatch("timed", arm, round_number, order,
                                      warm["reference"], actual)
        rounds.append({"first": first, **timing})
    return warm, rounds, digest(expected), warm_order


def source_paths(root: Path) -> list[str]:
    """Every possible local Python/native implementation plus run inputs."""
    paths = {path.relative_to(root).as_posix()
             for path in (root / "src/memory_book").rglob("*")
             if path.is_file() and path.suffix in {".py", ".c", ".h"}}
    return sorted(paths | set(SOURCE_INPUTS))


def checked_path(root: Path, name: str) -> Path:
    path = Path(name)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("frozen source paths must stay inside the repository")
    resolved = (root / path).resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise ValueError("frozen source paths must stay inside the repository")
    return resolved


def check_sources(root: Path, expected: dict, *, required=()) -> None:
    if not expected:
        raise ValueError("an empty source freeze is not valid")
    missing = set(required) - expected.keys()
    if missing:
        raise ValueError("source freeze omits required files: " + ", ".join(sorted(missing)))
    for name, checksum in expected.items():
        if file_digest(checked_path(root, name)) != checksum:
            raise ValueError(f"frozen source differs: {name}")


def read_freeze(path: Path) -> dict:
    freeze = json.loads(path.read_text(encoding="utf-8"))
    if freeze["schema"] != FREEZE_SCHEMA:
        raise ValueError("unsupported equivalence/performance freeze")
    if (freeze["segmentation_modes"] != ["adaptive", "turn", "session"]
            or freeze["datasets"] != ["locomo", "longmemeval"]
            or type(freeze["repeats"]) is not int or freeze["repeats"] != 4
            or type(freeze["seed"]) is not int
            or type(freeze["warmup_pairs_per_query"]) is not int
            or freeze["warmup_pairs_per_query"] != 1
            or freeze["payload_excluded_fields"] != ["latency_ms"]):
        raise ValueError("freeze must retain the complete three-mode four-round comparison")
    if canonical(freeze["recall_options"]) != canonical({
            "budget_chars": 2400, "limit": 5, "temporal": "relevance", "coverage": False,
            "use_cache": False, "candidate_limit": 20, "page_prior": 0.25}):
        raise ValueError("freeze changed the v2 recall policy")
    if canonical(freeze["ingestion"]) != canonical({"max_page_chars": 900, "min_page_chars": 400, "cache_size": 0}):
        raise ValueError("freeze changed the ingestion configuration")
    if freeze["backend"] != "python":
        raise ValueError("the frozen comparison requires the Python backend")
    required = [*source_paths(ROOT), freeze["protocol_path"]]
    check_sources(ROOT, freeze["sources"], required=required)
    reference_pin = json.loads((ROOT / "benchmarks/memory_candidate_freeze_v2.json").read_text())
    if freeze["sources"][reference_pin["source_path"]] != reference_pin["source_sha256"]:
        raise ValueError("reference policy no longer matches its original v2 freeze")
    return freeze


def loaded_sources(freeze: dict) -> dict:
    import memory_book
    import benchmarks.public_memory
    loaded = {}
    names = [name for name in sys.modules
             if name == "memory_book" or name.startswith("memory_book.")]
    names += ["benchmarks", "benchmarks.public_memory", __name__]
    for name in sorted(set(names)):
        module = sys.modules[name]
        path = Path(module.__file__).resolve()
        relative = (Path("benchmarks/evidence_pack_equivalence.py") if name == __name__
                    else Path(*name.split(".")).with_suffix(".py"))
        if name in ("memory_book", "benchmarks"):
            relative = Path(name) / "__init__.py"
        if name == "memory_book" or name.startswith("memory_book."):
            relative = Path("src") / relative
        if path != ROOT / relative:
            raise ValueError(f"runtime imported a different source file: {name}")
        checksum = file_digest(path)
        if checksum != freeze["sources"].get(relative.as_posix()):
            raise ValueError(f"loaded module is not covered by frozen source hashes: {name}")
        loaded[name] = {"path": relative.as_posix(), "sha256": checksum}
    return loaded


def write_json(path: Path, value: dict) -> None:
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=2, ensure_ascii=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def timing_summary(records: list[dict]) -> dict:
    if not records:
        raise ValueError("cannot summarize an empty comparison")
    result = {}
    for arm in ("reference", "candidate"):
        samples = [row[arm + "_seconds"] for record in records for row in record["rounds"]]
        per_query = [statistics.median(row[arm + "_seconds"] for row in record["rounds"])
                     for record in records]
        ordered = sorted(samples)
        if not samples or any(not math.isfinite(value) or value <= 0 for value in samples):
            raise ValueError("timing samples must be finite positive elapsed seconds")
        result[arm] = {
            "timed_calls": len(samples),
            "mean_seconds": statistics.mean(samples),
            "median_seconds": statistics.median(samples),
            "p95_seconds": ordered[math.ceil(len(ordered) * 0.95) - 1],
            "mean_of_query_medians_seconds": statistics.mean(per_query),
        }
    result["candidate_over_reference_mean"] = (
        result["candidate"]["mean_seconds"] / result["reference"]["mean_seconds"])
    paired_ratios = [statistics.median(row["candidate_seconds"] for row in record["rounds"])
                     / statistics.median(row["reference_seconds"] for row in record["rounds"])
                     for record in records]
    result["median_of_paired_query_ratios"] = statistics.median(paired_ratios)
    result["note"] = "Warmed file-backed connection; repeated calls are not independent quality samples."
    return result


def frozen_order(pin: dict) -> tuple[list[tuple[str, str]], list[str]]:
    groups, ids = [], []
    for split in ("development", "test"):
        partition = pin["splits"][split]
        part_ids, part_groups = partition["case_ids"], partition["group_ids"]
        if (len(part_ids) != partition["queries"] or len(part_groups) != partition["groups"]
                or digest(canonical(part_ids)) != partition["case_ids_sha256"]):
            raise ValueError("frozen split denominator does not match its ordered IDs")
        groups.extend((split, gid) for gid in part_groups)
        ids.extend(part_ids)
    group_ids = [gid for _, gid in groups]
    if (len(ids) != pin["queries"] or len(ids) != len(set(ids))
            or len(groups) != pin["groups"] or len(groups) != len(set(group_ids))):
        raise ValueError("frozen case/group IDs are incomplete or not unique")
    return groups, ids


def verify_traces(directory: Path, expected_ids: list[str], repeats: int) -> list[dict]:
    """Read back the persisted evidence before publishing a completion receipt."""
    with (directory / "per-query.jsonl").open("rb") as stream:
        records = [json.loads(line) for line in stream]
    if [record["case_id"] for record in records] != expected_ids:
        raise ValueError("persisted timing trace does not contain every frozen case in order")
    count = 0
    with gzip.open(directory / "payloads.jsonl.gz", "rb") as stream:
        for index, line in enumerate(stream):
            if index >= len(expected_ids):
                raise ValueError("persisted payload trace contains extra cases")
            data = json.loads(line)
            record = records[index]
            if (data["case_id"] != expected_ids[index]
                    or canonical(data["reference"]) != canonical(data["candidate"])
                    or digest(canonical(data["reference"])) != record["payload_sha256"]
                    or record.get("equal") is not True
                    or record.get("fast_implementation_eligible") is not True
                    or record["context_chars"] != len(data["reference"]["context"])):
                raise ValueError("persisted payload trace changed or differs between arms")
            first = [row["first"] for row in record["rounds"]]
            if (len(first) != repeats or first.count("reference") != repeats // 2
                    or first.count("candidate") != repeats // 2
                    or sorted(record["warmup_order"]) != ["candidate", "reference"]):
                raise ValueError("persisted paired timing order is not balanced")
            count += 1
        if count != len(expected_ids):
            raise ValueError("persisted payload trace is incomplete")
    return records


def _run(args) -> dict:
    args._phase = "source_freeze"
    freeze = read_freeze(args.freeze)
    if args.segmentation not in freeze["segmentation_modes"]:
        raise ValueError("segmentation is not part of the frozen comparison")
    if args.dataset not in freeze["datasets"]:
        raise ValueError("dataset is not part of the frozen comparison")
    if args.repeats != freeze["repeats"] or args.seed != freeze["seed"]:
        raise ValueError("timing protocol differs from the frozen configuration")
    if os.environ.get("PYTHONHASHSEED") != freeze["python_hash_seed"]:
        raise ValueError("PYTHONHASHSEED differs from the frozen configuration")
    protocol_path = checked_path(ROOT, freeze["protocol_path"])
    protocol = json.loads(protocol_path.read_text())
    pin = protocol["datasets"][args.dataset]
    ordered_groups, expected_ids = frozen_order(pin)
    denominator = {"cases": len(expected_ids), "groups": len(ordered_groups),
                   "case_ids_sha256": digest(canonical(expected_ids)),
                   "group_ids_sha256": digest(canonical([gid for _, gid in ordered_groups])),
                   "original_data_sha256": pin["sha256"], "original_data_bytes": pin["bytes"]}
    if denominator != freeze["dataset_denominators"][args.dataset]:
        raise ValueError("dataset denominator differs from the frozen comparison")
    if data_fingerprint(args.input) != (pin["sha256"], pin["bytes"]):
        raise ValueError("input does not match the pinned original dataset bytes")
    if args.output.exists():
        raise FileExistsError("refusing to replace an earlier comparison")
    args.output.mkdir(parents=True)
    args._output_owned = True
    args._phase = "runtime_binding"
    from memory_book import evidence_pack, evidence_pack_fast
    loaded = loaded_sources(freeze)
    reference, candidate = evidence_pack.recall, evidence_pack_fast.recall
    if (Path(inspect.getfile(reference)).resolve() != ROOT / "src/memory_book/evidence_pack.py"
            or Path(inspect.getfile(candidate)).resolve() != ROOT / "src/memory_book/evidence_pack_fast.py"):
        raise ValueError("recall function does not come from its frozen module")
    config = {
        "segmentation": args.segmentation,
        "repeats": args.repeats, "seed": args.seed,
        "warmup_pairs_per_query": 1,
        "timing_order": "balanced and seeded randomized within each query",
        "recall_options": freeze["recall_options"],
        **freeze["ingestion"], "backend": "python",
        "pythonhashseed": os.environ.get("PYTHONHASHSEED"),
    }
    runtime = runtime_manifest()
    if runtime["backend"] != "python":
        raise ValueError("the frozen timing comparison requires the Python backend")
    meta = {
        "dataset": args.dataset, "config": config, "runtime": runtime,
        "freeze_sha256": file_digest(args.freeze),
        "protocol_sha256": file_digest(protocol_path),
        "original_data_sha256": pin["sha256"],
        "original_data_bytes": pin["bytes"],
        "data_storage_sha256": file_digest(args.input),
        "expected_case_ids_sha256": digest(canonical(expected_ids)),
        "loaded_source_modules": loaded,
        "candidate_implementation": evidence_pack_fast.IMPLEMENTATION_ID,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "purpose": "equivalence/performance regression on previously observed public questions",
        "new_heldout_quality_evaluation": False, "model_calls": 0,
    }
    write_json(args.output / "metadata.json", meta)
    rows = load_data(args.input)
    args._phase = "dataset_index"
    by_id = {group_id(args.dataset, row): row for row in rows}
    if len(by_id) != len(rows):
        raise ValueError("duplicate dataset groups")
    if set(by_id) != {gid for _, gid in ordered_groups}:
        raise ValueError("dataset group membership differs from the complete frozen protocol")
    rng = random.Random(args.seed)
    records, groups = [], []
    with (args.output / "payloads.jsonl.gz").open("wb") as raw:
        with gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as payloads:
            with (args.output / "per-query.jsonl").open("wb") as output:
                for split in ("development", "test"):
                    for gid in pin["splits"][split]["group_ids"]:
                        args._group_id, args._case_id = gid, None
                        args._phase = "corpus_and_ingestion"
                        corpus = (locomo_corpus if args.dataset == "locomo" else longmemeval_corpus)(by_id[gid])
                        database = args.output / "databases" / (digest(gid.encode())[:24] + ".db")
                        started = time.perf_counter()
                        try:
                            with MemoryBook(database, segmentation=args.segmentation,
                                            max_page_chars=900, min_page_chars=400,
                                            cache_size=0) as book:
                                for session in corpus.sessions:
                                    book.ingest(session)
                                ingestion = time.perf_counter() - started
                                groups.append({"id": gid, "queries": len(corpus.queries),
                                               "ingestion_seconds": ingestion})
                                for query in corpus.queries:
                                    args._phase, args._case_id = "query_identity", query.id
                                    if (len(records) >= len(expected_ids)
                                            or query.id != expected_ids[len(records)]):
                                        raise ValueError("corpus query order differs from frozen case IDs")
                                    args._phase = "paired_query"
                                    if not evidence_pack_fast._ordinary_runtime(book):
                                        raise ValueError("candidate would delegate to reference instead of testing its fast implementation")
                                    options = {**freeze["recall_options"], "project": corpus.id}
                                    try:
                                        warm, rounds, checksum, warm_order = paired_query(
                                            book, query.text, options, reference, candidate,
                                            args.repeats, rng)
                                    except PayloadMismatch as exc:
                                        mismatch = canonical({"case_id": query.id, "group_id": gid,
                                                              **exc.details})
                                        (args.output / "mismatch.json.gz").write_bytes(gzip.compress(mismatch, mtime=0))
                                        raise
                                    args._phase = "budget_and_trace"
                                    if not evidence_pack_fast._ordinary_runtime(book):
                                        raise ValueError("candidate runtime changed during the paired calls")
                                    if len(warm["reference"]["context"]) > options["budget_chars"]:
                                        raise ValueError("reference exceeds its final character budget")
                                    if len(warm["reference"]["results"]) > options["limit"]:
                                        raise ValueError("reference exceeds its final returned-page limit")
                                    record = {"case_id": query.id, "group_id": gid, "split": split,
                                              "category": query.category,
                                              "payload_sha256": checksum, "equal": True,
                                              "fast_implementation_eligible": True,
                                              "context_chars": len(warm["reference"]["context"]),
                                              "packing": warm["reference"].get("packing"),
                                              "warmup_order": warm_order,
                                              "rounds": rounds}
                                    payloads.write(canonical({"case_id": query.id, **warm}) + b"\n")
                                    output.write(canonical(record) + b"\n")
                                    output.flush()
                                    records.append(record)
                        finally:
                            for suffix in ("", "-wal", "-shm"):
                                Path(str(database) + suffix).unlink(missing_ok=True)
                        print(json.dumps({"finished_group": gid, "complete_cases": len(records)}), flush=True)
    args._phase = "completion_and_source_recheck"
    if [record["case_id"] for record in records] != expected_ids:
        raise ValueError("comparison did not finish every frozen case in order")
    check_sources(ROOT, freeze["sources"], required=[*source_paths(ROOT), freeze["protocol_path"]])
    loaded_sources(freeze)
    records = verify_traces(args.output, expected_ids, args.repeats)
    summary = {
        "complete": True, "dataset": args.dataset, "config": config,
        "cases": len(records), "equal_payload_cases": len(records),
        "case_ids_sha256": digest(canonical(expected_ids)),
        "per_query_sha256": file_digest(args.output / "per-query.jsonl"),
        "payloads_gzip_sha256": file_digest(args.output / "payloads.jsonl.gz"),
        "timing": timing_summary(records), "groups": groups,
        "by_split": {split: timing_summary([r for r in records if r["split"] == split])
                     for split in ("development", "test")},
        "new_heldout_quality_evaluation": False, "model_calls": 0,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
    write_json(args.output / "summary.json", summary)
    print(json.dumps({"complete": True, "cases": len(records), "timing": summary["timing"]}))
    return summary


def run(args) -> dict:
    args._output_owned = False
    try:
        return _run(args)
    except BaseException as exc:
        if args._output_owned:
            trace = args.output / "per-query.jsonl"
            complete_records = 0
            if trace.exists():
                with trace.open("rb") as stream:
                    for line in stream:
                        try:
                            json.loads(line)
                            complete_records += 1
                        except (ValueError, UnicodeError):
                            break
            failure = {"complete": False, "phase": getattr(args, "_phase", "unknown"),
                       "case_id": getattr(args, "_case_id", None),
                       "group_id": getattr(args, "_group_id", None),
                       "completed_cases": complete_records,
                       "error_type": type(exc).__name__, "error": str(exc)}
            if (args.output / "mismatch.json.gz").exists():
                failure["mismatch_sha256"] = file_digest(args.output / "mismatch.json.gz")
            try:
                write_json(args.output / "failure.json", failure)
            except Exception as receipt_error:
                print(json.dumps({"failure_receipt_error": str(receipt_error),
                                  "original_failure": failure}), file=sys.stderr, flush=True)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, choices=("locomo", "longmemeval"))
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--segmentation", choices=("adaptive", "turn", "session"), required=True)
    parser.add_argument("--freeze", type=Path, default=ROOT / "benchmarks/memory_fast_freeze_20261209.json")
    parser.add_argument("--repeats", type=int, default=4)
    parser.add_argument("--seed", type=int, default=20261209)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
