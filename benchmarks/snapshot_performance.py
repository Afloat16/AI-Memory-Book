"""Paired offline development measurements for immutable search snapshots.

From a full checkout, run with PYTHONPATH=src PYTHONHASHSEED=0 python -m
benchmarks.snapshot_performance. For a shallow checkout, --baseline-dir
accepts the two original .py files exported from the pinned revision.
Both arms use the same installed text backend. Compare all hit and evidence
fields outside the timed regions. Retained Python allocations exclude the
input documents. SQLite logical pages are reported independently of RAM.
"""

import argparse
from contextlib import ExitStack
from dataclasses import astuple
from datetime import date
import gc
from hashlib import sha256
import json
from pathlib import Path
import platform
import random
import sqlite3
from statistics import median
import subprocess
import sys
from time import perf_counter_ns
import tracemalloc
from types import ModuleType

from memory_book import document_index, text, trajectory
from memory_book._text_backend import BACKEND_NAME


BASE = "b40e9eddd0aa26a47f9867ae5b6732e7da734ef9"
DIGESTS = {
    "document_index": "124fbef53ffac13975f987d42ed1ca6e04272baed8cd0d52b4998501e7f29bab",
    "trajectory": "e953b434296e422b063714381782bf572ad2e6bc8f700308e9d929232220b51e",
}


def reference(directory):
    package = "_snapshot_reference"
    sys.modules[package] = ModuleType(package)
    sys.modules[package + ".text"] = text
    modules = []
    for name, expected in DIGESTS.items():
        path = f"src/memory_book/{name}.py"
        source = ((directory / f"{name}.py").read_bytes() if directory else
                  subprocess.check_output(["git", "show", f"{BASE}:{path}"]))
        if sha256(source).hexdigest() != expected:
            raise ValueError(f"Unexpected baseline source for {path}")
        module = ModuleType(f"{package}.{name}")
        module.__package__ = package
        sys.modules[module.__name__] = module
        exec(compile(source, path, "exec"), module.__dict__)
        modules.append(module)
    return tuple(modules)


def paired(name, calls, rounds):
    def verify():
        if [astuple(r) for r in calls[0]()] != [astuple(r) for r in calls[1]()]:
            raise AssertionError(f"Output mismatch for {name}")

    verify()
    samples = [[], []]
    for turn in range(rounds):
        for arm in (turn % 2, 1 - turn % 2):
            start = perf_counter_ns()
            calls[arm]()
            samples[arm].append(round((perf_counter_ns() - start) / 1e6, 4))
    verify()
    before, after = (round(median(sample), 5) for sample in samples)
    return dict(before_ms=before, after_ms=after, speedup=round(before / after, 3),
                samples_ms=samples)


def documents(mod):
    teams = ("Aster", "Birch", "Cedar", "Maple")
    return tuple(mod.Document(
        str(i),
        f"{teams[i % 4]} project work log. Service zone{i % 12} build{i}. "
        "部署记录 连接设置. Checked the gateway and applied the recommended "
        "configuration changes. Confirmed that the scheduler can process "
        "incoming HTTPRequests without additional memory allocations.",
        date(2025, i % 12 + 1, i % 28 + 1),
    ) for i in range(1600))


def footprint(build):
    gc.collect()
    tracemalloc.start()
    try:
        with build() as index:
            current, peak = tracemalloc.get_traced_memory()
            db = index._db
            size, = db.execute("PRAGMA page_size").fetchone()
            count, = db.execute("PRAGMA page_count").fetchone()
            return dict(python_retained_bytes=current, python_peak_bytes=peak,
                        sqlite_logical_bytes=size * count)
    finally:
        tracemalloc.stop()


def steps(mod, count):
    result = []
    for i in range(count):
        action = f"inspect task {i} for service zone{i % 12}"
        obs = f"item{i} " + "检查日志 🧪 processing event delivered. " * (38 if i % 7 == 0 else 4)
        if i and i % 9 == 0:
            obs = result[i - 1].observation
        result.append(mod.Step(action, obs))
    return result


