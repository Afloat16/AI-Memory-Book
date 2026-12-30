"""Fresh paired workers for the second v2 preview, offline and file-backed."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import sqlite3
from statistics import median
import subprocess
import sys
import tempfile
import time
import tracemalloc

from benchmarks.archive_performance import corpus, measure, source_tree, MODES

BASE = "3b69b43206ea5557bad16c7020a2657ce1de84a7"
PIN = "1515749e446ed3376a5c963c3c3e5945367da2ba98786b44fd61d381a52e65c5"


def worker(mode, backend, n, arm):
    from memory_book import MemoryBook, document_index
    from memory_book._text_backend import BACKEND_NAME

    if backend != BACKEND_NAME:
        raise ValueError("backend mismatch")
    data = {method: measure(backend, mode, n, method) for method in ("single", "atomic")}
    metrics = {**data["single"]["median_ms"],
               "atomic_ms": data["atomic"]["median_ms"]["write_ms"],
               "atomic_replay_ms": data["atomic"]["median_ms"]["replay_ms"]}
    prompts = ["Falcon", "archive", "receipt", "nohitxyz", "Ticket00011",
               "deployment", "cluster 2", "Update receipt", "Falcon deployment",
               "cluster 9", "Falcon", "缓存"]
    with tempfile.TemporaryDirectory() as folder, MemoryBook(
            Path(folder) / "feed.db", segmentation=mode) as book:
        def import_all():
            if arm == "parent":
                return [book.ingest(row) for row in corpus(n)]
            return list(book.ingest_stream(corpus(n), batch_size=32))

        start = time.perf_counter_ns()
        receipts = import_all()
        metrics["feed_ms"] = (time.perf_counter_ns() - start) / 1e6
        start = time.perf_counter_ns()
        if arm == "parent":
            answers = [document_index.search_messages(book, q, project="ops") for q in prompts]
        else:
            answers = document_index.search_messages_many(book, prompts, project="ops")
        metrics["messages_ms"] = (time.perf_counter_ns() - start) / 1e6
        if any(hit["project"] != "ops" for hits in answers for hit in hits):
            raise RuntimeError("scope leak")
        result = [receipts, answers, book.export(), book.revision]
        digest = hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()
        tracemalloc.start()
        rows = book.export() if arm == "parent" else book.iter_sessions()
        exported = sum(len(x["messages"]) for x in rows)
        if exported != 6 * n:
            raise RuntimeError("export incomplete")
        metrics["export_python_peak_bytes"] = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
    return dict(metrics=metrics, feed_digest=digest, archive=data)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--parent", type=Path)
    p.add_argument("--sessions", type=int, default=320)
    p.add_argument("--rounds", type=int, default=4)
    p.add_argument("--backends", choices=["python", "native"], nargs="+", default=["python"])
    p.add_argument("--worker", nargs=3)
    args = p.parse_args()
    if args.worker:
        mode, backend, arm = args.worker
        print(json.dumps(worker(mode, backend, args.sessions, arm)))
        return
    if not args.parent or args.sessions < 12 or args.rounds < 2 or args.rounds % 2:
        p.error("provide a parent checkout, at least 12 sessions and an even number of rounds")
    here = Path(__file__).resolve().parents[1]
    roots = {"parent": args.parent.resolve(), "preview": here}
    sources = {k: source_tree(root) for k, root in roots.items()}
    if sources["parent"].get("src/memory_book/store.py") != PIN:
        raise ValueError(f"expected parent {BASE}")
    report = dict(python=platform.python_version(), sqlite=sqlite3.sqlite_version,
                  platform=platform.system(), machine=platform.machine(), base=BASE,
                  sessions=args.sessions, rounds=args.rounds, runs=[], summary=[], sources=sources)
    for backend in args.backends:
        for mode in MODES:
            series = {k: [] for k in roots}
            archive, feed = set(), set()
            for r in range(args.rounds):
                for arm in (reversed(roots) if r % 2 else roots):
                    env = dict(os.environ, PYTHONHASHSEED="13", MEMORY_BOOK_TEXT_BACKEND=backend,
                               PYTHONPATH=os.pathsep.join(map(str, (roots[arm] / "src", here))))
                    run = json.loads(subprocess.check_output(
                        [sys.executable, "-B", str(Path(__file__).resolve()), "--sessions",
                         str(args.sessions), "--worker", mode, backend, arm], env=env))
                    report["runs"].append(dict(backend=backend, mode=mode, arm=arm, round=r, **run))
                    archive.update(x["sha256"] for x in run["archive"].values())
                    feed.add(run["feed_digest"])
                    if len(archive) != 1 or len(feed) != 1:
                        raise AssertionError(f"output drift {backend}/{mode}/{arm}")
                    series[arm].append(run["metrics"])
            for k in series["parent"][0]:
                report["summary"].append(dict(backend=backend, mode=mode, metric=k, **{
                    arm: median(row[k] for row in rows) for arm, rows in series.items()}))
    if sources != {k: source_tree(root) for k, root in roots.items()}:
        raise RuntimeError("runtime source changed during execution")
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
