"""Reproduce an alternating synthetic named-recall comparison on a single CPU host."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import statistics
import sys
import time

from memory_book import MemoryBook


def load(path):
    spec = importlib.util.spec_from_file_location("memory_book.measure", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.recall


def run(old, new):
    labels = {}
    timings = [[], []]
    outputs = []
    subjects = ["fig", "almond", "orange", "apple", "apricot", "olive", "lime", "lemon"]
    entries = [f"plot-{i} {subjects[i % 8]} orchard parcel {i} growing zone {i % 5}"
               for i in range(240)]
    questions = [
        f"Please check plot {i} and compare its growing zone to the neighbouring orchard parcel {i + 1}"
        for i in range(16)
    ] + ["Do the olive and orange orchards share an irrigation line",
         "How many unlabelled samples are seasonal", "growing znoe 3", "plot-89"]
    with MemoryBook(":memory:") as book:
        for i, text in enumerate(entries):
            book.ingest(dict(project="lab", session_id=str(i),
                             messages=[dict(role="user", content=text)]))
            labels["lab", str(i)] = (f"{subjects[i % 8]} orchard", f"parcel {i}", f"zone {i % 5}")
        for cycle in range(9):
            for arm in ([0, 1] if cycle % 2 == 0 else [1, 0]):
                start = time.perf_counter_ns()
                values = [(old, new)[arm](book, q, project="lab", labels=labels)
                          for q in questions]
                duration = time.perf_counter_ns() - start
                if not outputs:
                    outputs = values
                elif outputs != values:
                    raise ValueError("query result mismatch")
                if cycle:
                    timings[arm].append(duration / (1e6 * len(values)))
    return dict(notes=len(entries), questions=len(questions), warmup_rounds=1,
                outputs_equal=True, baseline_ms_per_query=timings[0],
                candidate_ms_per_query=timings[1],
                medians_ms=[statistics.median(values) for values in timings])


if __name__ == "__main__":
    before, after = map(Path, sys.argv[1:3])
    stats = run(load(before), load(after))
    stats["named_recall_sha256"] = [hashlib.sha256(p.read_bytes()).hexdigest()
                                    for p in (before, after)]
    print(json.dumps(stats, indent=2, sort_keys=True))
