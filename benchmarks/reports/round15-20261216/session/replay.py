"""Compare the frozen optional ranker against its query-only variant."""

import argparse
import collections
import gzip
import hashlib
import json
import sqlite3
from pathlib import Path

from benchmarks.session_retrieval import SessionMemory
from benchmarks.stem_session_retrieval import StemSessionMemory, query_stemmer
from memory_book._text_backend import BACKEND_NAME

WEIGHTS = {"session1": 0.25, "window1": 0.35, "user1": 0.2, "bm25": 0.2}
SOURCE_SHA256 = "08d8dad4be43ee2049a22ff5674eb86725d0ce5ff434cde2627e5e8e7e117894"


def examples(path):
    with path.open("rb") as f:
        compressed = f.read(2) == b"\x1f\x8b"
    opener = gzip.open if compressed else open
    digest = hashlib.sha256()
    total = 0
    with opener(path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            digest.update(chunk)
            total += len(chunk)
    if total != 278025796 or digest.hexdigest() != SOURCE_SHA256:
        raise ValueError("Expected pinned original LongMemEval-S dataset")
    # Parse a single example at a time to bound memory.
    decoder = json.JSONDecoder()
    with opener(path, "rt", encoding="utf-8") as f:
        block = f.read(1048576).lstrip()[1:]
        while True:
            block = block.lstrip(" \r\n\t,")
            if block.startswith("]"):
                return
            try:
                item, end = decoder.raw_decode(block)
            except json.JSONDecodeError:
                extra = f.read(1048576)
                if not extra:
                    raise
                block += extra
                continue
            yield item
            block = block[end:]


def measure(sessions, dates, query, normalize):
    memory = StemSessionMemory(sessions, dates, stemmer=normalize)
    try:
        control = SessionMemory.features(memory, query)
        candidate = memory.features(query)
        return [memory.rank(f, WEIGHTS) for f in (control, candidate)]
    finally:
        memory.close()


def metrics(labels, candidates, top_k):
    ranked = candidates[:top_k]
    hit = labels.intersection(ranked)
    mrr = next((1.0 / i for i, key in enumerate(ranked, 1) if key in labels), 0.0)
    return {
        "hit": int(bool(hit)),
        "complete": int(labels == hit),
        "mean_recall": len(hit) / len(labels),
        "mrr": mrr,
    }


def compare(path, normalize, reference=None):
    saved = None
    if reference:
        if (
            hashlib.sha256(reference.read_bytes()).hexdigest()
            != "3be99704f20df542efef05896bd3a657fb32af6ef8981701e5fee8f8fcd5d614"
        ):
            raise ValueError("Different historical reference file")
        with gzip.open(reference, "rt", encoding="utf-8") as f:
            saved = [json.loads(row) for row in f]
        if len(saved) != 500:
            raise ValueError("Incomplete reference")

    changed = collections.Counter(questions=0, queries=0, top20_lists=0)
    digests = {arm: hashlib.sha256() for arm in ("original", "distinct")}
    totals = {
        k: {arm: collections.Counter() for arm in digests} for k in (1, 5, 10, 20)
    }
    deltas = {k: collections.Counter() for k in totals}
    for ordinal, row in enumerate(examples(path)):
        question = row["question"]
        modified = normalize(question) != question
        if saved is None or modified:
            raw = measure(
                row["haystack_sessions"], row["haystack_dates"], question, normalize
            )
            ids = row["haystack_session_ids"]
            ranked = [list(dict.fromkeys(ids[i] for i in order))[:20] for order in raw]
        labels = set(row["answer_session_ids"])
        if saved is not None:
            record = saved[ordinal]
            if (
                record["questionId"] != row["question_id"]
                or set(record["relevantIds"]) != labels
            ):
                raise ValueError("Different reference labels")
            previous = record["retrievedIds"]["personal"]
            if not modified:
                ranked = [previous, previous]
            elif previous != ranked[0]:
                raise ValueError(f"Frozen ranking mismatch at ordinal {ordinal}")
        changed["questions"] += 1
        changed["queries"] += int(modified)
        changed["top20_lists"] += int(ranked[0] != ranked[1])
        for digest, hits in zip(digests.values(), ranked):
            digest.update((json.dumps(hits, separators=(",", ":")) + "\n").encode())
        for k, sums in totals.items():
            stats = [metrics(labels, hits, k) for hits in ranked]
            for arm, stat in zip(sums, stats):
                sums[arm].update(stat)
            for key, value in stats[1].items():
                delta = value - stats[0][key]
                deltas[k][
                    key
                    + ("_better" if delta > 0 else "_worse" if delta < 0 else "_same")
                ] += 1
    if changed["questions"] != 500:
        raise ValueError("Unexpected question count")
    for item in totals.values():
        for values in item.values():
            for field in ("mrr", "mean_recall"):
                values[field] /= changed["questions"]
    return {
        "source": SOURCE_SHA256,
        "backend": BACKEND_NAME,
        "sqlite": sqlite3.sqlite_version,
        "counts": changed,
        "scores": totals,
        "paired": deltas,
        "ordered_top20_sha256": {arm: h.hexdigest() for arm, h in digests.items()},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument(
        "--reference",
        type=Path,
        help="Reuse pinned original rankings only for unchanged queries",
    )
    args = parser.parse_args()
    with query_stemmer() as transform:
        print(
            json.dumps(
                compare(args.data, transform, args.reference), indent=2, sort_keys=True
            )
        )
