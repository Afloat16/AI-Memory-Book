"""One frozen full776 historical regression, after exact full v2 parity."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import inspect
import json
import os
from pathlib import Path
import sqlite3
import sys
import time

HERE = Path(__file__).resolve().parent
DEV = HERE.parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(DEV))

import coverage_guard as guard
from run_development import require, sha, rows, write, save_jsonl, summary, paired, guard_summary
from benchmarks import amb_sections_v2_provider as previous
import memory_bench
from memory_bench.dataset import get_dataset
from memory_bench.memory.ai_memory_book import _project
from memory_bench.models import Document
from memory_book.token_budget import TokenCounter
from runtime_identity import snapshot

POLICY = "guard-frontload-150"


def subsets(values, dev_ids):
    return {"all776": values, "development267": [r for r in values if r["id"] in dev_ids],
            "historical509": [r for r in values if r["id"] not in dev_ids]}


def validate_pins(plan, upstream):
    for name, expected in {**plan["source_hashes"], **plan["evidence_hashes"]}.items():
        require(sha(ROOT / name) == expected, "Frozen project source/evidence changed: " + name)
    for name, expected in {**plan["upstream_source_hashes"], **plan["upstream_setup_modified_sha256"]}.items():
        require(sha(upstream / name) == expected, "Frozen upstream source/setup changed: " + name)
    cache = Path(os.environ["AMB_KNOWLEDGE_CACHE"])
    for name, expected in plan["benchmark_data_hashes"].items():
        require(sha(cache / name) == expected, "Original benchmark data changed: " + name)
    require(os.environ.get("AMB_LEGALBENCH_NAMES") is None, "Neutral filename override must be unset")


def run_policy(policy, dataset, documents, queries, db, indexes, counter, baseline):
    values, decisions = [], []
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
            require(doc.user_id == query.user_id, "Cross-scope routing")
            if route not in indexes:
                indexes[route] = previous._index(doc.content, counter)
            if policy == "baseline":
                spans = previous._windows(doc.content, indexes[route], question, 5, 4096, counter)
            else:
                require(policy == POLICY, "Only one frozen candidate is allowed")
                # The guard receives source/question/caller limits only.
                spans, receipt = guard.windows(doc.content, indexes[route], question, 5, 4096, counter, policy=POLICY)
                require(receipt["baseline_spans"] == baseline[number - 1]["spans"], "Guard internal baseline drift")
                require(route == baseline[number - 1]["route"], "Candidate changed source route")
                require(all(guard.contained(a["start"], a["end"], spans) for a in receipt["query_anchor_occurrences"]), "Final output omitted a protected source anchor")
            require(all(type(a) is int and type(b) is int and 0 <= a < b <= len(doc.content) for a, b in spans), "Invalid source span")
            ordered = sorted(spans)
            require(all(b <= c for (_, b), (c, _) in zip(ordered, ordered[1:])), "Overlapping source spans")
            hits = [Document(doc.id, doc.content[a:b]) for a, b in spans]
        tokens = counter.count("\n\n".join(hit.content for hit in hits))
        require(len(hits) <= 5 and tokens <= 4096, "Caller result/token budget exceeded")
        # Only the unchanged official scorer receives IDs and gold metadata.
        correct, reason, score = dataset.score_retrieval(query, hits)
        values.append({"id": query.id, "group": query.meta["group"], "score": score, "correct": correct,
                       "route": route, "spans": [list(span) for span in spans], "tokens": tokens, "reason": reason})
        if policy != "baseline":
            decisions.append({"id": query.id, "route": route, **receipt})
        if number % 100 == 0:
            print(json.dumps({"policy": policy, "completed": number, "total": 776}), flush=True)
    return values, decisions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--authorized-plan-sha256", required=True,
                        help="Root must pass the exact separately published freeze digest; no scoring before confirmation")
    args = parser.parse_args()
    require(not args.output.exists(), "Fresh output directory required")
    plan_path = HERE / "plan.json"
    plan_digest = sha(plan_path)
    require(args.authorized_plan_sha256 == plan_digest, "Authorized plan digest differs")
    require((HERE / "PLAN-SHA256").read_text().split()[0] == plan_digest, "Pre-run plan digest mismatch")
    plan = json.loads(plan_path.read_bytes())
    require(plan["policies"] == [POLICY], "Full stage candidate family differs")
    upstream = Path(memory_bench.__file__).resolve().parents[2]
    validate_pins(plan, upstream)
    runtime_before = snapshot(upstream)
    require(runtime_before == json.loads((HERE / "runtime-expected.json").read_bytes()), "Native/tokenizer/scorer runtime differs from freeze")
    require(runtime_before["memory_book_backend"] == "native", "Native backend required")
    old = ROOT / plan["historical_full_rows"]
    historical = rows(old)
    require(len(historical) == 776 and Counter(r["group"] for r in historical) == {g: 194 for g in plan["historical_full_groups"]}, "Historical cohort differs")
    historical_stats = summary(historical)
    require(historical_stats["score"] == plan["historical_full_score"], "Historical full score differs")
    require({g: v["score"] for g, v in historical_stats["groups"].items()} == plan["historical_full_groups"], "Historical group means differ")
    split = json.loads((ROOT / plan["split_path"]).read_bytes())
    dev_ids = set(split["dev_query_ids"])
    require(len(dev_ids) == 267, "Development partition size differs")
    dataset = get_dataset("legalbench-rag")
    require(type(dataset).__name__ == "LegalBenchRagDataset" and dataset.TOP == 5 and dataset.MAX_TOKENS == 4096, "Official scorer protocol differs")
    require(str(Path(inspect.getsourcefile(dataset.score_retrieval)).resolve()) == runtime_before["official_scorer"]["path"], "Loaded scorer differs from pinned source")
    documents, queries = dataset.load_documents("mini"), dataset.load_queries("mini")
    require(len(documents) == 714 and len(queries) == 776, "Incomplete original dataset")
    require(all(doc.filename == doc.id + ".txt" for doc in documents), "Neutral filenames required")
    source_receipts = [json.loads(line) for line in (ROOT / plan["document_receipts"]).read_text().splitlines()]
    import hashlib
    require({doc.id: hashlib.sha256(doc.content.encode()).hexdigest() for doc in documents}
            == {row["document_id"]: row["content_sha256"] for row in source_receipts}, "Original714 document bytes differ")
    require([q.id for q in queries] == [r["id"] for r in historical], "Full query population/order differs")
    require(Counter(q.meta["group"] for q in queries) == {g: 194 for g in plan["historical_full_groups"]}, "Each group must contain exactly194 questions")
    args.output.mkdir(parents=True)
    write(args.output / "started.json", {"started_at_utc": datetime.now(timezone.utc).isoformat(),
          "plan_sha256": plan_digest, "authorized_plan_sha256": args.authorized_plan_sha256,
          "source_and_data_pins_verified": True, "original714_hashes_match": True,
          "neutral_filenames_verified": True, "scope": plan["execution_scope"],
          "upstream_git_database_present": (upstream / ".git").exists()})
    write(args.output / "runtime-before.json", runtime_before)
    counter, indexes = TokenCounter("cl100k_base"), {}
    started = time.monotonic()
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE VIRTUAL TABLE works USING fts5(heading,body,scope UNINDEXED,tokenize='unicode61')")
        db.executemany("INSERT INTO works(rowid,heading,body,scope) VALUES (?,?,?,?)",
                       ((i, doc.content[:4096], doc.content, _project(doc.user_id)) for i, doc in enumerate(documents, 1)))
        baseline, _ = run_policy("baseline", dataset, documents, queries, db, indexes, counter, None)
        baseline_dest = args.output / "baseline"
        baseline_dest.mkdir()
        save_jsonl(baseline_dest / "queries.jsonl.gz", baseline)
        mismatches = [{"position": i, "historical": oldrow, "fresh": newrow}
                      for i, (oldrow, newrow) in enumerate(zip(historical, baseline, strict=True)) if oldrow != newrow]
        write(args.output / "baseline-parity.json", {"all776_all_fields_exact": not mismatches,
              "mismatches": mismatches, "candidate_not_started_at_gate": True})
        require(not mismatches, "Fresh baseline is not exact historical v2; candidate NOT run")
        print("All fields of all776 fresh v2 rows match history; one frozen guard candidate unlocked", flush=True)
        fresh, historical_parts = subsets(baseline, dev_ids), subsets(historical, dev_ids)
        write(baseline_dest / "summary.json", {name: summary(values) for name, values in fresh.items()})
        actual, decisions = run_policy(POLICY, dataset, documents, queries, db, indexes, counter, baseline)
    dest = args.output / POLICY
    dest.mkdir()
    save_jsonl(dest / "queries.jsonl.gz", actual)
    save_jsonl(dest / "guard-decisions.jsonl.gz", decisions)
    candidate_parts = subsets(actual, dev_ids)
    require(len(candidate_parts["development267"]) == 267 and len(candidate_parts["historical509"]) == 509, "Partition counts differ")
    require(candidate_parts["development267"] == rows(DEV / "development" / POLICY / "queries.jsonl.gz"), "Fixed development candidate rows drifted in full replay")
    require(fresh["development267"] == rows(DEV / "development/baseline/queries.jsonl.gz"), "Development baseline drifted")
    require([r["id"] for r in actual] == [r["id"] for r in baseline], "Candidate population changed")
    require(all(a["route"] == b["route"] and a["group"] == b["group"] for a, b in zip(actual, baseline)), "Candidate source/group differs")
    results = {name: {"baseline": summary(fresh[name]), "historical_v2": summary(historical_parts[name]),
                      "candidate": summary(values), "paired_vs_v2": paired(values, fresh[name])}
               for name, values in candidate_parts.items()}
    overall = results["all776"]
    check = results["historical509"]
    gates = {
        "full_strictly_above_fresh_v2": overall["candidate"]["score"] > overall["baseline"]["score"] + 1e-12,
        "full_strictly_above_historical_v2": overall["candidate"]["score"] > overall["historical_v2"]["score"] + 1e-12,
        "all_four_groups_nonregressing_vs_fresh": all(v["score"] >= overall["baseline"]["groups"][g]["score"] - 1e-12 for g, v in overall["candidate"]["groups"].items()),
        "all_four_groups_nonregressing_vs_historical": all(v["score"] >= overall["historical_v2"]["groups"][g]["score"] - 1e-12 for g, v in overall["candidate"]["groups"].items()),
        "historical509_nonregressing_vs_fresh": check["candidate"]["score"] >= check["baseline"]["score"] - 1e-12,
        "historical509_nonregressing_vs_historical": check["candidate"]["score"] >= check["historical_v2"]["score"] - 1e-12,
    }
    losses = [{"id": a["id"], "group": a["group"], "partition": "development267" if a["id"] in dev_ids else "historical509",
               "delta": a["score"] - b["score"], "baseline": b, "candidate": a}
              for a, b in zip(actual, baseline) if a["score"] < b["score"] - 1e-12]
    write(dest / "losses.json", losses)
    write(dest / "summary.json", {"partitions": results, "guard": guard_summary(decisions), "gates": gates})
    validate_pins(plan, upstream)
    runtime_after = snapshot(upstream)
    write(args.output / "runtime-after.json", runtime_after)
    require(runtime_before == runtime_after, "Runtime changed during full replay")
    require(sha(plan_path) == plan_digest, "Plan changed during full replay")
    passed = all(gates.values())
    result = {"completed_at_utc": datetime.now(timezone.utc).isoformat(), "seconds": time.monotonic() - started,
              "plan_sha256": plan_digest, "policy": POLICY, "baseline_all776_exact_parity_before_candidate": True,
              "development267_candidate_and_baseline_all_fields_match_prior": True,
              "source_data_and_runtime_unchanged": True, "partitions": results, "gates": gates,
              "guard": guard_summary(decisions), "individual_loss_count": len(losses),
              "historical_regression_gate_passed": passed, "promotion_authorized": False,
              "official_cli_and_native_store_validated": False,
              "status": "PASS_HISTORICAL_REGRESSION_WAIT_SEPARATE_OFFICIAL_STORE_CLI_VALIDATION" if passed else "STOP_FULL_HISTORICAL_REGRESSION_FAILED_NO_RETUNING",
              "exposure": plan["exposure"], "execution_scope": plan["execution_scope"]}
    write(args.output / "summary.json", result)
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()
