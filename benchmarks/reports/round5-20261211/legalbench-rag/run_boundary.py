"""Execute the predeclared boundary family on development, then one frozen check."""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import UTC, datetime
import gzip
import hashlib
import json
from pathlib import Path
import sqlite3
import statistics
import time

import boundary_candidate as candidate
from benchmarks import amb_sections_v2_provider as previous
from memory_bench.dataset import get_dataset
from memory_bench.memory.ai_memory_book import _project
from memory_bench.models import Document
from memory_book.token_budget import TokenCounter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OLD = ROOT / "benchmarks/reports/round4-20261211/legalbench-rag"
SPLIT = ROOT / "benchmarks/reports/round3-20261210/legalbench-rag/split.json"


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def read_rows(path):
    return [json.loads(line) for line in gzip.open(path, "rt", encoding="utf8")]


def summary(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["group"]].append(row["score"])
    return {
        "questions": len(rows),
        "score": statistics.mean(row["score"] for row in rows),
        "groups": {name: {"questions": len(values), "score": statistics.mean(values)} for name, values in groups.items()},
        "positive_overlap": sum(row["correct"] for row in rows),
        "complete_coverage": sum(row["score"] == 1 for row in rows),
        "max_tokens": max(row["tokens"] for row in rows),
    }


def paired(rows, baseline):
    require([r["id"] for r in rows] == [r["id"] for r in baseline], "Changed question population/order")
    wins = losses = ties = 0
    for a, b in zip(rows, baseline, strict=True):
        delta = a["score"] - b["score"]
        if delta > 1e-12:
            wins += 1
        elif delta < -1e-12:
            losses += 1
        else:
            ties += 1
    return {"wins": wins, "losses": losses, "ties": ties,
            "mean_delta": statistics.mean(a["score"] - b["score"] for a, b in zip(rows, baseline, strict=True))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("development", "full"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--freeze", type=Path)
    args = parser.parse_args()
    require(not args.output.exists(), "Output must be a fresh directory")
    plan = json.loads((HERE / "plan.json").read_text())
    for name, expected in plan["source_hashes"].items():
        require(digest(ROOT / name) == expected, "Predeclared source changed: " + name)
    require(digest(SPLIT) == plan["split_sha256"], "Partition changed")
    split = json.loads(SPLIT.read_text())
    dev_ids = set(split["dev_query_ids"])
    policies = [{"name": "baseline", "mode": "sentence", "max_shift": 0}]
    freeze = None
    if args.stage == "development":
        policies.extend(plan["candidate_policies"])
    else:
        require(args.freeze is not None, "Full check requires a pre-query selection freeze")
        freeze = json.loads(args.freeze.read_text())
        require(freeze["plan_sha256"] == digest(HERE / "plan.json"), "Wrong frozen plan")
        require(datetime.fromisoformat(freeze["frozen_at_utc"]) < datetime.now(UTC), "Freeze must precede full evaluation")
        for name, expected in freeze["source_hashes"].items():
            require(digest(ROOT / name) == expected, "Frozen source changed: " + name)
        require(freeze["selected_policy"] in plan["candidate_policies"], "Undeclared selected policy")
        policies.append(freeze["selected_policy"])
    dataset = get_dataset("legalbench-rag")
    documents = dataset.load_documents("mini")
    queries = dataset.load_queries("mini")
    require(len(documents) == 714 and len(queries) == 776, "Incomplete canonical source/query scope")
    receipts_path = OLD / "hosted-v2/store-audit/full-store-content-receipts.jsonl"
    historical = {row["document_id"]: row["content_sha256"] for row in
                  (json.loads(line) for line in receipts_path.read_text().splitlines())}
    actual = {doc.id: hashlib.sha256(doc.content.encode()).hexdigest() for doc in documents}
    require(actual == historical and len(actual) == 714, "Original corpus content differs")
    if args.stage == "development":
        queries = [query for query in queries if query.id in dev_ids]
        require(len(queries) == 267, "Incomplete declared development population")
    require([query.id for query in queries] == list(dict.fromkeys(query.id for query in queries)), "Duplicate query IDs")
    args.output.mkdir(parents=True)
    started = datetime.now(UTC).isoformat()
    preflight = {"started_at_utc": started, "stage": args.stage, "policies": policies,
                 "documents": len(documents), "queries": len(queries),
                 "all714_original_source_hashes_match": True,
                 "historical_source_receipt_sha256": digest(receipts_path),
                 "plan_sha256": digest(HERE / "plan.json"),
                 "freeze_sha256": digest(args.freeze) if args.freeze else None,
                 "source_hashes": plan["source_hashes"]}
    write_json(args.output / "started.json", preflight)
    counter = TokenCounter("cl100k_base")
    indexes = {}
    outputs = {policy["name"]: [] for policy in policies}
    timings = {policy["name"]: 0.0 for policy in policies}
    started_clock = time.monotonic()
    zero_shift_parity = True
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE VIRTUAL TABLE works USING fts5(heading,body,scope UNINDEXED,tokenize='unicode61')")
        db.executemany("INSERT INTO works(rowid,heading,body,scope) VALUES (?,?,?,?)",
                       ((i, doc.content[:4096], doc.content, _project(doc.user_id)) for i, doc in enumerate(documents, 1)))
        for number, query in enumerate(queries, 1):
            source, question = previous._parts(query.query)
            route = previous._route(db, source, _project(query.user_id))
            if route is not None:
                doc = documents[route - 1]
                require(doc.user_id == query.user_id, "Cross-scope source route")
                if route not in indexes:
                    indexes[route] = candidate.source_index(doc.content, counter)
                index = indexes[route]
            for policy in policies:
                clock = time.monotonic()
                spans, hits = [], []
                if route is not None:
                    if policy["name"] == "baseline":
                        spans = previous._windows(doc.content, index[:2], question, 5, 4096, counter)
                        control = candidate.windows(doc.content, index, question, 5, 4096, counter, mode="sentence", max_shift=0)
                        require(control == spans, "Zero-shift baseline parity failed")
                    else:
                        spans = candidate.windows(doc.content, index, question, 5, 4096, counter,
                                                  mode=policy["mode"], max_shift=policy["max_shift"])
                    require(all(type(a) is int and type(b) is int and 0 <= a < b <= len(doc.content) for a, b in spans), "Invalid source span")
                    ordered = sorted(spans)
                    require(all(b <= c for (_, b), (c, _) in zip(ordered, ordered[1:])), "Overlapping source spans")
                    hits = [Document(doc.id, doc.content[a:b]) for a, b in spans]
                tokens = counter.count("\n\n".join(hit.content for hit in hits))
                require(len(hits) <= 5 and tokens <= 4096, "Context budget exceeded")
                timings[policy["name"]] += time.monotonic() - clock
                correct, reason, score = dataset.score_retrieval(query, hits)
                outputs[policy["name"]].append({"id": query.id, "group": query.meta["group"],
                    "score": score, "correct": correct, "route": route, "spans": [list(span) for span in spans],
                    "tokens": tokens, "reason": reason})
            if number % 50 == 0:
                print(json.dumps({"stage": args.stage, "completed": number, "total": len(queries)}), flush=True)
    reference = read_rows(OLD / ("aliases-development" if args.stage == "development" else "candidate-full") / "queries.jsonl.gz")
    require(outputs["baseline"] == reference, "Fresh v2 rows differ from archived v2")
    summaries = {}
    for name, rows in outputs.items():
        directory = args.output / name
        directory.mkdir()
        (directory / "queries.jsonl.gz").write_bytes(gzip.compress(
            ("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n").encode(), mtime=0))
        result = summary(rows)
        result["paired_vs_v2"] = paired(rows, outputs["baseline"])
        result["measured_window_seconds"] = timings[name]
        if args.stage == "full":
            result["development"] = summary([row for row in rows if row["id"] in dev_ids])
            result["historical_check"] = summary([row for row in rows if row["id"] not in dev_ids])
        write_json(directory / "summary.json", result)
        summaries[name] = result
    baseline = summaries["baseline"]
    eligible = [policy for policy in policies[1:] if summaries[policy["name"]]["score"] > baseline["score"] + 1e-12
                and all(summaries[policy["name"]]["groups"][group]["score"] >= value["score"] - 1e-12 for group, value in baseline["groups"].items())]
    selected = min(eligible, key=lambda p: (-summaries[p["name"]]["score"], p["max_shift"], p["mode"])) if eligible else None
    if args.stage == "full":
        selected = policies[1] if eligible and summaries[policies[1]["name"]]["historical_check"]["score"] >= baseline["historical_check"]["score"] - 1e-12 else None
    final = {"stage": args.stage, "completed_at_utc": datetime.now(UTC).isoformat(),
             "seconds": time.monotonic() - started_clock, "frozen_source_hashes_unchanged": all(digest(ROOT / name) == value for name, value in plan["source_hashes"].items()),
             "zero_shift_v2_parity_all_rows": zero_shift_parity, "archived_v2_parity_all_fields": True,
             "results": summaries, "selected_policy": selected,
             "promotion_gate_passed": selected is not None,
             "exposure": "All public data were previously exposed; selection uses dev267 only and full776 is a historical regression check.",
             "execution_scope": "Source-ranker replay; fresh official provider ingestion remains required for a new submitted score."}
    require(final["frozen_source_hashes_unchanged"], "Source changed during execution")
    write_json(args.output / "summary.json", final)
    print(json.dumps(final, indent=2), flush=True)


if __name__ == "__main__":
    main()
