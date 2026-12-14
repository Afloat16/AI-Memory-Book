"""Frozen, source-layer batched-guard replay of all776 historical questions.

The original official loader and scorer are used unchanged.  This is not an
official CLI invocation or a native persisted-store evaluation.  Candidate
selection, labels, query IDs and historical scores never enter either ranker.
Only a root-reviewed, committed plan with complete source/data pins can run.
"""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import ExitStack, closing
from copy import deepcopy
from datetime import datetime, timezone
import gzip
import hashlib
import importlib
import importlib.util
import inspect
import json
import math
import os
from pathlib import Path
import sqlite3
import statistics
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
SELF = "benchmarks/amb_sections_batched_replay.py"
RUNTIME_HELPER = "benchmarks/reports/round7-20261213/legal-coverage-guard/full-validation/runtime_identity.py"
RECOVERY = "benchmarks/reports/round8-20261214/official-recovery/reference/"
REFERENCE_SOURCE = "fee80a8d0cc390a18d81fb9b25e6bb345bb0da32"
PROTOCOL = {"dataset": "legalbench-rag", "split": "mini", "documents": 714,
            "queries": 776, "k": 5, "joined_token_budget": 4096,
            "filename_profile": "neutral", "mode": "source-layer-historical-replay"}
GROUPS = {"privacy_qa": 194, "contractnli": 194, "maud": 194, "cuad": 194}
MODULE_TARGETS = {
    "memory_bench": "src/memory_bench/__init__.py",
    "memory_bench.dataset": "src/memory_bench/dataset/__init__.py",
    "memory_bench.memory": "src/memory_bench/memory/__init__.py",
    "memory_bench.models": "src/memory_bench/models.py",
    "memory_bench.utils": "src/memory_bench/utils.py",
    "memory_bench.dataset.base": "src/memory_bench/dataset/base.py",
    "memory_bench.dataset.knowledge": "src/memory_bench/dataset/knowledge.py",
    "memory_bench.dataset.knowledge_data": "src/memory_bench/dataset/knowledge_data.py",
    "memory_bench.memory.base": "src/memory_bench/memory/base.py",
    "memory_bench.memory.ai_memory_book": "src/memory_bench/memory/ai_memory_book.py",
    "memory_bench.memory.ai_memory_book_routed": "src/memory_bench/memory/ai_memory_book_routed.py",
    "memory_bench.memory.ai_memory_book_passage": "src/memory_bench/memory/ai_memory_book_passage.py",
    "memory_bench.memory.ai_memory_book_sections": "src/memory_bench/memory/ai_memory_book_sections.py",
    "memory_bench.memory.ai_memory_book_sections_v2": "src/memory_bench/memory/ai_memory_book_sections_v2.py",
    "memory_bench.memory.ai_memory_book_sections_guard_core": "src/memory_bench/memory/ai_memory_book_sections_guard_core.py",
    "memory_bench.memory.ai_memory_book_sections_optimized_core": "src/memory_bench/memory/ai_memory_book_sections_optimized_core.py",
    "memory_bench.memory.ai_memory_book_sections_batched_core": "src/memory_bench/memory/ai_memory_book_sections_batched_core.py",
}
COUNTS = {"model_inference_calls": 0, "paid_model_calls": 0,
          "official_cli_invocations": 0, "native_store_ingestions": 0}
SCOPE = ("All776 repeatedly exposed historical questions; exact source-layer output and "
         "official-scoring parity only. No new quality, hidden-holdout, official CLI, "
         "persisted-store, latency-comparison or organizer-rank claim.")


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def child(root, relative):
    root = Path(root).resolve()
    require(isinstance(relative, str) and relative and not Path(relative).is_absolute(),
            "Expected a relative pinned path")
    path = (root / relative).resolve()
    require(root in path.parents, "Pinned path escapes its declared root: " + relative)
    return path


def read(path):
    raw = Path(path).read_bytes()
    return json.loads(gzip.decompress(raw) if Path(path).suffix == ".gz" else raw)


def rows(path):
    raw = Path(path).read_bytes()
    if Path(path).suffix == ".gz":
        raw = gzip.decompress(raw)
    return [json.loads(line) for line in raw.splitlines() if line]


