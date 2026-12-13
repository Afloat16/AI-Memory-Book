"""Run the preregistered allocation screen after complete v2 development parity."""
from __future__ import annotations
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import sqlite3
import statistics
import time

import allocation_candidate as candidate
from benchmarks import amb_sections_v2_provider as previous
import memory_bench
from memory_bench.dataset import get_dataset
from memory_bench.memory.ai_memory_book import _project
from memory_bench.models import Document
from memory_book.token_budget import TokenCounter
from memory_book._text_backend import BACKEND_NAME

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OLD = ROOT / "benchmarks/reports/round4-20261211/legalbench-rag"
SPLIT = ROOT / "benchmarks/reports/round3-20261210/legalbench-rag/split.json"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, data):
    with path.open("x") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def rows(path):
    return [json.loads(line) for line in gzip.decompress(path.read_bytes()).splitlines()]


def summary(values):
    groups = defaultdict(list)
    for row in values:
        groups[row["group"]].append(row["score"])
    return {"questions": len(values), "score": statistics.mean(row["score"] for row in values),
            "groups": {g: {"questions": len(scores), "score": statistics.mean(scores)} for g, scores in groups.items()},
            "positive_overlap": sum(r["correct"] for r in values),
            "complete_coverage": sum(r["score"] == 1 for r in values),
            "max_tokens": max(r["tokens"] for r in values)}


def paired(values, baseline):
    require([r["id"] for r in values] == [r["id"] for r in baseline], "Changed question population/order")
    deltas = [a["score"] - b["score"] for a, b in zip(values, baseline, strict=True)]
    return {"wins": sum(d > 1e-12 for d in deltas), "losses": sum(d < -1e-12 for d in deltas),
            "ties": sum(abs(d) <= 1e-12 for d in deltas), "mean_delta": statistics.mean(deltas)}


