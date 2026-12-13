"""Independently audit full saved outputs against complete original source.

No routing, window selection, guard execution, official scoring or model calls.
Run only after the separately authorized full process has finished.
"""
from __future__ import annotations

import argparse
import ast
from collections import Counter, defaultdict
from datetime import datetime, timezone
import gzip
import hashlib
import importlib.metadata
import inspect
import json
import math
import os
from pathlib import Path
import platform
import re
import sqlite3
import subprocess
import sys

from benchmarks import amb_sections_v2_provider as v2
import memory_bench
from memory_bench.dataset import get_dataset
from memory_book import _native, _text_backend, token_budget
from memory_book.token_budget import TokenCounter
import tiktoken

HERE = Path(__file__).resolve().parent
FULL = HERE.parent
GUARD = FULL.parent
ROOT = GUARD.parents[3]
POLICY = "guard-frontload-150"
EXPECTED_PLAN = "6faa8b6d65bdba2013b3966d059f7e0534551e1ac213ebcff4c9f276c08dc6f5"
EXPECTED_SOURCE_COMMIT = "4b7108b0dbcbe7a7f51d8e10c3f9cd24590a580e"
NUMBER = re.compile(r"(?<!\w)\d+(?:[.,]\d+)*(?:%)?(?!\w)")
EPS = 1e-12


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return json.loads(Path(path).read_bytes())


def rows(path):
    return [json.loads(line) for line in gzip.decompress(Path(path).read_bytes()).splitlines()]


def canonical_sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def contained(start, end, spans):
    return any(left <= start and end <= right for left, right in spans)


def original_anchors(text, question, baseline_spans):
    """Reuse pinned lexical normalization, never guard matching/containment."""
    wanted = set(v2._words(question))
    numbers = set(NUMBER.findall(question))
    matches = []
    for match in v2.baseline._WORD.finditer(text):
        if contained(match.start(), match.end(), baseline_spans):
            for word in sorted(set(v2._words(match.group())) & wanted):
                matches.append({"start": match.start(), "end": match.end(), "kind": "query_term", "value": word})
    for match in NUMBER.finditer(text):
        if match.group() in numbers and contained(match.start(), match.end(), baseline_spans):
            matches.append({"start": match.start(), "end": match.end(), "kind": "query_number", "value": match.group()})
    matches.sort(key=lambda item: (item["start"], item["end"], item["kind"], item["value"]))
    return matches, sorted(wanted), sorted(numbers)


def removed_characters(before, after):
    removed = 0
    for left, right in before:
        segments = [(left, right)]
        for a, b in after:
            next_segments = []
            for x, y in segments:
                if b <= x or a >= y:
                    next_segments.append((x, y))
                else:
                    if x < a:
                        next_segments.append((x, a))
                    if b < y:
                        next_segments.append((b, y))
            segments = next_segments
        removed += sum(y - x for x, y in segments)
    return removed


def verify_pins(plan):
    checked = {}
    for label, base, key in (
        ("project_source", ROOT, "source_hashes"),
        ("evidence", ROOT, "evidence_hashes"),
        ("upstream_source", Path(plan["upstream_source_root"]), "upstream_source_hashes"),
        ("upstream_setup", Path(plan["upstream_source_root"]), "upstream_setup_modified_sha256"),
        ("benchmark_data", Path(plan["data_cache_root"]), "benchmark_data_hashes"),
    ):
        for relative, expected in plan[key].items():
            require(sha(base / relative) == expected, "Frozen input changed: " + relative)
            checked[label + ":" + relative] = expected
    require(Path(memory_bench.__file__).resolve().parents[2] == Path(plan["upstream_source_root"]).resolve(), "Different loaded upstream package")
    require(Path(os.environ["AMB_KNOWLEDGE_CACHE"]).resolve() == Path(plan["data_cache_root"]).resolve(), "Different corpus cache")
    require(os.environ.get("AMB_LEGALBENCH_NAMES") is None, "Neutral filename override must remain unset")
    return checked


