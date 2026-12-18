"""Offline span, budget and scoring check for an AMB output root with its private store."""
import collections
import hashlib
import json
from pathlib import Path
import sys

from memory_bench.dataset.knowledge import LegalBenchRagDataset
from memory_bench.models import Document
from memory_book.token_budget import TokenCounter


def validate(root):
    directory = Path(root) / "legalbench-rag" / "ai-memory-book-heading"
    store = directory / "_store" / "mini" / "all"
    run = json.loads((directory / "retrieval" / "mini.json").read_bytes())
    assert run["oracle"] is False and run["category"] is None
    assert run["mode"] == "retrieval" and run["score_type"] == "recall@5"
    assert run["answer_llm"] is None and run["judge_llm"] is None
    data = LegalBenchRagDataset()
    docs = {doc.id: doc for doc in data.load_documents("mini")}
    queries = data.load_queries("mini")
    assert len(docs) == run["ingested_docs"] == 714
    assert len(queries) == run["total_queries"] == 776
    assert all(doc.filename == doc.id + ".txt" for doc in data.suite("mini").items)
    tokens = TokenCounter("cl100k_base")
    scores, sizes, quantities, precision = [], [], [], []
    unplaced = 0
    by_group = collections.defaultdict(list)
    digest = hashlib.sha256()
    with (store / "ai-memory-book-retrieval.jsonl").open() as stream:
        receipts = collections.defaultdict(collections.deque)
        for row in map(json.loads, stream):
            receipts[row["query"]].append(row)
    assert sum(map(len, receipts.values())) == len(queries)
    results = {r["query_id"]: r for r in run["results"]}
    assert len(results) == len(queries)
    for q in queries:
        row, trace = results[q.id], receipts[q.query].popleft()
        assert q.query == row["query"] and q.user_id == trace["user_id"]
        assert q.meta["retrieval_limit"] == trace["k"] == 5
        assert q.meta["retrieval_filter"] == trace["filters"] == {"max_tokens": 4096}
        hits = [Document(**d) for d in trace["documents"]]
        parts = trace["provider_raw"]["selected_source_spans"]
        ranges = []
        assert len(hits) <= 5
        lines = [f"## Retrieved memories ({len(hits)})"]
        for i, (hit, part) in enumerate(zip(hits, parts, strict=True), 1):
            assert hit.id == part["document_id"] and hit.source_ids == [hit.id]
            assert hit.user_id == q.user_id == docs[hit.id].user_id
            (a, b), = part["spans"]
            assert 0 <= a < b <= len(docs[hit.id].content)
            assert docs[hit.id].content[a:b] == hit.content
            ranges.append((a, b))
            lines.append(f"{i}. [{hit.id}] ← {hit.id}\n{hit.content}")
        ranges.sort()
        assert all(b <= c for (_, b), (c, _) in zip(ranges, ranges[1:]))
        assert "\n\n".join(lines) == row["context"]
        cost = tokens.count("\n\n".join(hit.content for hit in hits))
        assert cost <= 4096
        correct, reason, score = data.score_retrieval(q, hits)
        assert (correct, reason, score) == (row["correct"], row["judge_reason"], row["score"])
        assert q.meta["metrics"] == row["meta"]["metrics"]
        digest.update(json.dumps([q.id, parts, score, row["context"]], ensure_ascii=False).encode())
        scores.append(score)
        sizes.append(cost)
        quantities.append(len(hits))
        precision.append(q.meta["metrics"]["precision@5"])
        unplaced += q.meta["unplaced_chars"]
        by_group[q.meta["group"]].append(score)
    assert abs(sum(scores) / len(scores) - run["accuracy"]) < 1e-12
    assert sum(s > 0 for s in scores) == run["correct"]
    return dict(documents=len(docs), questions=len(scores), oracle=False, neutral_names=True,
                nonzero=run["correct"], full=sum(s == 1 for s in scores),
                mean_recall_at_5=run["accuracy"], mean_precision_at_5=round(sum(precision)/len(scores), 4),
                unplaced_characters=unplaced, max_joined_tokens=max(sizes), max_hits=max(quantities),
                verified_spans=sum(quantities), semantic_sha256=digest.hexdigest(),
                groups={k: {"n": len(v), "score": sum(v)/len(v)} for k,v in sorted(by_group.items())})


if __name__ == "__main__":
    print(json.dumps(validate(sys.argv[1]), indent=2))
