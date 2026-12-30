"""Paired, offline archive measurements. Run from either checkout with Python 3.10+."""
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
import subprocess
import sys
import tempfile
from time import perf_counter_ns


MODES = ("adaptive", "session", "turn")
METRICS = ("write_ms", "replay_ms", "uncached_current_ms", "uncached_other_ms", "hit_ms")
BASE = "b40e9eddd0aa26a47f9867ae5b6732e7da734ef9"


def corpus(n):
    for i in range(n):
        yield dict(
            project="outside" if i % 9 == 0 else "ops", session_id=f"run-{i}",
            task_id=f"region-{i % 7}" if i % 4 == 0 else "network", title=f"Rollout {i}",
            created_at=f"2026-02-02T{(i // 3600) % 24:02}:{i // 60 % 60:02}:{i % 60:02}Z",
            messages=[
                dict(role="user", content=f"Check project Falcon deployment in cluster {i % 11}."),
                dict(role="assistant", content=f"Falcon deployment latency probe {i} recorded {i+30} ms. "
                     "Review the retry policy before another deployment. 缓存刷新后核查原始记录。"),
                dict(role="user", content=f"Update receipt Ticket{i:05} for the project."),
                dict(role="assistant", content=(f"retry_limit={i % 10}" if i % 5 == 0
                     else f"Observe connection pool {i} during the maintenance window.")),
                dict(role="user", content="What about the archive?"),
                dict(role="assistant", content=f"Keep the ledger at vault/path/{i}. Load the signed receipt."),
            ])


def measure(backend, mode, n, arm):
    from memory_book import MemoryBook
    from memory_book._text_backend import BACKEND_NAME

    if BACKEND_NAME != backend:
        raise RuntimeError("wrong text backend")
    sessions = list(corpus(n))
    digest = hashlib.sha256()
    metrics = {key: [] for key in METRICS}

    def capture(value):
        digest.update(json.dumps(value, sort_keys=True, separators=(",", ":")).encode())
        digest.update(b"\n")

    def timed(key, call):
        start = perf_counter_ns()
        result = call()
        metrics[key].append((perf_counter_ns() - start) / 1e6)
        return result

    prompts = [
        "What is the current deployment latency for project Falcon?",
        "current retry_limit", "What is the latest connection pool?",
        "当前缓存刷新记录", "current Falcon probe latency",
        "latest maintenance window", "latest signed receipt",
        "current missingtermxyz", "最新部署策略",
        "deployment latency", "retry_limit", "Falcon cluster",
        "缓存刷新", "connection pool", "maintenance window",
        "Ticket00011", "ledger vault", "missingtermxyz",
    ]
    with tempfile.TemporaryDirectory() as folder:
        with MemoryBook(Path(folder) / "data.db", segmentation=mode) as book:
            def write():
                if arm == "atomic":
                    return book.ingest_many(sessions)
                return [book.ingest(row) for row in sessions]

            first = timed("write_ms", write)
            second = timed("replay_ms", write)
            if any(r["skipped"] for r in first) or not all(r["skipped"] for r in second):
                raise AssertionError("unexpected ingest or replay")
            capture([first, second, book.export()])
            capture([list(row) for row in book.db.execute(
                "SELECT id,title,summary FROM chapters ORDER BY id")])
            capture([list(row) for row in book.db.execute(
                "SELECT rid,id,source_refs,content FROM pages ORDER BY rid")])
            for i, q in enumerate(prompts):
                response = timed("uncached_current_ms" if i < 9 else "uncached_other_ms",
                                 lambda: book.recall(q, project="ops", use_cache=False))
                if response["cache_hit"] or len(response["context"]) > 2400:
                    raise AssertionError("unexpected cache hit or budget violation")
                response.pop("latency_ms")
                capture(response)
                for hit in response["results"]:
                    original = book.read(hit["id"], project="ops")
                    if hit["text"] not in response["context"] or not hit["source_refs"]:
                        raise AssertionError("missing evidence")
                    if any(r["project"] != "ops" for r in hit["source_refs"]):
                        raise AssertionError("scope leak")
                    for start, end in hit["excerpt_spans"]:
                        if original["content"][start:end] not in hit["text"]:
                            raise AssertionError("excerpt differs from original")
                book.recall(q, project="ops")
            for q in prompts * 20:
                response = timed("hit_ms", lambda: book.recall(q, project="ops"))
                if not response["cache_hit"]:
                    raise AssertionError("miss on primed cache")
                if len(metrics["hit_ms"]) <= len(prompts):
                    response.pop("latency_ms")
                    capture(response)
            pages = book.stats()["pages"]
            if not book.delete_session("ops", "run-11"):
                raise AssertionError("delete failed")
            after = book.recall("Ticket00011", project="ops")
            if after["cache_hit"]:
                raise AssertionError("stale cache")
            after.pop("latency_ms")
            capture(after)
    return {"sha256": digest.hexdigest(), "pages": pages,
            "samples": {k: len(v) for k, v in metrics.items()},
            "median_ms": {k: statistics.median(v) for k, v in metrics.items()},
            "p95_ms": {k: sorted(v)[math.ceil(.95 * len(v)) - 1] for k, v in metrics.items() if len(v) > 1}}


