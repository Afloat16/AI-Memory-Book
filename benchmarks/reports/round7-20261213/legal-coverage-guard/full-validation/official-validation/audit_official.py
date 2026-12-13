"""Audit all actual official responses against full originals and frozen776 replay.

This separately rebuilds source routing and deterministic windows, validates
every returned character slice, and reruns the unchanged official scorer on
actual returned documents. Store truth is verified separately by audit_store.
"""
from __future__ import annotations
import argparse
from collections import Counter
import gzip
import importlib
import json
import math
from pathlib import Path
import sqlite3
import statistics

from audit_common import ROOT, child, load_originals, load_plan, read, read_rows, require, sha, verify_sources, write


def validate_slices(doc, selected, returned, expected, user_id, k=5):
    require(len(selected) == len(returned) == len(expected) <= k, "Returned source slice count differs")
    seen = []
    for declaration, body, (a, b) in zip(selected, returned, expected, strict=True):
        require(type(a) is int and type(b) is int and 0 <= a < b <= len(doc.content), "Expected source coordinates invalid")
        declared = declaration["spans"]
        require(isinstance(declared, list) and len(declared) == 1 and isinstance(declared[0], list)
                and len(declared[0]) == 2 and all(type(v) is int for v in declared[0]),
                "Declared source coordinates must be integer pairs")
        require(declared == [[a, b]], "Declared source coordinates differ")
        require(not any(a < y and x < b for x, y in seen), "Actual returned source slices overlap")
        seen.append((a, b))
        require(declaration["document_id"] == body["id"] == doc.id, "Returned source ID differs")
        require(body["source_ids"] == [doc.id] and body["user_id"] == user_id, "Returned source scope differs")
        require(body["content"] == doc.content[a:b], "Returned text is not the exact original slice")


def summarize(rows, baseline):
    require([r["id"] for r in rows] == [r["id"] for r in baseline], "Paired complete row order differs")
    groups = {}
    for name in sorted({r["group"] for r in rows}):
        selected = [r for r in rows if r["group"] == name]
        old_group = [r for r in baseline if r["group"] == name]
        require(len(old_group) == len(selected), "Paired group denominator differs")
        current_mean, old_mean = statistics.mean(r["score"] for r in selected), statistics.mean(r["score"] for r in old_group)
        groups[name] = {"questions": len(selected), "score": current_mean, "baseline_score": old_mean,
                        "delta": current_mean - old_mean}
    deltas = [a["score"] - b["score"] for a, b in zip(rows, baseline, strict=True)]
    return {"questions": len(rows), "score": statistics.mean(r["score"] for r in rows),
            "baseline_score": statistics.mean(r["score"] for r in baseline),
            "mean_delta": statistics.mean(deltas), "groups": groups,
            "positive_overlap": sum(r["score"] > 0 for r in rows), "complete_coverage": sum(r["score"] == 1 for r in rows),
            "paired_vs_v2": {"wins": sum(d > 1e-12 for d in deltas), "losses": sum(d < -1e-12 for d in deltas),
                             "ties": sum(abs(d) <= 1e-12 for d in deltas)}}


