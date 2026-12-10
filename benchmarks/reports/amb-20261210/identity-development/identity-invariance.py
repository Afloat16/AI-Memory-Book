"""Repeat retrieval after replacing all source/user IDs and clearing metadata.

This is an invariance check on public inputs, not additional test data. The
original AMB output remains the sole submission. Run in the AMB environment
with ai-memory-book-identity installed.
"""
import hashlib
import json
from dataclasses import replace
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from memory_bench.dataset import get_dataset
from memory_bench.memory import get_memory_provider


def opaque(seed, value):
    return hashlib.sha256(f"{seed}:{value}".encode()).hexdigest()


def check(seed, shuffle=False):
    dataset = get_dataset("precisionmembench")
    source = dataset.load_documents("single-turn")
    queries = dataset.load_queries("single-turn")
    users = {doc.user_id: opaque(seed, doc.user_id) for doc in source}
    restorations = {opaque(seed, doc.id): doc.id for doc in source}
    anonymized = [replace(doc, id=opaque(seed, doc.id), user_id=users[doc.user_id], context=None)
                  for doc in source]
    if shuffle:
        Random(seed).shuffle(anonymized)
    with TemporaryDirectory() as directory:
        provider = get_memory_provider("ai-memory-book-identity")
        provider.prepare(Path(directory))
        provider.ingest(anonymized)
        provider.prepare(Path(directory), reset=False)
        correct = active = returned = 0
        for query in queries:
            found = []
            if query.query.strip():
                uid = opaque(seed, query.user_id)
                docs, _ = provider.retrieve(query.query, k=query.meta["retrieval_limit"],
                                            user_id=uid, filters=dataset.retrieval_filter(query))
                for item in docs:
                    if item.user_id != uid or item.source_ids != [item.id] or item.id not in restorations:
                        raise ValueError("source or user mismatch")
                    original = restorations[item.id]
                    found.append(replace(item, id=original, user_id=query.user_id,
                                         source_ids=[original]))
            returned += len(found)
            passed, _ = dataset.score_retrieval(query, found)
            correct += int(passed)
            active += int(query.meta["active_pass"])
        return {"seed": seed, "shuffle": shuffle, "queries": len(queries),
                "correct": correct, "active_passes": active, "returned": returned}


if __name__ == "__main__":
    print(json.dumps([check(1), check(2, True), check(3, True)], indent=2))
