"""Replay the two providers using AMB's loader and scorer without importing third-party providers."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import sqlite3
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path
from types import ModuleType

AMB = "513f5b98e8aaf215bb9f524bb23b8a31da59ee0e"
DOCUMENTS = "ccb5a1db29081a3a73abe826667eb6d7883294d94c8a639c117132e384e1abf7"
QUESTIONS = "6f8deeb0dbe48fa4ea2bffb208fd924c8f2c32445067cb67893d9ad6cd087ca0"
OLD = "ai-memory-book-sections-batched"
REF = "hindsight-no-filenames"
OUT = {
    OLD: "8497629bfd588b86418a622c65d8ecdaeb0cb4509c877385f32276c88828e8a4",
    REF: "2b91e1bfe6910901157899428dc923d03fb6265ebdc7bb2cc081e1b19dcea65c",
}


def check(condition, error):
    if not condition:
        raise ValueError(error)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(obj):
    return sha(
        json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    )


def setup(root, cache):
    check((cache / "legalbench_rag/.complete").is_file(), "offline dataset missing")
    check("AMB_LEGALBENCH_NAMES" not in os.environ, "unset AMB_LEGALBENCH_NAMES")
    os.environ["AMB_KNOWLEDGE_CACHE"] = str(cache)
    head = subprocess.check_output(
        ["git", "-C", root, "rev-parse", "HEAD"], text=True
    ).strip()
    check(head == AMB, "wrong AMB revision")
    subprocess.run(
        ["git", "-C", root, "diff", "--quiet", "HEAD", "--", "src"], check=True
    )
    sys.path.insert(0, str(root / "src"))
    import memory_bench

    # Omit registry imports for unrelated hosted providers. No changes to the
    # original classes, source files, document loader, router or scoring code.
    for submodule in ("dataset", "memory"):
        name = "memory_bench." + submodule
        package = ModuleType(name)
        package.__path__ = [str(root / "src" / "memory_bench" / submodule)]
        sys.modules[name] = package
        setattr(memory_bench, submodule, package)
    import tiktoken
    from memory_bench.dataset.knowledge import LegalBenchRagDataset
    from memory_book._text_backend import BACKEND_NAME

    check(
        BACKEND_NAME == "native" and tiktoken.__version__ == "0.12.0",
        "runtime mismatch",
    )
    data = LegalBenchRagDataset()
    docs = data.load_documents("mini")
    questions = data.load_queries("mini")
    check(len(docs) == 714 and len(questions) == 776, "wrong corpus size")
    check(
        all(x.filename == x.id + ".txt" and x.user_id is None for x in docs),
        "filename leak",
    )
    check(
        digest(
            [
                {
                    "id": x.id,
                    "sha256": sha(x.content.encode()),
                    "characters": len(x.content),
                }
                for x in docs
            ]
        )
        == DOCUMENTS,
        "document drift",
    )
    check(
        digest(
            {
                "queries": [q.__dict__ for q in questions],
                "gold_spans": data.suite("mini").spans,
            }
        )
        == QUESTIONS,
        "question drift",
    )
    saved = {}
    for name, expected in OUT.items():
        raw = (
            root / "outputs/legalbench-rag" / name / "retrieval/mini.json.gz"
        ).read_bytes()
        check(sha(raw) == expected, "published receipt changed")
        saved[name] = json.loads(gzip.decompress(raw))["results"]
        for q, row in zip(questions, saved[name], strict=True):
            check(
                q.id == row["query_id"] and q.query == row["query"],
                "question order changed",
            )
    return data, docs, questions, saved


def audit_hits(hits, raw, by_id, counter):
    count = counter.count("\n\n".join(hit.content for hit in hits))
    check(count <= 4096 and len(hits) <= 5, "budget")
    check(len({h.id for h in hits}) <= 1, "mixed documents")
    spans = []
    for hit, record in zip(hits, raw["selected_source_spans"], strict=True):
        ((a, b),) = record["spans"]
        check(
            hit.id == record["document_id"] and hit.source_ids == [hit.id], "document"
        )
        text = by_id[hit.id]
        check(0 <= a < b <= len(text) and text[a:b] == hit.content, "excerpt")
        spans.append((a, b))
    from itertools import pairwise

    check(all(b <= c for (_, b), (c, _) in pairwise(sorted(spans))), "overlap")
    return count


def native_runs(docs, queries):
    from benchmarks.amb_sections_headings_provider import (
        AIMemoryBookSectionsHeadingsProvider,
    )
    from memory_bench.memory.ai_memory_book_sections_batched import (
        AIMemoryBookSectionsBatchedProvider,
    )

    with tempfile.TemporaryDirectory() as tmp:
        candidates = [
            AIMemoryBookSectionsBatchedProvider(),
            AIMemoryBookSectionsHeadingsProvider(),
        ]
        for i, provider in enumerate(candidates):
            provider.prepare(Path(tmp) / str(i))
            provider.ingest(docs)
        for q in queries:
            yield [
                p.retrieve(q.query, k=5, filters={"max_tokens": 4096})
                for p in candidates
            ]


def read_logs(docs, queries, paths):
    from memory_bench.models import Document

    def read(path):
        with (path / "ai-memory-book-retrieval.jsonl").open() as f:
            for line in f:
                yield json.loads(line)

    for q, old, new in zip(queries, read(paths[0]), read(paths[1]), strict=True):
        answers = []
        for item in (old, new):
            check(
                item["query"] == q.query
                and item["k"] == 5
                and item["filters"] == {"max_tokens": 4096},
                "receipt mismatch",
            )
            answers.append(
                ([Document(**x) for x in item["documents"]], item["provider_raw"])
            )
        yield answers


def source_runs(docs, queries, counter):
    from memory_bench.memory import ai_memory_book_sections_batched as old
    from memory_bench.memory.ai_memory_book import _project
    from memory_bench.models import Document
    from memory_book.source_routing import HeadingIndex

    scope = _project(None)
    titles = HeadingIndex(doc.content for doc in docs)
    with sqlite3.connect(":memory:") as db:
        db.execute(
            "CREATE VIRTUAL TABLE works USING fts5(heading, body, scope UNINDEXED, tokenize='unicode61')"
        )
        db.executemany(
            "INSERT INTO works VALUES(?,?,?)",
            ((x.content[:4096], x.content, scope) for x in docs),
        )
        prev, current = None, None
        for q in queries:
            source, question = old._parts(q.query)
            found = old._route(db, source, scope)
            check(found is not None and source != q.query.strip(), "unexpected route")
            decision = titles.prefer(source, found - 1)
            answers = []
            for row in dict.fromkeys((found - 1, decision.index)):
                doc = docs[row]
                text = doc.content
                if prev != row:
                    prev, current = row, old._index(text, counter)
                spans = old._windows(text, current, question, 5, 4096, counter)
                hits = [
                    Document(id=doc.id, content=text[a:b], source_ids=[doc.id])
                    for a, b in spans
                ]
                answers.append(
                    (
                        hits,
                        {
                            "selected_source_spans": [
                                {"document_id": doc.id, "spans": [[a, b]]}
                                for a, b in spans
                            ]
                        },
                    )
                )
            yield [answers[0], answers[-1]]


def summary(rows):
    result = {}
    groups = sorted({row["group"] for row in rows})
    for group in [None, *groups]:
        subset = [row for row in rows if group is None or row["group"] == group]
        diff = [r["new"] - r["old"] for r in subset]
        result[group or "all"] = {
            "queries": len(subset),
            "mean_recall_at_5": {
                arm: statistics.fmean(row[arm] for row in subset)
                for arm in ["old", "new", "reference"]
            },
            "route_changes": sum(row["changed"] for row in subset),
            "gains": sum(x > 0 for x in diff),
            "losses": sum(x < 0 for x in diff),
            "ties": sum(x == 0 for x in diff),
            "nonzero": sum(r["new"] > 0 for r in subset),
            "complete": sum(r["new"] == 1 for r in subset),
            "max_joined_tokens": max(r["tokens"] for r in subset),
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("amb", type=Path)
    parser.add_argument("cache", type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--logs", nargs=2, type=Path)
    modes.add_argument("--source", action="store_true")
    args = parser.parse_args()
    data, docs, queries, saved = setup(args.amb.resolve(), args.cache.resolve())
    by_id = {x.id: x.content for x in docs}
    from memory_book.token_budget import TokenCounter

    counter = TokenCounter("cl100k_base")
    runs = (
        read_logs(docs, queries, args.logs)
        if args.logs
        else source_runs(docs, queries, counter)
        if args.source
        else native_runs(docs, queries)
    )
    rows = []
    for i, (q, answers) in enumerate(zip(queries, runs, strict=True)):
        row = {"reference": saved[REF][i]["score"], "group": q.meta["group"]}
        for name, (hits, raw) in zip(("old", "new"), answers, strict=True):
            count = audit_hits(hits, raw, by_id, counter)
            _correct, reason, score = data.score_retrieval(q, hits)
            if name == "old":
                check(
                    score == saved[OLD][i]["score"]
                    and reason == saved[OLD][i]["judge_reason"],
                    "submitted score drift",
                )
            else:
                row["tokens"] = count
            row[name] = score
            row[name + "_digest"] = digest(raw["selected_source_spans"])
        row["changed"] = answers[0][0][0].id != answers[1][0][0].id
        check(
            row["changed"] or row["new_digest"] == row["old_digest"],
            "unexpected passage change",
        )
        rows.append(row)
        if i % 100 == 0:
            print("Processed", i, file=sys.stderr, flush=True)
    print(
        json.dumps(
            {
                "amb": AMB,
                "documents_sha256": DOCUMENTS,
                "questions_sha256": QUESTIONS,
                "ordered_sha256": digest(rows),
                "results": summary(rows),
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