def audit(receipts_path, result_path, plan_path, upstream, output):
    plan = load_plan(plan_path)
    provenance = verify_sources(plan, upstream)
    provider = importlib.import_module(plan["provider"]["module"])
    from memory_bench.models import Document
    from memory_bench.utils import count_tokens
    from memory_book.token_budget import TokenCounter
    data, documents, queries = load_originals(plan)
    result = read(result_path)
    require(result["dataset"] == "legalbench-rag" and result["split"] == "mini"
            and result["memory_provider"] == plan["provider"]["name"], "Official dataset/split/provider differs")
    require(result["total_queries"] == 776 and result["ingested_docs"] == 714, "Official population incomplete")
    require(result["category"] is None and result["oracle"] is False, "Filtered/oracle official evaluation")
    require(result["mode"] == "retrieval" and result["answer_llm"] is None and result["judge_llm"] is None,
            "Official retrieval-only protocol changed")
    require(result["score_type"] == "recall@5", "Official headline metric differs")
    require([r["query_id"] for r in result["results"]] == [q.id for q in queries], "Official full776 order differs")
    reference = read_rows(child(ROOT, plan["reference_rows"]))
    baseline = read_rows(child(ROOT, plan["baseline_rows"]))
    guards = read_rows(child(ROOT, plan["guard_reference_rows"]))
    require([r["id"] for r in reference] == [q.id for q in queries] == [r["id"] for r in baseline],
            "Frozen full776 reference ordering differs")
    require(len(guards) == 776, "Frozen full776 guard reference incomplete")
    receipts = read_rows(receipts_path)
    require(len(receipts) == 776, "Actual provider receipts missing/duplicated")
    counter, indexes, rows, receipt_guards = TokenCounter("cl100k_base"), {}, [], []
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE VIRTUAL TABLE works USING fts5(heading,body,scope UNINDEXED,tokenize='unicode61')")
        db.executemany("INSERT INTO works(rowid,heading,body,scope) VALUES(?,?,?,?)",
                       ((i, doc.content[:4096], doc.content, provider._project(doc.user_id))
                        for i, doc in enumerate(documents, 1)))
        for query, scored, prior, call, guard_reference in zip(queries, result["results"], reference, receipts, guards, strict=True):
            require(call["query"] == query.query and call["user_id"] == query.user_id, "Actual request identity differs")
            require(call["k"] == 5 and call["filters"] == {"max_tokens": 4096}, "Actual caller limits differ")
            require(scored["query"] == query.query and scored["gold_answers"] == query.gold_answers,
                    "Official query/gold identity differs")
            require(prior["group"] == query.meta["group"], "Original query group identity differs")
            source, question = provider._parts(query.query)
            raw = call["provider_raw"]
            require(raw["adapter_version"] == plan["provider"]["adapter_version"] and raw["passage_query"] == question,
                    "Actual provider/parsed question differs")
            route = provider._route(db, source, provider._project(query.user_id))
            require(route == prior["route"], "Independent source route differs: " + query.id)
            selected, returned = raw["selected_source_spans"], call["documents"]
            if route is None:
                require(not selected and not returned and raw["project"] is None and raw["session"] is None,
                        "Unmatched query returned content")
                expected = []
            else:
                doc = documents[route - 1]
                require(doc.user_id == query.user_id, "Cross-caller route")
                require(raw["session"] == f"document-{route - 1:012d}" and raw["project"] == provider._project(str(route)),
                        "Actual MemoryBook source identity differs")
                if route not in indexes:
                    indexes[route] = provider._index(doc.content, counter)
                expected = provider._windows(doc.content, indexes[route], question, 5, 4096, counter)
                require([list(span) for span in expected] == prior["spans"], "Independent frozen guard windows differ: " + query.id)
                validate_slices(doc, selected, returned, expected, query.user_id)
            require([list(span) for span in expected] == prior["spans"], "Frozen exact span parity differs")
            tokens = count_tokens("\n\n".join(hit["content"] for hit in returned))
            require(tokens <= 4096 and tokens == prior["tokens"], "Actual joined-context token budget/parity differs")
            correct, reason, score = data.score_retrieval(query, [Document(**hit) for hit in returned])
            require(type(scored["correct"]) is bool and scored["correct"] == correct == prior["correct"],
                    "Actual official correctness differs")
            require(scored["score"] == score == prior["score"], "Actual official score differs")
            require(scored["judge_reason"] == reason == prior["reason"] and scored["meta"] == query.meta,
                    "Actual official reason/metadata differs")
            rendered = "\n\n".join([f"## Retrieved memories ({len(returned)})"] + [
                f'{i}. [{hit["id"]}] ← {hit["id"]}\n{hit["content"]}' for i, hit in enumerate(returned, 1)])
            require(scored["context"] == rendered and type(scored["context_tokens"]) is int
                    and scored["context_tokens"] == count_tokens(rendered), "Actual rendered response/tokens differ")
            require(scored["answer"] == f"{len(returned)} memories retrieved" and scored["reasoning"] == "",
                    "Official retrieval answer rendering differs")
            timing = scored["retrieve_time_ms"]
            require(isinstance(timing, (int, float)) and not isinstance(timing, bool)
                    and math.isfinite(timing) and timing >= 0, "Invalid current-run retrieval timing")
            require("guard" in raw, "Actual provider omitted source-only guard receipt")
            require(raw["guard_policy"] == "guard-frontload-150", "Actual guard allocation policy differs")
            require({"id": query.id, "route": route, **raw["guard"]} == guard_reference,
                    "Actual full source-occurrence guard receipt differs: " + query.id)
            receipt_guards.append({"id": query.id, "guard": raw["guard"]})
            row = {"id": query.id, "group": prior["group"], "score": score, "correct": correct,
                   "route": route, "spans": [list(span) for span in expected], "tokens": tokens, "reason": reason}
            require(row == prior, "Exact full776 replay row parity differs: " + query.id)
            rows.append(row)
    require(result["correct"] == sum(r["correct"] for r in rows), "Official correct count differs")
    require(abs(result["accuracy"] - statistics.mean(r["score"] for r in rows)) <= 1e-12, "Official overall mean differs")
    for key, values in (("avg_retrieve_time_ms", [r["retrieve_time_ms"] for r in result["results"]]),
                        ("avg_context_tokens", [r["context_tokens"] for r in result["results"]])):
        require(math.isfinite(result[key]) and result[key] == round(sum(values) / len(values), 1),
                "Actual current-run aggregate differs: " + key)
    require(math.isfinite(result["ingestion_time_ms"]) and result["ingestion_time_ms"] > 0,
            "Actual fresh ingestion timing missing")
    split = read(child(ROOT, plan["split_path"]))
    # Original split schema is fixed by its evidence hash; accept its declared development identifier list.
    development_ids = set(split["dev_query_ids"])
    require(len(development_ids) == 267 and development_ids <= {r["id"] for r in rows}, "Original development membership differs")
    partitions = {}
    for name, selected_ids in (("all776", {r["id"] for r in rows}),
                               ("development267", development_ids),
                               ("historical509", {r["id"] for r in rows} - development_ids)):
        part = [r for r in rows if r["id"] in selected_ids]
        before = [r for r in baseline if r["id"] in selected_ids]
        partitions[name] = summarize(part, before)
    require(partitions["all776"]["paired_vs_v2"] == {"wins": 17, "losses": 15, "ties": 744},
            "Full loss inventory changed")
    require(partitions["historical509"]["paired_vs_v2"] == {"wins": 11, "losses": 7, "ties": 491},
            "Historical509 loss inventory changed")
    losses = [{"id": row["id"], "group": row["group"], "delta": row["score"] - old["score"],
               "baseline": old, "candidate": row}
              for row, old in zip(rows, baseline, strict=True) if row["score"] < old["score"] - 1e-12]
    output = Path(output)
    require(not output.exists(), "New official-audit output directory required")
    output.mkdir(parents=True)
    report = {"status": "PASS_ALL776_ACTUAL_OFFICIAL_RESPONSES", "plan_sha256": sha(plan_path),
              "provider": plan["provider"]["name"], "documents": 714, "questions": 776,
              "exact_reference_row_parity": True, "all_original_source_slices_verified": True,
              "all_official_scores_correctness_reasons_verified": True,
              "partitions": partitions, "individual_losses": len(losses),
              "current_run_cost": {key: result[key] for key in ("ingestion_time_ms", "ingested_docs", "avg_retrieve_time_ms", "avg_context_tokens")},
              "joined_token_max": max(r["tokens"] for r in rows),
              "joined_token_mean": statistics.mean(r["tokens"] for r in rows),
              "rendered_context_token_max": max(r["context_tokens"] for r in result["results"]),
              "token_scope": "4096 applies only to joined original excerpts; original official rendered headers are counted separately and may exceed4096.",
              "source_provenance": provenance,
              "receipts_sha256": sha(receipts_path), "result_sha256": sha(result_path),
              "guard_receipts_retained": len(receipt_guards),
              "scope": "Actual official responses and independent deterministic source-ranker replay on exposed historical776; fresh execution and full stored content require host and separate actual-store audits. No hidden-data or organizer-rank claim."}
    write(output / "source-audit.json", report)
    write(output / "individual-losses.json", losses)
    encoded = "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in rows).encode()
    (output / "verified-queries.jsonl.gz").write_bytes(gzip.compress(encoded, compresslevel=9, mtime=0))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipts", type=Path, required=True)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(audit(args.receipts, args.result, args.plan, args.upstream, args.output), indent=2))