def write(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def pinned_files(root, expected, *, verify=True):
    require(isinstance(expected, dict) and expected, "Empty source/evidence pin set")
    observed = {}
    for relative, wanted in sorted(expected.items()):
        require(isinstance(wanted, str) and len(wanted) == 64, "Invalid SHA256 pin: " + relative)
        path = child(root, relative)
        observed[relative] = {"sha256": sha(path), "bytes": path.stat().st_size}
        if verify:
            require(observed[relative]["sha256"] == wanted, "Pinned bytes differ: " + relative)
    return observed


def git_bytes(relative):
    return subprocess.check_output(["git", "-C", str(ROOT), "show", "HEAD:" + relative])


def validate_plan(plan_path):
    plan = read(plan_path)
    require(plan.get("schema") == "ai-memory-book-batched-guard-replay-v1", "Wrong replay schema")
    require(plan.get("draft") is False and plan.get("execution_authorized") is True,
            "Draft/unapproved plan cannot execute")
    require(plan.get("protocol") == PROTOCOL, "Replay protocol changed")
    require(plan.get("limits") == {**COUNTS, "maximum_replays": 1}, "Execution limits changed")
    require(plan.get("reference_source_commit") == REFERENCE_SOURCE, "Frozen reference source changed")
    require(set(plan["benchmark_data_hashes"]) == {
        "legalbench_rag/benchmarks/" + name + ".json" for name in GROUPS},
        "All four original benchmark JSON files must be pinned")
    required = {SELF, RUNTIME_HELPER, "benchmarks/amb_sections_optimized_core.py",
                "benchmarks/amb_sections_batched_core.py", "benchmarks/amb_sections_batched_provider.py",
                "benchmarks/amb_sections_guarded_core.py", "benchmarks/amb_sections_v2_provider.py",
                "benchmarks/amb_sections_provider.py"}
    require(required <= set(plan["source_hashes"]), "Replay/ranker/runtime source closure incomplete")
    for field in ("reference_rows", "guard_reference_rows", "document_receipts", "split_path"):
        relative = plan[field]
        require(relative.startswith(RECOVERY) and relative in plan["evidence_hashes"],
                "Expected exact recovery reference: " + field)
    require(plan.get("require_committed_freeze") is True, "Committed freeze required")
    relative_plan = str(plan_path.resolve().relative_to(ROOT))
    require(git_bytes(relative_plan) == plan_path.read_bytes(), "Plan is not the exact committed freeze")
    for relative, expected in plan["source_hashes"].items():
        require(hashlib.sha256(git_bytes(relative)).hexdigest() == expected,
                "Declared source is not committed at the active freeze: " + relative)
    required_runtime_sources = set(MODULE_TARGETS.values())
    available = set(plan["upstream_source_hashes"]) | set(plan["upstream_setup_hashes"])
    require(required_runtime_sources <= available, "Actual upstream module closure incomplete")
    require(not (set(plan["upstream_source_hashes"]) & set(plan["upstream_setup_hashes"])),
            "Ambiguous upstream source/setup pins")
    require(plan.get("provider_copies"), "Canonical-to-runtime provider mapping required")
    return plan


def source_snapshot(plan, upstream, cache, *, with_core, verify=True):
    result = {
        "project": pinned_files(ROOT, plan["source_hashes"], verify=verify),
        "evidence": pinned_files(ROOT, plan["evidence_hashes"], verify=verify),
        "upstream": pinned_files(upstream, plan["upstream_source_hashes"], verify=verify),
        "upstream_setup": pinned_files(upstream, plan["upstream_setup_hashes"], verify=verify),
        "benchmark_json": pinned_files(cache, plan["benchmark_data_hashes"], verify=verify),
    }
    if verify:
        upstream_files = {**result["upstream"], **result["upstream_setup"]}
        for source, target in plan["provider_copies"].items():
            require(source in result["project"] and target in upstream_files and
                    result["project"][source]["sha256"] == upstream_files[target]["sha256"],
                    "Runtime provider is not the byte-identical canonical copy: " + target)
    if with_core:
        import memory_book
        core = Path(memory_book.__file__).resolve().parent
        result["installed_core"] = pinned_files(core, plan["core_source_hashes"], verify=verify)
        result["installed_core_root"] = str(core)
        observed = {}
        for name, target in MODULE_TARGETS.items():
            module = importlib.import_module(name)
            actual = Path(module.__file__).resolve()
            require(actual == child(upstream, target), "Unexpected loaded module: " + name)
            observed[name] = {"path": str(actual), "sha256": sha(actual)}
        result["loaded_modules"] = observed
    return result


def runtime_snapshot(upstream):
    helper_path = child(ROOT, RUNTIME_HELPER)
    spec = importlib.util.spec_from_file_location("_round9_original_runtime_identity", helper_path)
    require(spec is not None and spec.loader is not None, "Runtime identity helper unavailable")
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    return helper.snapshot(upstream)


def verify_runtime(runtime, plan):
    policy = plan["runtime_policy"]
    require(runtime["memory_book_backend"] == policy["backend"] == "native",
            "Actual native backend required for runtime identity")
    require(runtime["tiktoken_version"] == policy["tiktoken_version"], "Tokenizer version changed")
    require(runtime["encoding"] == policy["encoding"], "Exact tokenizer encoding changed")


def load_originals(plan, cache):
    from memory_bench.dataset.knowledge import LegalBenchRagDataset
    from memory_bench.dataset import knowledge_data
    require(Path(knowledge_data.CACHE).resolve() == cache, "Official cache origin differs")
    require((cache / "legalbench_rag/.complete").is_file(), "Preverified complete corpus required")
    require(knowledge_data.LEGALBENCH_URL == plan["public_corpus"]["url"], "Original loader URL changed")
    dataset = LegalBenchRagDataset()
    require(dataset.TOP == 5 and dataset.MAX_TOKENS == 4096 and dataset.score_type == "recall@5",
            "Official scoring protocol changed")
    documents = dataset.load_documents("mini")
    queries = dataset.load_queries("mini")
    require(len(documents) == 714 and len(queries) == 776, "Original full population differs")
    require(len({doc.id for doc in documents}) == 714 and len({query.id for query in queries}) == 776,
            "Duplicate source/query identity")
    require(all(doc.filename == doc.id + ".txt" and doc.user_id is None for doc in documents),
            "Original neutral document identities differ")
    require(Counter(query.meta["group"] for query in queries) == GROUPS, "Original group sizes differ")
    source_rows = [{"id": doc.id, "sha256": hashlib.sha256(doc.content.encode()).hexdigest(),
                    "characters": len(doc.content)} for doc in documents]
    source_digest = digest(source_rows)
    query_digest = digest({"queries": [query.__dict__ for query in queries],
                           "gold_spans": dataset.suite("mini").spans})
    require(source_digest == plan["corpus_content_receipt_sha256"], "All714 original source bytes/order differ")
    require(query_digest == plan["original_queries_and_gold_sha256"], "All776 original questions/gold/order differ")
    content_receipts = rows(child(ROOT, plan["document_receipts"]))
    require(len(content_receipts) == 714, "Frozen document receipt population differs")
    for doc, source, receipt in zip(documents, source_rows, content_receipts, strict=True):
        require(doc.id == receipt["document_id"] and source["sha256"] == receipt["content_sha256"],
                "Frozen original full-text receipt differs: " + doc.id)
    return dataset, documents, queries, {
        "documents": 714, "queries": 776, "groups": GROUPS,
        "corpus_content_receipt_sha256": source_digest,
        "original_queries_and_gold_sha256": query_digest,
        "neutral_filenames": True, "original_document_receipts_exact": True,
    }


def no_route_receipt():
    return {"adopted_adaptive": False, "reason": "fallback_no_route", "query_terms": [], "query_numbers": [],
            "baseline_spans": [], "adaptive_spans": [], "output_changed_from_v2": False,
            "baseline_query_anchor_count": 0, "omitted_anchor_count": 0,
            "baseline_anchor_counts_by_kind": {}, "omitted_anchor_counts_by_kind": {},
            "query_anchor_occurrences": []}


def hits_from_spans(doc, spans, user_id, Document):
    require(len(spans) <= 5, "More than five original slices")
    seen, hits = [], []
    for a, b in spans:
        require(type(a) is int and type(b) is int and 0 <= a < b <= len(doc.content),
                "Invalid original-source coordinates")
        require(not any(a < y and x < b for x, y in seen), "Overlapping original-source slices")
        seen.append((a, b))
        hit = Document(id=doc.id, content=doc.content[a:b], source_ids=[doc.id], user_id=user_id)
        require(hit.content == doc.content[a:b] and len(hit.content) == b - a,
                "Original-source substring changed")
        hits.append(hit)
    return hits


def summarize(values):
    return {
        "questions": len(values), "score": statistics.mean(row["score"] for row in values),
        "positive_overlap": sum(row["score"] > 0 for row in values),
        "complete_coverage": sum(row["score"] == 1 for row in values),
        "groups": {name: {"questions": sum(row["group"] == name for row in values),
                          "score": statistics.mean(row["score"] for row in values if row["group"] == name)}
                   for name in sorted({row["group"] for row in values})},
    }


def gzip_journal(stack, path):
    raw = stack.enter_context(Path(path).open("xb"))
    return stack.enter_context(gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=9))


