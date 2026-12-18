"""One-pass, free LongMemEval-S evidence retention diagnostic. No QA calls."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path

from benchmarks.thread_context import build_context

DATA = "d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442"
ORIGINAL = "4fe4a5a47a905a07a26fec8e09b728fe22caec70357df762b40f642fe5d5b884"
BUDGET = 58_000


def checked(path, expected):
    data = Path(path).read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError("unexpected input digest")
    return data


@lru_cache(maxsize=1)
def previous(path):
    # Execute only the SHA-pinned historical module from the project archive.
    source = checked(path, ORIGINAL)
    namespace = {}
    exec(compile(source, str(path), "exec"), namespace)
    return namespace["build_context"]


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()


def inputs(dataset, path):
    for row in dataset:
        sessions = [[{"role": t["role"], "content": t["content"]} for t in turns]
                    for turns in row["haystack_sessions"]]
        yield (path, row["question"], sessions, row["haystack_dates"])


def measure(args):
    path, question, sessions, dates = args
    return [compact(f(question, sessions, dates, BUDGET))
            for f in (previous(path), build_context)]


def audit(dataset, histories):
    counts = {"previous": Counter(), "thread": Counter()}
    totals = Counter()
    for row, histories_for_row in zip(dataset, histories, strict=True):
        if "_abs" in row["question_id"]:
            totals["abstention_skipped"] += 1
            continue
        required = Counter(
            (date, t["role"], t["content"])
            for date, session in zip(row["haystack_dates"], row["haystack_sessions"], strict=True)
            for t in session if t.get("has_answer") is True
        )
        if not required:
            totals["unmarked_skipped"] += 1
            continue
        totals["marked_items"] += 1
        totals["marked_turns"] += required.total()
        paired = []
        for name, data in zip(counts, histories_for_row, strict=True):
            visible = Counter(
                (item["date"], t["role"], t["content"])
                for item in json.loads(data) for t in item["turns"]
            )
            retained = (required & visible).total()
            counts[name]["retained_turns"] += retained
            full = retained == required.total()
            counts[name]["all" if full else "some" if retained else "none"] += 1
            paired.append(full)
        totals[["neither_full", "gained_full", "lost_full", "both_full"]
               [2 * int(paired[0]) + int(paired[1])]] += 1
    return {"counts": counts, "totals": totals}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("historical", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    dataset = json.loads(checked(args.source, DATA))
    if len(dataset) != 500:
        raise ValueError("expected all 500 items")
    requests = list(inputs(dataset, args.historical))
    del dataset
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        histories = list(pool.map(measure, requests))
    del requests
    stats = {}
    for name, stream in zip(("previous", "thread"), zip(*histories), strict=True):
        digest = sha256()
        for record in stream:
            if len(record) > BUDGET:
                raise RuntimeError("context byte budget exceeded")
            digest.update(record + b"\n")
        stats[name] = {"sha256": digest.hexdigest(), "bytes": sum(map(len, stream))}
    # Read scoring fields only after both output streams have been frozen.
    scores = audit(json.loads(checked(args.source, DATA)), histories)
    scores.update(items=len(histories), budget_bytes=BUDGET, streams=stats)
    print(json.dumps(scores, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
