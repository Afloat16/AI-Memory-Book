"""Frozen post-diagnostic guard screen; exact baseline gate comes first."""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import statistics
import time

import coverage_guard as candidate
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


def save_jsonl(path, values):
    raw = ("\n".join(json.dumps(r, ensure_ascii=False, allow_nan=False) for r in values) + "\n").encode()
    with path.open("xb") as f:
        with gzip.GzipFile(filename="", mode="wb", fileobj=f, mtime=0, compresslevel=9) as gz:
            gz.write(raw)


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


def guard_summary(decisions):
    kinds, missing = Counter(), Counter()
    for row in decisions:
        kinds.update(row["baseline_anchor_counts_by_kind"])
        missing.update(row["omitted_anchor_counts_by_kind"])
    return {"decisions": len(decisions),
            "adopted": sum(row["adopted_adaptive"] for row in decisions),
            "fallbacks": sum(not row["adopted_adaptive"] for row in decisions),
            "changed_from_v2": sum(row["output_changed_from_v2"] for row in decisions),
            "reasons": dict(Counter(row["reason"] for row in decisions)),
            "baseline_anchor_counts_by_kind": dict(kinds),
            "adaptive_omitted_anchor_counts_by_kind": dict(missing),
            "final_output_omitted_baseline_anchor_count": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.exists(), "Fresh output directory required")
    plan_path = HERE / "plan.json"
    plan = json.loads(plan_path.read_bytes())
    require((HERE / "PLAN-SHA256").read_text().split()[0] == sha(plan_path), "Pre-run plan digest mismatch")
    require(plan["policies"] == list(candidate.POLICIES), "Candidate family changed")
    for name, expected in plan["source_hashes"].items():
        require(sha(ROOT / name) == expected, "Frozen source changed: " + name)
    for name, expected in plan["evidence_hashes"].items():
        require(sha(ROOT / name) == expected, "Pre-run evidence changed: " + name)
    require(sha(SPLIT) == plan["split_sha256"], "Split changed")
    upstream = Path(memory_bench.__file__).resolve().parents[2]
    for name, expected in plan["upstream_source_hashes"].items():
        require(sha(upstream / name) == expected, "Pinned upstream source changed: " + name)
    for name, expected in plan["upstream_setup_modified_sha256"].items():
        require(sha(upstream / name) == expected, "Disclosed setup patch changed: " + name)
    data_root = Path(os.environ["AMB_KNOWLEDGE_CACHE"])
    for name, expected in plan["benchmark_data_hashes"].items():
        require(sha(data_root / name) == expected, "Original benchmark file changed: " + name)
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
    write(args.output / "started.json", {
        "started_at_utc": datetime.now(timezone.utc).isoformat(), "plan_sha256": sha(plan_path),
        "source_hashes": plan["source_hashes"], "documents": 714, "queries": 267,
        "source_hashes_all714_match": True, "neutral_filenames_verified": True,
        "upstream_identity": "Frozen seven relevant source hashes plus exact disclosed setup patch; no Git HEAD claimed",
        "upstream_git_database_present": (upstream / ".git").exists(),
        "inference_api_calls": 0, "scope": "Post-diagnostic source-ranker development, not native-store ingestion",
    })
    counter = TokenCounter("cl100k_base")
    indexes, outputs, guard_totals = {}, {}, {}
    started = time.monotonic()
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE VIRTUAL TABLE works USING fts5(heading,body,scope UNINDEXED,tokenize='unicode61')")
        db.executemany("INSERT INTO works(rowid,heading,body,scope) VALUES (?,?,?,?)",
                       ((i, doc.content[:4096], doc.content, _project(doc.user_id)) for i, doc in enumerate(documents, 1)))
        for policy in ["baseline", *plan["policies"]]:
            result_rows, decisions = [], []
            for number, query in enumerate(queries, 1):
                source, question = previous._parts(query.query)
                route = previous._route(db, source, _project(query.user_id))
                spans, hits = [], []
                receipt = {"adopted_adaptive": False, "reason": "fallback_no_route", "query_terms": [], "query_numbers": [],
                           "baseline_spans": [], "adaptive_spans": [], "output_changed_from_v2": False,
                           "baseline_query_anchor_count": 0, "omitted_anchor_count": 0,
                           "baseline_anchor_counts_by_kind": {}, "omitted_anchor_counts_by_kind": {},
                           "query_anchor_occurrences": []}
                if route is not None:
                    doc = documents[route - 1]
                    require(doc.user_id == query.user_id, "Cross-scope source routing")
                    if route not in indexes:
                        indexes[route] = previous._index(doc.content, counter)
                    if policy == "baseline":
                        spans = previous._windows(doc.content, indexes[route], question, 5, 4096, counter)
                    else:
                        spans, receipt = candidate.windows(doc.content, indexes[route], question, 5, 4096, counter, policy=policy)
                        base = outputs["baseline"][number - 1]
                        require(receipt["baseline_spans"] == base["spans"] and route == base["route"], "Guard baseline drift")
                        require(all(candidate.contained(a["start"], a["end"], spans)
                                    for a in receipt["query_anchor_occurrences"]), "Final output deleted a baseline query anchor")
                    require(all(type(a) is int and type(b) is int and 0 <= a < b <= len(doc.content) for a, b in spans), "Invalid source slices")
                    ordered = sorted(spans)
                    require(all(b <= c for (_, b), (c, _) in zip(ordered, ordered[1:])), "Overlapping slices")
                    hits = [Document(doc.id, doc.content[a:b]) for a, b in spans]
                tokens = counter.count("\n\n".join(h.content for h in hits))
                require(len(hits) <= 5 and tokens <= 4096, "Output budget exceeded")
                # No IDs, categories or gold enter candidate.windows or choose.
                # Gold is accessed only by the unchanged official scorer here.
                correct, reason, score = dataset.score_retrieval(query, hits)
                result_rows.append({"id": query.id, "group": query.meta["group"], "score": score,
                                    "correct": correct, "route": route, "spans": [list(s) for s in spans],
                                    "tokens": tokens, "reason": reason})
                if policy != "baseline":
                    decisions.append({"id": query.id, "route": route, **receipt})
                if number % 50 == 0:
                    print(json.dumps({"policy": policy, "completed": number, "total": 267}), flush=True)
            if policy == "baseline":
                require(result_rows == reference, "Complete fresh v2 parity failed before any guard evaluation")
                print("All fields of all 267 baseline rows match archive; guard evaluation unlocked", flush=True)
            outputs[policy] = result_rows
            dest = args.output / policy
            dest.mkdir()
            save_jsonl(dest / "queries.jsonl.gz", result_rows)
            result = {**summary(result_rows), "paired_vs_v2": paired(result_rows, outputs["baseline"])}
            if policy != "baseline":
                save_jsonl(dest / "guard-decisions.jsonl.gz", decisions)
                guard_totals[policy] = guard_summary(decisions)
                result["guard"] = guard_totals[policy]
            write(dest / "summary.json", result)
            print(json.dumps({"policy": policy, "summary": result}), flush=True)
    summaries = {name: summary(values) for name, values in outputs.items()}
    baseline = summaries["baseline"]
    eligible = [name for name in plan["policies"] if summaries[name]["score"] > baseline["score"] + 1e-12
                and all(summaries[name]["groups"][g]["score"] >= v["score"] - 1e-12 for g, v in baseline["groups"].items())]
    selected = min(eligible, key=lambda n: (-summaries[n]["score"], plan["policies"].index(n))) if eligible else None
    require(all(sha(ROOT / name) == value for name, value in plan["source_hashes"].items()), "Frozen source changed while running")
    result = {
        "completed_at_utc": datetime.now(timezone.utc).isoformat(), "seconds": time.monotonic() - started,
        "plan_sha256": sha(plan_path), "baseline_all267_exact_parity_before_candidates": True,
        "source_hashes_unchanged": True,
        "results": {n: {**v, "paired_vs_v2": paired(outputs[n], outputs["baseline"])} for n, v in summaries.items()},
        "guard": guard_totals, "eligible_policies": eligible, "selected_policy": selected,
        "development_gate_passed": selected is not None, "promotion_authorized": False,
        "status": "DEVELOPMENT_ONLY_PASS_WAIT_ROOT_FULL_FREEZE" if selected else "STOP_AFTER_DEVELOPMENT_GATE_FAILURE",
        "exposure": "Second post-diagnostic development experiment; public267 repeatedly used. No independent/generalization validation.",
        "execution_scope": "Source-ranker replay only; full776 must be separately frozen by root. No full evaluation or store ingestion here.",
        "previous_allocation_failures_remain_rejected": True,
    }
    write(args.output / "summary.json", result)
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()