def append_journal(stream, row):
    stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode() + b"\n")
    stream.flush()


def run(upstream, cache, output, plan_path):
    upstream, cache, output, plan_path = (p.resolve() for p in (upstream, cache, output, plan_path))
    require(not output.exists(), "Fresh output directory required; preserve prior attempts")
    output.mkdir(parents=True)
    began = time.perf_counter()
    started = datetime.now(timezone.utc).isoformat()
    state = {"stage": "freeze-validation", "completed_queries": 0, "current_query": None}
    runtime_before = None
    source_before = None
    plan = None
    plan_digest = sha(plan_path)
    source_commit = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    write(output / "execution-started.json",
          {"started_at_utc": started, "source_commit": source_commit, "plan_sha256": plan_digest,
           "argv": sys.argv, "upstream": str(upstream), "cache": str(cache), "output": str(output),
           "scope": SCOPE, "limits": COUNTS})
    try:
        plan = validate_plan(plan_path)
        with (output / "plan.json").open("xb") as stream:
            stream.write(plan_path.read_bytes())
        require(os.environ.get("AMB_LEGALBENCH_NAMES") is None, "Neutral filenames require unset override")
        require(os.environ.get("HINDSIGHT_EVAL_KNOWLEDGE_CACHE") is None,
                "Undeclared alternate corpus cache override")
        require(os.environ.get("AI_MEMORY_BOOK_REPO") is None, "Undeclared core-source override")
        existing_cache = os.environ.get("AMB_KNOWLEDGE_CACHE")
        require(existing_cache is None or Path(existing_cache).resolve() == cache,
                "Caller and --cache disagree")
        os.environ["AMB_KNOWLEDGE_CACHE"] = str(cache)
        require((cache / "legalbench_rag/.complete").is_file(),
                "Complete original cache missing; replay must not trigger a download/rebuild")
        source_snapshot(plan, upstream, cache, with_core=False)
        sys.path.insert(0, str(upstream / "src"))
        from memory_bench.memory import ai_memory_book_sections_guard_core as frozen
        from memory_bench.memory import ai_memory_book_sections_batched_core as optimized
        from memory_bench.memory.ai_memory_book import _project
        from memory_bench.models import Document
        from memory_bench.utils import count_tokens
        from memory_book.token_budget import TokenCounter
        require(frozen.POLICY == optimized.POLICY == "guard-frontload-150" and
                optimized.IMPLEMENTATION == "shared-ranking-batched-anchors-v1", "Undeclared candidate policy")
        state["stage"] = "runtime-and-original-inputs"
        source_before = source_snapshot(plan, upstream, cache, with_core=True)
        runtime_before = runtime_snapshot(upstream)
        verify_runtime(runtime_before, plan)
        write(output / "sources-before.json", source_before)
        write(output / "runtime-before.json", runtime_before)
        dataset, documents, queries, inputs_before = load_originals(plan, cache)
        require(Path(inspect.getsourcefile(dataset.score_retrieval)).resolve() ==
                child(upstream, "src/memory_bench/dataset/knowledge.py"), "Wrong loaded official scorer")
        write(output / "inputs-before.json", inputs_before)
        references = rows(child(ROOT, plan["reference_rows"]))
        guard_references = rows(child(ROOT, plan["guard_reference_rows"]))
        require([row["id"] for row in references] == [query.id for query in queries] ==
                [row["id"] for row in guard_references], "Frozen query order/population differs")
        require(len(references) == len(guard_references) == 776, "Incomplete frozen references")
        development_ids = set(read(child(ROOT, plan["split_path"]))["dev_query_ids"])
        require(len(development_ids) == 267 and development_ids <= {query.id for query in queries},
                "Frozen development partition differs")
        counter, last_index, completed, guards = TokenCounter("cl100k_base"), None, [], []
        state["stage"] = "paired-source-replay"
        replay_start = time.perf_counter()
        with ExitStack() as stack:
            row_log = gzip_journal(stack, output / "queries.jsonl.gz")
            guard_log = gzip_journal(stack, output / "guard-decisions.jsonl.gz")
            db = stack.enter_context(closing(sqlite3.connect(":memory:")))
            db.execute("CREATE VIRTUAL TABLE works USING fts5(heading,body,scope UNINDEXED,tokenize='unicode61')")
            db.executemany("INSERT INTO works(rowid,heading,body,scope) VALUES(?,?,?,?)",
                           ((i, doc.content[:4096], doc.content, _project(doc.user_id))
                            for i, doc in enumerate(documents, 1)))
            for number, (query, reference, guard_reference) in enumerate(
                    zip(queries, references, guard_references, strict=True), 1):
                state["current_query"] = {"position": number, "id": query.id, "stage": "routing",
                                          "reference": reference}
                source, question = frozen.previous._parts(query.query)
                route = frozen.previous._route(db, source, _project(query.user_id))
                require(route == reference["route"], "Source route differs: " + query.id)
                spans, receipt, hits = [], no_route_receipt(), []
                if route is not None:
                    require(type(route) is int and 1 <= route <= len(documents), "Invalid route")
                    doc = documents[route - 1]
                    require(doc.user_id == query.user_id, "Cross-caller source route")
                    # Match the provider's bounded one-source cache. No query/result cache.
                    if last_index is None or last_index[0] != route:
                        last_index = (route, frozen.previous._index(doc.content, counter))
                    index = last_index[1]
                    state["current_query"]["stage"] = "frozen-ranker"
                    expected_spans, expected_receipt = frozen.windows(doc.content, index, question, 5, 4096, counter)
                    state["current_query"].update(frozen_spans=expected_spans, frozen_guard=expected_receipt)
                    require([list(span) for span in expected_spans] == reference["spans"] and
                            {"id": query.id, "route": route, **expected_receipt} == guard_reference,
                            "Frozen control does not reproduce history: " + query.id)
                    state["current_query"]["stage"] = "optimized-ranker"
                    spans, receipt = optimized.windows(doc.content, index, question, 5, 4096, counter)
                    state["current_query"].update(optimized_spans=spans, optimized_guard=receipt)
                    require((spans, receipt) == (expected_spans, expected_receipt),
                            "Optimized complete spans/guard differ: " + query.id)
                    hits = hits_from_spans(doc, spans, query.user_id, Document)
                    require(all(frozen.contained(anchor["start"], anchor["end"], spans)
                                for anchor in receipt["query_anchor_occurrences"]),
                            "Protected original-source occurrence lost: " + query.id)
                guard_row = {"id": query.id, "route": route, **receipt}
                require(guard_row == guard_reference, "Complete frozen guard receipt differs: " + query.id)
                state["current_query"]["stage"] = "official-score-and-token-verification"
                joined = "\n\n".join(hit.content for hit in hits)
                token_count = counter.count(joined)
                require(token_count == count_tokens(joined) == reference["tokens"] and token_count <= 4096,
                        "Original joined-token count/limit differs: " + query.id)
                require(len(hits) <= 5, "Result count exceeds frozen caller limit")
                # Official scorer mutates query.meta.  Keep the source query identity pristine.
                correct, reason, score = dataset.score_retrieval(deepcopy(query), hits)
                require(type(correct) is bool and math.isfinite(score) and 0 <= score <= 1,
                        "Invalid official scorer result")
                row = {"id": query.id, "group": query.meta["group"], "score": score, "correct": correct,
                       "route": route, "spans": [list(span) for span in spans], "tokens": token_count, "reason": reason}
                state["current_query"]["actual_row"] = row
                require(row == reference, "Exact official scored row differs: " + query.id)
                append_journal(row_log, row)
                append_journal(guard_log, guard_row)
                completed.append(row)
                guards.append(guard_row)
                state["completed_queries"] = number
                if number % 100 == 0:
                    print(json.dumps({"stage": state["stage"], "completed": number, "total": 776}), flush=True)
        replay_seconds = time.perf_counter() - replay_start
        state["current_query"] = None
        state["stage"] = "post-run-source-runtime-input-validation"
        source_after = source_snapshot(plan, upstream, cache, with_core=True, verify=False)
        runtime_after = runtime_snapshot(upstream)
        write(output / "sources-after.json", source_after)
        write(output / "runtime-after.json", runtime_after)
        _, _, _, inputs_after = load_originals(plan, cache)
        write(output / "inputs-after.json", inputs_after)
        require(source_before == source_after, "Source/core/benchmark bytes changed during replay")
        require(runtime_before == runtime_after, "Actual runtime/tokenizer/scorer changed during replay")
        require(inputs_before == inputs_after, "Original corpus/question/gold changed during replay")
        require(sha(plan_path) == plan_digest, "Plan changed during replay")
        require(rows(output / "queries.jsonl.gz") == references and
                rows(output / "guard-decisions.jsonl.gz") == guard_references,
                "Persisted full replay journals differ from frozen references")
        partitions = {
            "all776": summarize(completed),
            "development267": summarize([row for row in completed if row["id"] in development_ids]),
            "historical509": summarize([row for row in completed if row["id"] not in development_ids]),
        }
        result = {"schema": "ai-memory-book-batched-guard-replay-result-v1",
                  "status": "PASS_ALL776_EXACT_SOURCE_REPLAY", "source_commit": source_commit,
                  "plan_sha256": plan_digest, "completed_queries": 776,
                  "exact_frozen_control_spans_and_guards": True,
                  "exact_optimized_spans_and_guards": True,
                  "candidate_implementation": optimized.IMPLEMENTATION, "exact_original_official_scored_rows": True,
                  "all_original_source_slices_verified": True, "source_runtime_inputs_unchanged": True,
                  "joined_token_max": max(row["tokens"] for row in completed),
                  "partitions": partitions, "guard_decisions": dict(Counter(
                      "adopted" if row["adopted_adaptive"] else "fallback" for row in guards)),
                  "protected_occurrences": sum(row["baseline_query_anchor_count"] for row in guards),
                  "execution_seconds": time.perf_counter() - began,
                  "paired_replay_loop_seconds": replay_seconds,
                  "completed_at_utc": datetime.now(timezone.utc).isoformat(),
                  **COUNTS, "official_scorer_calls": len(completed), "scope": SCOPE,
                  "timing_note": "Wall-clock execution record only; no arm-level or speedup claim.",
                  "result_files": {name: {"sha256": sha(output / name), "bytes": (output / name).stat().st_size}
                                   for name in ("queries.jsonl.gz", "guard-decisions.jsonl.gz")}}
        write(output / "summary.json", result)
        state["stage"] = "complete"
        print(json.dumps(result, indent=2), flush=True)
        return result
    except BaseException as error:
        if state["current_query"] is not None:
            write(output / "failed-query.json", state["current_query"])
        if runtime_before is not None and not (output / "runtime-after.json").exists():
            try:
                write(output / "runtime-after-failure.json", runtime_snapshot(upstream))
            except BaseException as snapshot_error:
                write(output / "postfailure-runtime-error.json",
                      {"type": type(snapshot_error).__name__, "message": str(snapshot_error)})
        if source_before is not None and not (output / "sources-after.json").exists():
            try:
                write(output / "sources-after-failure.json",
                      source_snapshot(plan, upstream, cache, with_core=True, verify=False))
            except BaseException as snapshot_error:
                write(output / "postfailure-source-error.json",
                      {"type": type(snapshot_error).__name__, "message": str(snapshot_error)})
        failure = {"status": "STOP_REPLAY_FAILURE_NO_RETUNING", "source_commit": source_commit,
                   "plan_sha256": plan_digest, "stage": state["stage"],
                   "completed_queries": state["completed_queries"],
                   "error_type": type(error).__name__, "message": str(error),
                   "traceback": traceback.format_exc(), "failed_at_utc": datetime.now(timezone.utc).isoformat(),
                   "execution_seconds": time.perf_counter() - began, **COUNTS, "scope": SCOPE,
                   "partial_files": {name: {"sha256": sha(output / name), "bytes": (output / name).stat().st_size}
                                     for name in ("queries.jsonl.gz", "guard-decisions.jsonl.gz")
                                     if (output / name).is_file()}}
        write(output / "failure.json", failure)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    run(args.upstream, args.cache, args.output, args.plan)


if __name__ == "__main__":
    main()