def verify_runtime(expected, counter, dataset):
    require(sys.version == expected["python"] and str(Path(sys.executable).resolve()) == expected["python_executable"], "Different Python interpreter")
    require(platform.platform() == expected["platform"] and sqlite3.sqlite_version == expected["sqlite_version"], "Different platform/SQLite")
    require(_text_backend.BACKEND_NAME == expected["memory_book_backend"] == "native", "Different actual backend")
    require(_text_backend.REQUESTED_BACKEND == expected["requested_backend"], "Different requested backend")
    require(importlib.metadata.version("tiktoken") == expected["tiktoken_version"], "Different tokenizer version")
    for path, identity in expected["runtime_files"].items():
        require(sha(path) == identity["sha256"] and Path(path).stat().st_size == identity["bytes"], "Runtime file changed: " + path)
    for module in (_native, _text_backend, token_budget, tiktoken.core):
        require(str(Path(module.__file__).resolve()) in expected["runtime_files"], "Loaded module is not the frozen runtime file")
    encoding = counter.encoding
    digest = hashlib.sha256()
    for token, rank in sorted(encoding._mergeable_ranks.items()):
        digest.update(len(token).to_bytes(4, "big"))
        digest.update(token)
        digest.update(rank.to_bytes(4, "big"))
    identity = expected["encoding"]
    require(encoding.name == identity["name"] and len(encoding._mergeable_ranks) == identity["mergeable_token_count"], "Encoding identity changed")
    require(digest.hexdigest() == identity["mergeable_ranks_sha256"], "Actual merge table changed")
    require(hashlib.sha256(encoding._pat_str.encode()).hexdigest() == identity["pattern_sha256"], "Actual token pattern changed")
    require(encoding._special_tokens == identity["special_tokens"], "Actual special tokens changed")
    scorer = expected["official_scorer"]
    require(type(dataset).__name__ == scorer["class"] and dataset.TOP == 5 and dataset.MAX_TOKENS == 4096, "Official protocol identity changed")
    require(str(Path(inspect.getsourcefile(dataset.score_retrieval)).resolve()) == scorer["path"], "Loaded scorer source differs")
    source = Path(scorer["path"]).read_text()
    klass = next(node for node in ast.parse(source).body if isinstance(node, ast.ClassDef) and node.name == scorer["class"])
    method = next(node for node in klass.body if isinstance(node, ast.FunctionDef) and node.name == scorer["method"])
    require(sha(scorer["path"]) == scorer["file_sha256"], "Scorer file differs")
    require(hashlib.sha256(ast.get_source_segment(source, method).encode()).hexdigest() == scorer["method_ast_source_sha256"], "Scorer method differs")


def metrics(values):
    import statistics
    groups = defaultdict(list)
    for row in values:
        require(type(row["score"]) in (int, float) and math.isfinite(row["score"]) and 0 <= row["score"] <= 1, "Invalid saved score")
        groups[row["group"]].append(row["score"])
    return {"questions": len(values), "score": statistics.mean(row["score"] for row in values),
            "groups": {group: {"questions": len(scores), "score": statistics.mean(scores)} for group, scores in groups.items()},
            "positive_overlap": sum(row["correct"] for row in values),
            "complete_coverage": sum(row["score"] == 1 for row in values),
            "max_tokens": max(row["tokens"] for row in values)}