def save_rows(out, policy, values, baseline):
    dest = out / policy
    dest.mkdir()
    raw = ("\n".join(json.dumps(r, ensure_ascii=False, allow_nan=False) for r in values) + "\n").encode()
    with (dest / "queries.jsonl.gz").open("xb") as f:
        with gzip.GzipFile(filename="", mode="wb", fileobj=f, mtime=0, compresslevel=9) as gz:
            gz.write(raw)
    result = {**summary(values), "paired_vs_v2": paired(values, baseline)}
    write(dest / "summary.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.exists(), "Fresh output directory required")
    plan_path = HERE / "plan.json"
    plan = json.loads(plan_path.read_bytes())
    require(plan["policies"] == list(candidate.POLICIES), "Candidate family changed")
    for name, expected in plan["source_hashes"].items():
        require(sha(ROOT / name) == expected, "Frozen source changed: " + name)
    require(sha(SPLIT) == plan["split_sha256"], "Split changed")
    upstream = Path(memory_bench.__file__).resolve().parents[2]
    for name, expected in plan["upstream_source_hashes"].items():
        require(sha(upstream / name) == expected, "Pinned upstream source changed: " + name)
    require(BACKEND_NAME == "native", "Native runtime required")
    dataset = get_dataset("legalbench-rag")
    documents = dataset.load_documents("mini")
    all_queries = dataset.load_queries("mini")
    require(len(documents) == 714 and len(all_queries) == 776, "Incomplete corpus/query population")
    require(all(doc.filename == doc.id + ".txt" for doc in documents), "Neutral filenames required")
    historical = {row["document_id"]: row["content_sha256"] for row in
                  map(json.loads, (OLD / "hosted-v2/store-audit/full-store-content-receipts.jsonl").read_text().splitlines())}
    actual = {doc.id: hashlib.sha256(doc.content.encode()).hexdigest() for doc in documents}
    require(actual == historical and len(actual) == 714, "Original document bytes changed")
    dev_ids = set(json.loads(SPLIT.read_bytes())["dev_query_ids"])
    queries = [q for q in all_queries if q.id in dev_ids]
    reference = rows(OLD / "aliases-development/queries.jsonl.gz")
    require(len(queries) == 267 and [q.id for q in queries] == [r["id"] for r in reference], "Development cohort/order changed")
    args.output.mkdir(parents=True)
    write(args.output / "started.json", {"started_at_utc": datetime.now(timezone.utc).isoformat(),
          "plan_sha256": sha(plan_path), "source_hashes": plan["source_hashes"], "documents": 714,
          "queries": 267, "source_hashes_all714_match": True, "neutral_filenames_verified": True,
          "inference_api_calls": 0, "scope": "Fresh source-ranker development, not native-store ingestion"})
    counter = TokenCounter("cl100k_base")
    indexes = {}
    outputs = {}
    started = time.monotonic()
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE VIRTUAL TABLE works USING fts5(heading,body,scope UNINDEXED,tokenize='unicode61')")
        db.executemany("INSERT INTO works(rowid,heading,body,scope) VALUES (?,?,?,?)",
                       ((i, doc.content[:4096], doc.content, _project(doc.user_id)) for i, doc in enumerate(documents, 1)))
        for policy in ["baseline", *plan["policies"]]:
            result_rows = []
            for number, query in enumerate(queries, 1):
                source, question = previous._parts(query.query)
                route = previous._route(db, source, _project(query.user_id))
                spans, hits = [], []
                if route is not None:
                    doc = documents[route - 1]
                    require(doc.user_id == query.user_id, "Cross-scope source routing")
                    if route not in indexes:
                        indexes[route] = previous._index(doc.content, counter)
                    if policy == "baseline":
                        spans = previous._windows(doc.content, indexes[route], question, 5, 4096, counter)
                    else:
                        spans = candidate.windows(doc.content, indexes[route], question, 5, 4096, counter, policy=policy)
                    require(all(type(a) is int and type(b) is int and 0 <= a < b <= len(doc.content) for a, b in spans), "Invalid source slices")
                    ordered = sorted(spans)
                    require(all(b <= c for (_, b), (c, _) in zip(ordered, ordered[1:])), "Overlapping slices")
                    hits = [Document(doc.id, doc.content[a:b]) for a, b in spans]
                tokens = counter.count("\n\n".join(h.content for h in hits))
                require(len(hits) <= 5 and tokens <= 4096, "Output budget exceeded")
                # Gold, group and query IDs enter only the unchanged scorer/receipt.
                correct, reason, score = dataset.score_retrieval(query, hits)
                result_rows.append({"id": query.id, "group": query.meta["group"], "score": score,
                                    "correct": correct, "route": route, "spans": [list(s) for s in spans],
                                    "tokens": tokens, "reason": reason})
                if number % 50 == 0:
                    print(json.dumps({"policy": policy, "completed": number, "total": 267}), flush=True)
            if policy == "baseline":
                require(result_rows == reference, "Complete fresh v2 parity failed before any candidate evaluation")
                print("All fields of all 267 baseline rows match archive; candidate evaluation unlocked", flush=True)
            outputs[policy] = result_rows
            result = save_rows(args.output, policy, result_rows, outputs["baseline"])
            print(json.dumps({"policy": policy, "summary": result}), flush=True)
    summaries = {name: summary(values) for name, values in outputs.items()}
    baseline = summaries["baseline"]
    eligible = [name for name in plan["policies"] if summaries[name]["score"] > baseline["score"] + 1e-12
                and all(summaries[name]["groups"][g]["score"] >= v["score"] - 1e-12 for g, v in baseline["groups"].items())]
    selected = min(eligible, key=lambda n: (-summaries[n]["score"], plan["policies"].index(n))) if eligible else None
    require(all(sha(ROOT / name) == value for name, value in plan["source_hashes"].items()), "Frozen source changed while running")
    result = {"completed_at_utc": datetime.now(timezone.utc).isoformat(), "seconds": time.monotonic() - started,
              "plan_sha256": sha(plan_path), "baseline_all267_exact_parity_before_candidates": True,
              "source_hashes_unchanged": True, "results": {n: {**v, "paired_vs_v2": paired(outputs[n], outputs["baseline"])} for n, v in summaries.items()},
              "selected_policy": selected, "development_gate_passed": selected is not None,
              "promotion_authorized": False, "status": "DEVELOPMENT_ONLY_PASS" if selected else "STOP_AFTER_DEVELOPMENT_GATE_FAILURE",
              "exposure": "All public inputs exposed historically; no hidden holdout or new full-suite score claimed.",
              "execution_scope": "Source-ranker replay only; future promotion requires frozen full check and fresh official provider/store verification."}
    write(args.output / "summary.json", result)
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()
