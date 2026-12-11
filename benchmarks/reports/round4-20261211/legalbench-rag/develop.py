"""Compare a ranker against the frozen, previously exposed development partition.

The caller supplies the canonical AMB dataset cache. Gold spans are used only
after retrieval by the unchanged upstream scorer. The complete 714-source
directory remains searchable. This is ranker development, not fresh ingestion.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import gzip
import hashlib
import importlib
import json
from pathlib import Path
import sqlite3
import statistics
import time

from memory_bench.dataset import get_dataset
from memory_bench.memory.ai_memory_book import _project
from memory_bench.models import Document
from memory_book.token_budget import TokenCounter


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--module", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--partition", choices=("development", "check", "all"), default="development")
    parser.add_argument("--compare-frozen", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[4]
    split_file = root / "benchmarks/reports/round3-20261210/legalbench-rag/split.json"
    split = json.loads(split_file.read_bytes())
    ranker = importlib.import_module(args.module)
    dataset = get_dataset("legalbench-rag")
    documents = dataset.load_documents("mini")
    queries = dataset.load_queries("mini")
    if len(documents) != 714 or len(queries) != 776:
        raise RuntimeError("Canonical complete corpus or query suite differs")
    allowed = set(split["dev_query_ids" if args.partition == "development" else "test_query_ids"])
    if args.partition != "all":
        queries = [query for query in queries if query.id in allowed]
    counter = TokenCounter("cl100k_base")
    indexes, rows, groups = {}, [], defaultdict(list)
    start = time.monotonic()
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE VIRTUAL TABLE works USING fts5(heading,body,scope UNINDEXED,tokenize='unicode61')")
        db.executemany("INSERT INTO works(rowid,heading,body,scope) VALUES (?,?,?,?)",
                       ((i, doc.content[:4096], doc.content, _project(doc.user_id))
                        for i, doc in enumerate(documents, 1)))
        for query in queries:
            source, question = ranker._parts(query.query)
            route = ranker._route(db, source, _project(query.user_id))
            spans, hits = [], []
            if route is not None:
                doc = documents[route - 1]
                if doc.user_id != query.user_id:
                    raise RuntimeError("Cross-user source routing")
                if route not in indexes:
                    indexes[route] = ranker._index(doc.content, counter)
                spans = ranker._windows(doc.content, indexes[route], question, 5, 4096, counter)
                for a, b in spans:
                    if not 0 <= a < b <= len(doc.content):
                        raise RuntimeError("Invalid source coordinates")
                ordered = sorted(spans)
                if any(b > c for (_, b), (c, _) in zip(ordered, ordered[1:])):
                    raise RuntimeError("Overlapping returned source slices")
                hits = [Document(doc.id, doc.content[a:b]) for a, b in spans]
            tokens = counter.count("\n\n".join(hit.content for hit in hits))
            if len(hits) > 5 or tokens > 4096:
                raise RuntimeError("Returned context exceeds protocol budget")
            correct, reason, score = dataset.score_retrieval(query, hits)
            groups[query.meta["group"]].append(score)
            rows.append({"id": query.id, "group": query.meta["group"], "score": score,
                         "correct": correct, "route": route, "spans": [list(span) for span in spans],
                         "tokens": tokens, "reason": reason})
    if args.compare_frozen:
        if args.partition != "development":
            raise ValueError("Frozen parity comparison is development-only")
        old_path = split_file.parent / "packaged-cache-fix-dev.jsonl.gz"
        with gzip.open(old_path, "rt", encoding="utf8") as handle:
            old = [json.loads(line) for line in handle]
        for a, b in zip(rows, old, strict=True):
            for key in ("id", "score", "route", "spans", "tokens"):
                if a[key] != b[key]:
                    raise RuntimeError(f"Frozen baseline parity mismatch: {a['id']} {key}")
    summary = {
        "module": args.module, "partition": args.partition, "questions": len(rows),
        "documents": len(documents), "score": statistics.mean(row["score"] for row in rows),
        "groups": {group: {"questions": len(values), "score": statistics.mean(values)}
                   for group, values in groups.items()},
        "seconds": time.monotonic() - start,
        "split_sha256": hashlib.sha256(split_file.read_bytes()).hexdigest(),
        "module_sha256": hashlib.sha256(Path(ranker.__file__).read_bytes()).hexdigest(),
        "baseline_parity_verified": args.compare_frozen,
        "limitations": ["Public development data; no fresh hidden holdout claim.",
                        "Source ranker replay; final candidate still requires fresh MemoryBook ingestion."],
    }
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (args.output / "queries.jsonl.gz").write_bytes(gzip.compress(
        ("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n").encode(), mtime=0))
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