def paired(actual, baseline):
    import statistics
    deltas = [a["score"] - b["score"] for a, b in zip(actual, baseline, strict=True)]
    return {"wins": sum(delta > EPS for delta in deltas), "losses": sum(delta < -EPS for delta in deltas),
            "ties": sum(abs(delta) <= EPS for delta in deltas), "mean_delta": statistics.mean(deltas)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", required=True, type=Path)
    args = parser.parse_args()
    require(not (HERE / "audit.json").exists() and not (HERE / "source-checks.jsonl.gz").exists(), "Fresh independent audit outputs required")
    require((args.results / "summary.json").is_file(), "Completed full summary must exist before auditing")
    plan = load(FULL / "plan.json")
    require(sha(FULL / "plan.json") == EXPECTED_PLAN and (FULL / "PLAN-SHA256").read_text().split()[0] == EXPECTED_PLAN, "Frozen full plan changed")
    require(plan["policies"] == [POLICY], "Different candidate family")
    published = subprocess.run(["git", "show", EXPECTED_SOURCE_COMMIT + ":" + str((FULL / "plan.json").relative_to(ROOT))], cwd=ROOT, check=True, capture_output=True).stdout
    require(hashlib.sha256(published).hexdigest() == EXPECTED_PLAN, "Published source commit does not contain frozen full plan")
    source_digest = sha(Path(__file__))
    pin_checks = verify_pins(plan)
    result_paths = ["summary.json", "started.json", "baseline-parity.json", "runtime-before.json", "runtime-after.json",
                    "baseline/queries.jsonl.gz", "baseline/summary.json", POLICY + "/queries.jsonl.gz",
                    POLICY + "/guard-decisions.jsonl.gz", POLICY + "/losses.json", POLICY + "/summary.json"]
    output_pins = {relative: sha(args.results / relative) for relative in result_paths}
    result = load(args.results / "summary.json")
    require(result["plan_sha256"] == EXPECTED_PLAN and result["policy"] == POLICY, "Full result identity differs")
    require(result["source_data_and_runtime_unchanged"] and result["baseline_all776_exact_parity_before_candidate"] and result["development267_candidate_and_baseline_all_fields_match_prior"], "Run completion identity failed")
    require(not result["promotion_authorized"] and not result["official_cli_and_native_store_validated"], "Source replay cannot authorize promotion or claim store/CLI validation")
    started = load(args.results / "started.json")
    require(started["plan_sha256"] == started["authorized_plan_sha256"] == EXPECTED_PLAN, "Start authorization identity differs")
    parity = load(args.results / "baseline-parity.json")
    require(parity["all776_all_fields_exact"] and not parity["mismatches"] and parity["candidate_not_started_at_gate"], "Baseline-before-candidate receipt differs")
    runtime = load(FULL / "runtime-expected.json")
    require(runtime == load(args.results / "runtime-before.json") == load(args.results / "runtime-after.json"), "Full runtime receipts changed")
    counter = TokenCounter("cl100k_base")
    dataset = get_dataset("legalbench-rag")
    verify_runtime(runtime, counter, dataset)
    documents = dataset.load_documents("mini")
    queries = dataset.load_queries("mini")
    require(len(documents) == 714 and len(queries) == 776 and len({q.id for q in queries}) == 776, "Original cohort differs")
    require(all(doc.filename == doc.id + ".txt" for doc in documents), "Non-neutral original filenames")
    expected_documents = {row["document_id"]: row["content_sha256"] for row in map(json.loads, (ROOT / plan["document_receipts"]).read_text().splitlines())}
    original_hashes = {doc.id: hashlib.sha256(doc.content.encode()).hexdigest() for doc in documents}
    require(original_hashes == expected_documents and len(original_hashes) == 714, "Original714 document bytes differ")
    baseline = rows(args.results / "baseline/queries.jsonl.gz")
    historical = rows(ROOT / plan["historical_full_rows"])
    actual = rows(args.results / POLICY / "queries.jsonl.gz")
    receipts = rows(args.results / POLICY / "guard-decisions.jsonl.gz")
    require(len(baseline) == len(historical) == len(actual) == len(receipts) == 776 and baseline == historical, "All776 exact baseline parity differs")
    require([q.id for q in queries] == [row["id"] for row in baseline] == [row["id"] for row in actual] == [row["id"] for row in receipts], "Full population/order differs")
    require(Counter(row["group"] for row in baseline) == plan["group_query_counts"] == {group: 194 for group in ("privacy_qa", "contractnli", "maud", "cuad")}, "Four-group population differs")
    dev_ids = set(load(ROOT / plan["split_path"])["dev_query_ids"])
    require(len(dev_ids) == 267, "Development membership differs")
    require([row for row in baseline if row["id"] in dev_ids] == rows(GUARD / "development/baseline/queries.jsonl.gz"), "Development baseline fields differ")
    require([row for row in actual if row["id"] in dev_ids] == rows(GUARD / "development" / POLICY / "queries.jsonl.gz"), "Development selected-policy fields differ")
    token_cache = {}

    def tokens_for(route, spans):
        require(len(spans) <= 5, "More than five original excerpts")
        if route is None:
            require(not spans, "Unrouted output contains spans")
            return 0
        require(type(route) is int and 1 <= route <= len(documents), "Invalid original route index")
        text = documents[route - 1].content
        require(all(type(left) is int and type(right) is int and 0 <= left < right <= len(text) for left, right in spans), "Invalid original-source interval")
        ordered = sorted(spans)
        require(all(right <= next_left for (_, right), (next_left, _) in zip(ordered, ordered[1:])), "Overlapping original-source intervals")
        key = (route, tuple(tuple(span) for span in spans))
        if key not in token_cache:
            token_cache[key] = counter.count("\n\n".join(text[left:right] for left, right in spans))
        require(token_cache[key] <= 4096, "Actual joined token budget exceeded")
        return token_cache[key]

    per_query = []
    loss_details = []
    reasons = Counter()
    kinds = Counter()
    omitted_kinds = Counter()
    adopted_count = changed_count = final_missing = numeric_queries = 0
    for number, (query, base, row, receipt) in enumerate(zip(queries, baseline, actual, receipts, strict=True), 1):
        require(row["route"] == base["route"] == receipt["route"] and row["group"] == base["group"] == query.meta["group"], "Source route/group differs")
        require(receipt["baseline_spans"] == base["spans"], "Guard internal baseline receipt differs")
        if base["route"] is None:
            expected, terms, numbers = [], [], []
            source_hash = None
        else:
            document = documents[base["route"] - 1]
            require(document.user_id == query.user_id, "Cross-scope saved route")
            _, question = v2._parts(query.query)
            expected, terms, numbers = original_anchors(document.content, question, base["spans"])
            source_hash = original_hashes[document.id]
        actual_anchor_list = [{key: anchor[key] for key in ("start", "end", "kind", "value")} for anchor in receipt["query_anchor_occurrences"]]
        require(actual_anchor_list == expected and receipt["query_terms"] == terms and receipt["query_numbers"] == numbers, "Complete original-source anchor universe differs")
        omitted = [anchor for anchor in expected if not contained(anchor["start"], anchor["end"], receipt["adaptive_spans"])]
        adopt = bool(expected) and not omitted
        reason = ("fallback_no_route" if base["route"] is None else "fallback_no_baseline_query_anchors" if not expected else
                  "fallback_missing_baseline_query_anchors" if omitted else "adopt_all_baseline_query_anchors_preserved")
        require(receipt["adopted_adaptive"] == adopt and receipt["reason"] == reason, "Adoption/fallback condition differs")
        require(row["spans"] == (receipt["adaptive_spans"] if adopt else base["spans"]), "Final output is not one complete chosen allocation")
        require(all(anchor["retained"] == contained(anchor["start"], anchor["end"], receipt["adaptive_spans"]) for anchor in receipt["query_anchor_occurrences"]), "Recorded retention flags differ")
        counts = Counter(anchor["kind"] for anchor in expected)
        missing_counts = Counter(anchor["kind"] for anchor in omitted)
        require(len(expected) == receipt["baseline_query_anchor_count"] and len(omitted) == receipt["omitted_anchor_count"], "Occurrence counts differ")
        require(dict(counts) == receipt["baseline_anchor_counts_by_kind"] and dict(missing_counts) == receipt["omitted_anchor_counts_by_kind"], "Occurrence kind counts differ")
        missing_final = sum(not contained(anchor["start"], anchor["end"], row["spans"]) for anchor in expected)
        require(missing_final == 0, "Final output omitted protected original occurrence")
        base_tokens = tokens_for(base["route"], base["spans"])
        adaptive_tokens = tokens_for(row["route"], receipt["adaptive_spans"])
        final_tokens = tokens_for(row["route"], row["spans"])
        require(base_tokens == base["tokens"] and final_tokens == row["tokens"], "Recorded tokens differ from actual joined original excerpts")
        changed = row["spans"] != base["spans"]
        require(receipt["output_changed_from_v2"] == changed, "Changed-output flag differs")
        if not changed:
            require(row == base, "Identical source output has a different saved official outcome")
        reasons[reason] += 1
        kinds.update(counts)
        omitted_kinds.update(missing_counts)
        adopted_count += adopt
        changed_count += changed
        final_missing += missing_final
        numeric_queries += bool(counts["query_number"])
        delta = row["score"] - base["score"]
        audit_row = {"position": number - 1, "id": row["id"], "group": row["group"], "partition": "development267" if row["id"] in dev_ids else "historical509",
                     "route": row["route"], "source_content_sha256": source_hash,
                     "reconstructed_anchors_sha256": canonical_sha(expected), "anchor_counts_by_kind": dict(counts),
                     "adaptive_omitted_counts_by_kind": dict(missing_counts), "final_omitted_count": missing_final,
                     "adopted": adopt, "reason": reason, "output_changed": changed,
                     "baseline_actual_tokens": base_tokens, "adaptive_actual_tokens": adaptive_tokens, "final_actual_tokens": final_tokens,
                     "score_delta_from_saved_rows": delta, "baseline_source_characters_removed": removed_characters(base["spans"], row["spans"])}
        per_query.append(audit_row)
        if delta < -EPS:
            loss_details.append({**audit_row, "baseline_score": base["score"], "candidate_score": row["score"],
                                 "baseline_spans": base["spans"], "candidate_spans": row["spans"],
                                 "interpretation_limit": "Protected query occurrences survive; this does not establish preservation of all relevant evidence. Scores are archived official outcomes, not recomputed here."})
        if number % 200 == 0:
            print(json.dumps({"source_audit_completed": number, "of": 776, "retrieval_calls": 0, "scoring_calls": 0}), flush=True)
    guard = {"decisions": 776, "adopted": adopted_count, "fallbacks": 776 - adopted_count, "changed_from_v2": changed_count,
             "reasons": dict(reasons), "baseline_anchor_counts_by_kind": dict(kinds), "adaptive_omitted_anchor_counts_by_kind": dict(omitted_kinds),
             "final_output_omitted_baseline_anchor_count": final_missing}
    require(guard == result["guard"], "Guard aggregate differs from complete original-source reconstruction")
    partitions = {}
    for name, predicate in (("all776", lambda row: True), ("development267", lambda row: row["id"] in dev_ids), ("historical509", lambda row: row["id"] not in dev_ids)):
        before = [row for row in baseline if predicate(row)]
        after = [row for row in actual if predicate(row)]
        partitions[name] = {"baseline": metrics(before), "historical_v2": metrics(before), "candidate": metrics(after), "paired_vs_v2": paired(after, before)}
    require(partitions["all776"]["candidate"]["questions"] == 776 and partitions["development267"]["candidate"]["questions"] == 267 and partitions["historical509"]["candidate"]["questions"] == 509, "Partition population differs")
    require(partitions == result["partitions"], "Independent aggregate outcomes differ")
    require(partitions["all776"]["historical_v2"]["score"] == plan["historical_full_score"] and partitions["historical509"]["historical_v2"]["score"] == plan["historical509_score"], "Historical reference scores differ")
    whole, other = partitions["all776"], partitions["historical509"]
    gates = {}
    for label, reference in (("fresh", "baseline"), ("historical", "historical_v2")):
        gates["full_strictly_above_" + label + "_v2"] = whole["candidate"]["score"] > whole[reference]["score"] + EPS
        gates["all_four_groups_nonregressing_vs_" + label] = all(values["score"] >= whole[reference]["groups"][group]["score"] - EPS for group, values in whole["candidate"]["groups"].items())
        gates["historical509_nonregressing_vs_" + label] = other["candidate"]["score"] >= other[reference]["score"] - EPS
    require(gates == result["gates"] and all(gates.values()) == result["historical_regression_gate_passed"], "Frozen gate decision differs")
    expected_status = "PASS_HISTORICAL_REGRESSION_WAIT_SEPARATE_OFFICIAL_STORE_CLI_VALIDATION" if all(gates.values()) else "STOP_FULL_HISTORICAL_REGRESSION_FAILED_NO_RETUNING"
    require(result["status"] == expected_status, "Reported status differs from fixed gates")
    exact_losses = [{"id": row["id"], "group": row["group"], "partition": "development267" if row["id"] in dev_ids else "historical509",
                     "delta": row["score"] - base["score"], "baseline": base, "candidate": row}
                    for row, base in zip(actual, baseline, strict=True) if row["score"] < base["score"] - EPS]
    require(exact_losses == load(args.results / POLICY / "losses.json") and len(exact_losses) == len(loss_details) == result["individual_loss_count"], "All-loss accounting differs")
    require(pin_checks == verify_pins(plan), "Frozen source/data changed during audit")
    verify_runtime(runtime, counter, dataset)
    require(output_pins == {relative: sha(args.results / relative) for relative in result_paths}, "Full result changed during audit")
    require(sha(FULL / "plan.json") == EXPECTED_PLAN and sha(Path(__file__)) == source_digest, "Plan or auditor source changed during audit")
    checks_path = HERE / "source-checks.jsonl.gz"
    with checks_path.open("xb") as raw:
        with gzip.GzipFile(fileobj=raw, filename="", mode="wb", mtime=0) as compressed:
            for row in per_query:
                compressed.write((json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n").encode())
    audit = {"schema": 1, "status": "PASS_INDEPENDENT_FULL_ORIGINAL_SOURCE_AND_FROZEN_GATE_AUDIT",
             "completed_at_utc": datetime.now(timezone.utc).isoformat(), "auditor_source_sha256": source_digest,
             "published_source_commit": EXPECTED_SOURCE_COMMIT, "full_plan_sha256": EXPECTED_PLAN,
             "input_result_hashes": output_pins, "source_data_pins_verified": pin_checks,
             "actual_runtime_files_verified": len(runtime["runtime_files"]), "actual_token_encoding_verified": runtime["encoding"],
             "original_documents_verified": 714, "full_rows_verified": 776, "baseline_all_fields_exact": True,
             "development267_all_fields_exact": True, "numeric_anchor_question_count": numeric_queries,
             "protected_occurrence_count_semantics": "Per-query original-source occurrence records, not globally deduplicated positions.",
             "guard": guard, "partitions": partitions, "gates": gates, "candidate_gate_passed": all(gates.values()),
             "candidate_status": result["status"], "all_losses": loss_details,
             "loss_count": len(loss_details), "per_query_source_checks_sha256": sha(checks_path),
             "actual_token_limits": {"baseline_max": max(row["baseline_actual_tokens"] for row in per_query),
                                     "adaptive_max": max(row["adaptive_actual_tokens"] for row in per_query),
                                     "final_max": max(row["final_actual_tokens"] for row in per_query), "limit": 4096, "max_excerpts": 5},
             "retrieval_calls": 0, "window_selection_calls": 0, "guard_calls": 0, "official_scoring_calls": 0, "model_inference_calls": 0,
             "score_scope": "All saved official scores are bound and independently aggregated; gold coverage scores are not recomputed by this source audit.",
             "exposure": plan["exposure"], "promotion_authorized": False,
             "official_cli_and_native_store_validated": False,
             "interpretation": "Complete original-source anchors, exact chosen allocations, actual token counts and fixed outcome gates verified. Query-anchor protection does not guarantee per-query score nonregression. A historical regression pass still requires separately frozen provider/store and official CLI validation."}
    with (HERE / "audit.json").open("x") as stream:
        json.dump(audit, stream, indent=2)
        stream.write("\n")
    print(json.dumps({key: audit[key] for key in ("status", "candidate_gate_passed", "candidate_status", "guard", "loss_count", "numeric_anchor_question_count", "actual_token_limits")}, indent=2), flush=True)


if __name__ == "__main__":
    main()