def source_tree(root):
    base = root / "src/memory_book"
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(base.rglob("*")) if p.suffix in {".py", ".c", ".h"}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--candidate", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--sessions", type=int, default=320)
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--backends", nargs="+", choices=("native", "python"), default=["python"])
    parser.add_argument("--worker", nargs=3, metavar=("BACKEND", "MODE", "ARM"))
    args = parser.parse_args()
    if args.sessions < 12 or args.rounds < 1:
        parser.error("need at least 12 sessions and one round")
    if args.worker:
        backend, mode, arm = args.worker
        print(json.dumps(measure(backend, mode, args.sessions, arm)))
        return
    if not args.baseline:
        parser.error("provide --baseline pointing to a clean parent checkout")
    parent, candidate = source_tree(args.baseline), source_tree(args.candidate)
    if parent.get("src/memory_book/store.py") != "7e8157f651204fcbad01e28fb968d8bb22957b8c578189bb36ce4ac981aba8a1":
        parser.error(f"expected the parent store at {BASE}")
    result = dict(python=platform.python_version(), sqlite=sqlite3.sqlite_version,
                  system=platform.system(), machine=platform.machine(), sessions=args.sessions,
                  rounds=args.rounds, base_commit=BASE, sources={"base": parent, "candidate": candidate},
                  development_only=True, runs=[], summary=[])
    arms = ["base", "single", "atomic"]
    for backend in args.backends:
        for mode in MODES:
            totals = {arm: [] for arm in arms}
            hashes = set()
            for r in range(args.rounds):
                i = r % len(arms)
                for arm in arms[i:] + arms[:i]:
                    root = args.baseline if arm == "base" else args.candidate
                    env = dict(os.environ, MEMORY_BOOK_TEXT_BACKEND=backend, PYTHONHASHSEED="13",
                               PYTHONPATH=str(root.resolve() / "src"))
                    run = json.loads(subprocess.check_output(
                        [sys.executable, "-B", str(Path(__file__).resolve()), "--sessions",
                         str(args.sessions), "--worker", backend, mode, arm], env=env))
                    hashes.add(run["sha256"])
                    if len(hashes) > 1:
                        raise AssertionError(f"outputs diverged for {backend} {mode} {arm}")
                    result["runs"].append(dict(backend=backend, mode=mode, arm=arm, round=r, **run))
                    totals[arm].append(run["median_ms"])
            for metric in METRICS:
                median = {arm: statistics.median(row[metric] for row in totals[arm]) for arm in arms}
                result["summary"].append(dict(backend=backend, mode=mode, metric=metric, **median))
    if source_tree(args.baseline) != parent or source_tree(args.candidate) != candidate:
        raise RuntimeError("source files changed during measurement")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
