"""Public-set retrieval diagnostics. No QA scoring or submission."""
import hashlib
import json
import math
import multiprocessing
import platform
import sqlite3
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

import memory_book
from release import DATA_SHA, REVISION, fetch
from worker import BUDGET, LIMIT, measure

WORKERS = 3


def project(row):
    return ([(t["action"], t["observation"]) for t in row["trajectory"]],
            [p["question"] for p in row["qa_pairs"]])


def validate(rows):
    if len(rows) != 208 or len({r["episode_id"] for r in rows}) != len(rows):
        raise ValueError("Unexpected episode count or duplicates")
    if any(len(r["qa_pairs"]) != 12 or len(r["trajectory"]) != r["num_turns"]
           for r in rows) or sum(r["num_turns"] for r in rows) != 14944:
        raise ValueError("Unexpected question or turn counts")
    questions = [q for r in rows for q in r["qa_pairs"]]
    if (len({q["question_uuid"] for q in questions}) != 2496
            or not all(isinstance(q["question"], str) and q["question"].strip()
                       and q["question_uuid"] for q in questions)):
        raise ValueError("Missing or duplicate question identifiers or empty input")


def latency(ns):
    values = sorted(ns)
    def ms(p):
        return round(values[math.ceil(len(values)*p)-1]/1e6, 4)
    return dict(p50=ms(.5), p95=ms(.95), maximum=ms(1))


def main():
    rows = fetch()
    validate(rows)
    by_domain = defaultdict(Counter)
    total = Counter()
    digest = hashlib.sha256()
    ingests, recalls = [], []
    # Spawn, rather than fork, so the provider never inherits the raw corpus.
    with ProcessPoolExecutor(WORKERS, mp_context=multiprocessing.get_context("spawn")) as pool:
        for i, result in enumerate(pool.map(measure, map(project, rows))):
            ingest, pages, calls, episode_digest = result
            row = rows[i]
            if len(calls) != len(row["qa_pairs"]):
                raise ValueError("Incomplete query sweep")
            summary = Counter(episodes=1, turns=len(row["trajectory"]), pages=pages,
                              queries=len(calls), empty=0, nonempty=0, hits=0,
                              checked_source_spans=0, context_chars=0)
            for duration, hits, size, refs in calls:
                recalls.append(duration)
                summary["nonempty" if hits else "empty"] += 1
                summary.update(hits=hits, context_chars=size, checked_source_spans=refs)
            by_domain[row["domain"]].update(summary)
            total.update(summary)
            ingests.append(ingest)
            digest.update(episode_digest)
            if (i+1) % 20 == 0:
                print(f"{i+1} episodes checked", file=sys.stderr, flush=True)
    print(json.dumps(dict(
        scope="public-set retrieval diagnostics only, no QA scores or submission",
        dataset=dict(revision=REVISION, sha256=DATA_SHA),
        provider=dict(version=memory_book.__version__, backend="native", strategy="book",
                      budget_chars=BUDGET, limit=LIMIT, use_cache=False),
        environment=dict(python=platform.python_version(), sqlite=sqlite3.sqlite_version,
                         system=platform.system(), machine=platform.machine(), workers=WORKERS),
        total=total, by_domain=by_domain, ordered_output_sha256=digest.hexdigest(),
        elapsed_ms=dict(ingest_episode=latency(ingests), recall_query=latency(recalls))),
        sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
