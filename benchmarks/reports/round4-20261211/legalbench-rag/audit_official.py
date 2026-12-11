"""Audit the actual frozen candidate responses against original sources and scores.

Use after a complete, fresh AMB CLI run. This audit does not retrieve answers
from the saved score file; it independently replays the source-only ranker,
then rescores the actual returned text with the unchanged upstream scorer.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import importlib
import json
import math
from pathlib import Path
import sqlite3
import statistics

from memory_bench.dataset import get_dataset
from memory_bench.models import Document
from memory_bench.utils import count_tokens
from memory_book.token_budget import TokenCounter


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    data = path.read_bytes()
    return json.loads(gzip.decompress(data) if path.suffix == ".gz" else data)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def source_spec(variant="v2", explicit=None):
    """Resolve a separate reviewed binding without changing either freeze."""
    if explicit is not None:
        return explicit
    require(variant in ("v2", "v3"), "Unknown frozen candidate variant")
    suffix = "" if variant == "v2" else "-v3"
    return Path(__file__).with_name(f"audit-source-pins{suffix}.json")


def verify_sources(root, spec_path=None):
    """Check the reviewed audit, references and unchanged upstream code bytes."""
    spec_path = spec_path or Path(__file__).with_name("audit-source-pins.json")
    pins = read_json(spec_path)
    required_modules = {"memory_bench.memory.ai_memory_book", "memory_bench.memory.ai_memory_book_sections",
                        "memory_bench.memory.ai_memory_book_routed", "memory_bench.memory.ai_memory_book_passage",
                        "memory_bench.dataset.knowledge", "memory_bench.dataset.knowledge_data",
                        "memory_bench.dataset.base", "memory_bench.models", "memory_bench.modes.retrieval",
                        "memory_bench.utils", "memory_bench.runner"}
    require(set(pins["upstream_module_sha256"]) == required_modules, "Incomplete upstream source pins")
    for name, expected in pins["upstream_module_sha256"].items():
        module = importlib.import_module(name)
        require(hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest() == expected,
                f"Upstream source changed: {name}")
    for relative, expected in pins["project_file_sha256"].items():
        require(hashlib.sha256((root / relative).read_bytes()).hexdigest() == expected,
                f"Audited source/reference changed: {relative}")
    return pins


def audit(receipts_path, result_path, spec_path=None):
    root = Path(__file__).resolve().parents[4]
    spec_path = (spec_path or Path(__file__).with_name("audit-source-pins.json")).resolve()
    pins = verify_sources(root, spec_path)
    spec = pins["variant"]
    provider = importlib.import_module(spec["module"])
    freeze_path = (spec_path.parent / spec["freeze"]).resolve()
    reference_path = (spec_path.parent / spec["reference"]).resolve()
    for path in (freeze_path, reference_path):
        require(path.is_relative_to(spec_path.parent), "Audit input must be inside its reviewed report bundle")
        require(str(path.relative_to(root)) in pins["project_file_sha256"], "Audit reference is not source-pinned")
    freeze = read_json(freeze_path)
    for relative, expected in freeze["source_hashes"].items():
        require(hashlib.sha256((root / relative).read_bytes()).hexdigest() == expected,
                f"Frozen source changed: {relative}")
    provider_path = str(Path(provider.__file__).resolve().relative_to(root))
    require(provider_path in freeze["source_hashes"], "Loaded provider is not in the candidate freeze")
    data = get_dataset("legalbench-rag")
    documents = data.load_documents("mini")
    queries = data.load_queries("mini")
    require(len(documents) == 714 and len(queries) == 776, "Incomplete source inputs")
    require(all(doc.filename == f"{doc.id}.txt" and doc.user_id is None for doc in documents),
            "Corpus must retain neutral filenames and original caller scopes")
    query_digest = digest({"queries": [query.__dict__ for query in queries],
                           "gold_spans": data.suite("mini").spans})
    require(query_digest == pins["original_queries_and_gold_sha256"], "Original queries or gold spans changed")
    source_rows = [{"id": doc.id, "sha256": hashlib.sha256(doc.content.encode()).hexdigest(),
                    "characters": len(doc.content)} for doc in documents]
    source_digest = hashlib.sha256(json.dumps(source_rows, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    require(source_digest == freeze["corpus_content_receipt_sha256"], "Corpus source content changed")
    result = read_json(result_path)
    require(result["dataset"] == "legalbench-rag" and result["split"] == "mini", "Wrong dataset/split")
    require(result["memory_provider"] == spec["provider_name"], "Wrong provider")
    require(result["total_queries"] == 776 and result["ingested_docs"] == 714, "Incomplete evaluation")
    require(result["category"] is None and result["oracle"] is False, "Filtered or oracle evaluation")
    require(result["mode"] == "retrieval" and result["answer_llm"] is None and result["judge_llm"] is None,
            "Wrong evaluation protocol")
    require(result["score_type"] == "recall@5", "Wrong headline metric")
    require([row["query_id"] for row in result["results"]] == [query.id for query in queries], "Query order changed")
    with gzip.open(reference_path, "rt", encoding="utf8") as handle:
        reference = [json.loads(line) for line in handle]
    require([row["id"] for row in reference] == [query.id for query in queries], "Incomplete ranker reference")
    counter = TokenCounter("cl100k_base")
    rows, indexes, max_tokens = [], {}, 0
    with sqlite3.connect(":memory:") as db, receipts_path.open(encoding="utf8") as stream:
        db.execute("CREATE VIRTUAL TABLE works USING fts5(heading,body,scope UNINDEXED,tokenize='unicode61')")
        db.executemany("INSERT INTO works(rowid,heading,body,scope) VALUES(?,?,?,?)",
                       ((i, doc.content[:4096], doc.content, provider._project(doc.user_id))
                        for i, doc in enumerate(documents, 1)))
        for query, scored, prior in zip(queries, result["results"], reference, strict=True):
            line = next(stream, None)
            require(line is not None, f"Missing receipt for {query.id}")
            call = json.loads(line)
            raw = call["provider_raw"]
            require(call["query"] == query.query and call["user_id"] == query.user_id, "Request identity changed")
            require(call["k"] == 5 and call["filters"] == {"max_tokens": 4096}, "Budget request changed")
            require(scored["query"] == query.query and scored["gold_answers"] == query.gold_answers,
                    "Scored query or gold answers changed")
            source, question = provider._parts(query.query)
            require(raw["passage_query"] == question and raw["adapter_version"] == spec["adapter_version"], "Wrong adapter")
            route = provider._route(db, source, provider._project(query.user_id))
            require(route == prior["route"], f"Frozen source route changed: {query.id}")
            selected, returned = raw["selected_source_spans"], call["documents"]
            require(len(selected) == len(returned) <= 5, "Result-count limit exceeded")
            if route is None:
                require(not selected and raw["session"] is None and raw["project"] is None, "Unexpected unmatched output")
            else:
                doc = documents[route - 1]
                require(doc.user_id == query.user_id, "Cross-user source route")
                require(raw["session"] == f"document-{route - 1:012d}" and raw["project"] == provider._project(str(route)),
                        "MemoryBook source identity differs")
                if route not in indexes:
                    indexes[route] = provider._index(doc.content, counter)
                expected = provider._windows(doc.content, indexes[route], question, 5, 4096, counter)
                require([list(span) for span in expected] == prior["spans"], f"Frozen source windows changed: {query.id}")
                require(len(expected) == len(selected), "Returned spans incomplete")
                seen = []
                for item, body, (a, b) in zip(selected, returned, expected, strict=True):
                    declared = item["spans"]
                    require(isinstance(declared, list) and len(declared) == 1
                            and isinstance(declared[0], list) and len(declared[0]) == 2
                            and all(type(value) is int for value in declared[0]),
                            "Source coordinates must be integer pairs")
                    require(item["spans"] == [[a, b]] and 0 <= a < b <= len(doc.content), "Source coordinates differ")
                    require(not any(a < y and x < b for x, y in seen), "Overlapping returned spans")
                    seen.append((a, b))
                    require(item["document_id"] == body["id"] == doc.id, "Source IDs differ")
                    require(body["source_ids"] == [doc.id] and body["user_id"] == query.user_id, "Response scope differs")
                    require(body["content"] == doc.content[a:b], "Returned content is not an exact source slice")
            tokens = count_tokens("\n\n".join(hit["content"] for hit in returned))
            require(tokens <= 4096 and tokens == prior["tokens"], "Joined context budget differs")
            max_tokens = max(max_tokens, tokens)
            passed, reason, score = data.score_retrieval(query, [Document(**hit) for hit in returned])
            require(scored["correct"] == passed and scored["score"] == score == prior["score"], "Official score differs")
            require(scored["judge_reason"] == reason and scored["meta"] == query.meta, "Score metadata differs")
            rendered = "\n\n".join([f"## Retrieved memories ({len(returned)})"] + [
                f'{i}. [{hit["id"]}] ← {hit["id"]}\n{hit["content"]}' for i, hit in enumerate(returned, 1)])
            require(scored["context"] == rendered and scored["context_tokens"] == count_tokens(rendered),
                    "Rendered response differs")
            require(scored["answer"] == f"{len(returned)} memories retrieved" and scored["reasoning"] == "",
                    "Retrieval answer rendering differs")
            require(type(scored["correct"]) is bool and type(scored["context_tokens"]) is int,
                    "Invalid score field types")
            require(isinstance(scored["retrieve_time_ms"], (int, float))
                    and not isinstance(scored["retrieve_time_ms"], bool)
                    and math.isfinite(scored["retrieve_time_ms"]) and scored["retrieve_time_ms"] >= 0,
                    "Invalid retrieval timing")
            rows.append({"id": query.id, "score": score, "correct": passed, "tokens": tokens, "sources": selected})
        require(next(stream, None) is None, "Extra receipt rows")
    require(result["correct"] == sum(row["correct"] for row in rows), "Correct count differs")
    require(abs(result["accuracy"] - statistics.mean(row["score"] for row in rows)) < 1e-12, "Aggregate score differs")
    return {"provider": spec["provider_name"], "questions": len(rows), "documents": len(documents), "score": result["accuracy"],
            "max_joined_tokens": max_tokens, "reported_ingested_docs": result["ingested_docs"],
            "ranker_parity": True, "all_source_coordinates_verified": True,
            "upstream_sources_verified_at": pins["amb_commit"],
            "original_queries_and_gold_sha256": query_digest,
            "audit_source_pins_sha256": hashlib.sha256(spec_path.read_bytes()).hexdigest(),
            "limitations": ["Receipt and scorer consistency audit; fresh execution and persisted native store contents require separate provenance and store audits."],
            "corpus_content_receipt_sha256": source_digest,
            "receipts_sha256": hashlib.sha256(receipts_path.read_bytes()).hexdigest(),
            "result_sha256": hashlib.sha256(result_path.read_bytes()).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("receipts", type=Path)
    parser.add_argument("result", type=Path)
    parser.add_argument("--variant", choices=("v2", "v3"), default="v2")
    parser.add_argument("--spec", type=Path, help="Reviewed source pins and variant binding; defaults to frozen v2")
    args = parser.parse_args()
    print(json.dumps(audit(args.receipts, args.result, source_spec(args.variant, args.spec)), indent=2))