def boundary_checks(base):
    """Vary budgets around both the mandatory outline and complete rendering."""
    rng = random.Random(2316)
    count = 0

    def outcome(method, *args, **kwargs):
        try:
            return astuple(method(*args, **kwargs))
        except ValueError as error:
            return type(error), str(error)

    def compare(first, second):
        nonlocal count
        if first != second:
            raise AssertionError(f"Trajectory mismatch at comparison {count}")
        count += 1

    def sample(extra=()):
        fragment = rng.choice(extra + ("é🦉", "你好", "Z", "API_Foo ", " a ", "\n", "\x00", ""))
        return fragment * rng.choice((1, 2, 17, 10, 51, 85, 175, 2000))

    for _ in range(50):
        source = []
        for _ in range(rng.randrange(1, 18)):
            action, obs = sample(), sample(("𤭢",))
            if source and rng.random() < .25:
                obs = rng.choice(source)[1]
            source.append((action, obs))
        old, new = ([m.Step(*row) for row in source] for m in (base, trajectory))
        start, stop = (rng.randrange(len(source)) for _ in range(2))
        queries = [f"Steps {start} through {stop}, 1 and 4. apple", "你好 API foo 1", "turn 1", " ? "]
        with base.TrajectoryIndex(old) as before, trajectory.TrajectoryIndex(new) as after:
            low, high = after._outline_bytes, after._full_bytes
            budgets = [low + n for n in (-1, 0, 1, 8, 9, 10, 11, 13, 16, 17, 18, 20,
                                          21, 22, 23, 24, 25, 26, 35, 100, 200)]
            budgets += [high + n for n in (-17, -16, -12, -10, -9, -2, -1, 0, 1, 2, 5000)]
            budgets += [rng.randint(low, high) for _ in range(8)]
            for cap in budgets:
                for method, options in (("search", {}), ("focus", {}), ("focus", {"complete_actions": True})):
                    compare(*(outcome(getattr(idx, method), queries, max_bytes=cap, **options)
                              for idx in (before, after)))
            for cap in (high + 20, 94500, low + 1000):
                compare(outcome(base.trajectory_evidence, old, queries, max_bytes=cap),
                        outcome(trajectory.trajectory_evidence, new, queries, max_bytes=cap))
    return count


def run(directory, rounds):
    base_doc, base_traj = reference(directory)
    timings = {}
    report = dict(
        scope="Synthetic development only, paired medians per batch, no reader or judge",
        base=BASE, backend=BACKEND_NAME, python=platform.python_version(),
        sqlite=sqlite3.sqlite_version, machine=platform.machine(), rounds=rounds,
        sources_sha256={m.__name__: sha256(Path(m.__file__).read_bytes()).hexdigest()
                        for m in (document_index, trajectory, text)},
        batch_ms=timings,
    )

    def measure(name, calls):
        timings[name] = paired(name, list(calls), rounds)

    docs = [(mod, documents(mod)) for mod in (base_doc, document_index)]

    def build(mod, corpus):
        with mod.DocumentIndex(corpus):
            return ()

    measure("build_and_close_1600", [lambda m=m, d=d: build(m, d) for m, d in docs])
    report["document_index_bytes"] = {
        label: footprint(lambda: mod.DocumentIndex(corpus))
        for label, (mod, corpus) in zip(("before", "after"), docs)
    }
    with ExitStack() as stack:
        indexes = [stack.enter_context(m.DocumentIndex(d)) for m, d in docs]
        queries = ["Which Birch changes in February 2025?", "部署", "allocating",
                   "HTTP_request", "notfound"] + [f"zone{i}" for i in range(12)]
        measure("document_17_queries", [
            lambda idx=idx: [h for q in queries for h in idx.search(q)] for idx in indexes])
        checks = 0
        for q in queries:
            for limit in (1, 10, 200, 231):
                a, b = ([astuple(h) for h in idx.search(q, limit=limit)] for idx in indexes)
                if a != b:
                    raise AssertionError((q, limit))
                checks += 1
        report["identical_document_queries"] = checks

    questions = [[f"step {i}", f"item{i}"] for i in range(1, 60, 7)]
    for count, cap in ((64, 94500), (360, 45000)):
        rows = [(m, steps(m, count)) for m in (base_traj, trajectory)]
        measure(f"one_shot_{count}", [
            lambda m=m, s=s: [m.trajectory_evidence(s, questions[0], max_bytes=cap)]
            for m, s in rows])
        with ExitStack() as stack:
            indexes = [stack.enter_context(m.TrajectoryIndex(s)) for m, s in rows]
            for method in ("search", "focus"):
                measure(f"{method}_{count}_9_queries", [
                    lambda idx=idx: [getattr(idx, method)(q, max_bytes=cap) for q in questions]
                    for idx in indexes])
    report["identical_trajectory_boundary_cases"] = boundary_checks(base_traj)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-dir", type=Path)
    parser.add_argument("--rounds", type=int, default=8)
    args = parser.parse_args()
    if args.rounds < 2:
        parser.error("Use at least two rounds")
    print(json.dumps(run(args.baseline_dir, args.rounds), indent=2))
