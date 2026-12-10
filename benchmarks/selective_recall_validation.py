"""Frozen, authored retrieval holdout; no LLM and no official ranking.

Gold ranges are consumed only by this scorer, never by the retrieval call.
The scorer authenticates returned characters against original messages and a
pre-retrieval page snapshot. An offline audit can repeat scoring without loading
any candidate. All outcomes, including exceptions, retain their denominators.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import importlib
import json
from pathlib import Path
import platform
import sqlite3
import sys
import traceback


VERSION = "selective-recall-holdout-audit-v1"
FIXTURE_SHA256 = "a24e2b4d8c951bc3836097e2cb7f5a0cee8cbd3e9987ce67f67cd2329e2be9cd"
CANDIDATE_SHA256 = "a5eeb92fc36121ed1c4a094f645cfe7b048c36917e2563257cfb3bad587332eb"
PARAMETERS_SHA256 = "6050a15a16274d37965843128adb5232917f9b610f1c2e058da0bcc6010eba25"
METHODS = ("native", "v1", "guarded")
ROOT = Path(__file__).resolve().parents[1]


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, sort_keys=True)
        stream.write("\n")


def unique(rows, key):
    result = {row[key]: row for row in rows}
    require(len(result) == len(rows), f"duplicate {key}")
    return result


def corpus(fixture):
    """Independently map message coordinates into the documented turn format."""
    require(fixture["schema"] == "selective-recall-synthetic-holdout-v1", "fixture schema")
    sources = unique(fixture["sources"], "session_id")
    units = unique(fixture["units"], "id")
    cases = unique(fixture["cases"], "id")
    require(len(fixture["ingestion_order"]) == len(sources)
            and set(fixture["ingestion_order"]) == set(sources), "ingestion order")
    turns, messages = {}, {}
    for sid, source in sources.items():
        groups, group = [], []
        for index, message in enumerate(source["messages"]):
            require(message["role"] in {"user", "assistant", "tool"}, "unsupported role")
            if message["role"] == "user" and group:
                groups.append(group)
                group = []
            group.append((index, message))
        if group:
            groups.append(group)
        for turn_index, group in enumerate(groups):
            text = ""
            for index, message in group:
                if text:
                    text += "\n\n"
                text += message["role"].upper() + ": "
                start = len(text)
                text += message["content"]
                messages[(sid, index)] = {
                    "turn": turn_index, "start": start, "end": len(text),
                    "content": message["content"], "project": source["project"]}
            turns[(sid, turn_index)] = {
                "text": text, "indices": [i for i, _ in group], "source": source}
    for unit in units.values():
        message = messages[(unit["session_id"], unit["message_index"])]
        start, end = unit["start"], unit["end"]
        require(type(start) is int and type(end) is int
                and 0 <= start < end <= len(message["content"]), "unit coordinates")
        require(sha(message["content"][start:end].encode()) == unit["text_sha256"], "unit digest")
    for case in cases.values():
        needed, allowed = case["required_units"], case["allowed_units"]
        require(len(set(needed)) == len(needed) and len(set(allowed)) == len(allowed), "duplicate unit")
        require(set(needed) <= set(allowed) <= units.keys(), "unknown/forbidden gold unit")
        require(bool(needed) == case["answerable"], "answerability contradicts annotations")
        require(type(case["budget_chars"]) is int and case["budget_chars"] > 0, "budget")
        for uid in allowed:
            require(sources[units[uid]["session_id"]]["project"] == case["project"], "gold project")
    return {"sources": sources, "units": units, "cases": cases,
            "turns": turns, "messages": messages}


def overlap_size(ranges, start, end):
    merged, covered = start, 0
    for lo, hi in sorted(ranges):
        lo, hi = max(start, lo, merged), min(end, hi)
        if hi > lo:
            covered += hi - lo
            merged = hi
    return covered


def authenticate_page(page, data):
    content = page["content"]
    require(page["offset"] == 0 and page["next_offset"] is None
            and page["total_chars"] == len(content), "incomplete page snapshot")
    refs = page["source_refs"]
    require(bool(refs), "page has no original source")
    occupied = [False] * len(content)
    identities = set()
    for ref in refs:
        sid, ti = ref["session_id"], ref["turn_index"]
        turn = data["turns"][(sid, ti)]
        source = turn["source"]
        start, end, ts, te = (ref[k] for k in ("start", "end", "turn_start", "turn_end"))
        require(all(type(v) is int for v in (start, end, ts, te))
                and 0 <= start < end <= len(content)
                and 0 <= ts < te <= len(turn["text"])
                and end - start == te - ts, "page source coordinates")
        require(ref["project"] == source["project"]
                and ref["message_indices"] == turn["indices"], "page source identity")
        timestamp = datetime.fromisoformat(source["created_at"].replace("Z", "+00:00")).isoformat()
        require(ref["created_at"] == timestamp == page["created_at"], "source timestamp")
        require(content[start:end] == turn["text"][ts:te], "page characters differ from original")
        require(not any(occupied[start:end]), "overlapping page source references")
        occupied[start:end] = [True] * (end - start)
        identities.add((ref["project"], sid))
    require(len(identities) == 1, "mixed page identity")
    # The only page characters outside a turn are the exact two-newline joins.
    gap = ""
    for char, covered in zip(content + "\0", occupied + [True]):
        if covered:
            require(not gap or (set(gap) == {"\n"} and len(gap) <= 2), "unattributed page characters")
            gap = ""
        else:
            gap += char
    project, session = next(iter(identities))
    require(page["breadcrumb"][0]["id"] == project, "page breadcrumb project")
    return project, session


def authenticated_ranges(case, response, pages, data):
    """Reject fabricated text, coordinates, citations, scope, or context joins."""
    require(isinstance(response, dict), "response is not an object")
    require(response["query"] == case["query"], "query mismatch")
    require(response["budget_chars"] == case["budget_chars"], "reported budget mismatch")
    context = response["context"]
    require(isinstance(context, str) and response["context_chars"] == len(context), "context character count")
    require(len(context) <= case["budget_chars"], "context exceeds budget")
    results = response["results"]
    require(isinstance(results, list) and len(results) <= case["limit"], "result limit")
    require(len({hit["id"] for hit in results}) == len(results), "duplicate returned page")
    blocks, ranges = [], defaultdict(list)
    for hit in results:
        page = pages[hit["id"]]
        project, session = authenticate_page(page, data)
        require(project == case["project"], "out-of-project evidence")
        for field in ("id", "title", "created_at", "breadcrumb"):
            require(hit[field] == page[field], f"hit {field} differs from page")
        require(hit["page_chars"] == len(page["content"]), "page character count")
        spans = hit["excerpt_spans"]
        # This protocol uses character budgets only; native emits one span.
        require(len(spans) == 1 and len(spans[0]) == 2, "unexpected excerpt shape")
        lo, hi = spans[0]
        require(type(lo) is int and type(hi) is int
                and 0 <= lo < hi <= len(page["content"]), "excerpt coordinates")
        exact = ("…" if lo else "") + page["content"][lo:hi]
        exact += "…" if hi < len(page["content"]) else ""
        require(hit["text"] == exact, "excerpt characters differ from original")
        require(hit["truncated"] == (len(exact) < len(page["content"])), "truncation metadata")
        expected_refs = []
        for ref in page["source_refs"]:
            left, right = max(lo, ref["start"]), min(hi, ref["end"])
            if left >= right:
                continue
            ts = ref["turn_start"] + left - ref["start"]
            te = ts + right - left
            expected_refs.append({**ref, "start": left, "end": right,
                                  "turn_start": ts, "turn_end": te})
            for mi in ref["message_indices"]:
                message = data["messages"][(session, mi)]
                a, b = max(ts, message["start"]), min(te, message["end"])
                if b > a:
                    ranges[(session, mi)].append((a - message["start"], b - message["start"]))
        require(hit["source_refs"] == expected_refs, "returned source references mismatch")
        blocks.append(f'[{hit["id"]}] {project} / {session} | {hit["created_at"]}\n{exact}')
    require(context == "\n\n".join(blocks), "context differs from exact cited blocks")
    return ranges


def score_case(case, entry, pages, data):
    violations, ranges = [], {}
    response = entry.get("response")
    if entry.get("error"):
        violations.append("retrieval exception: " + entry["error"])
    else:
        try:
            ranges = authenticated_ranges(case, response, pages, data)
        except (ValueError, KeyError, TypeError, IndexError) as exc:
            violations.append(f"{type(exc).__name__}: {exc}")
    covered, details = [], {}
    for uid in case["required_units"]:
        unit = data["units"][uid]
        count = overlap_size(ranges.get((unit["session_id"], unit["message_index"]), []),
                             unit["start"], unit["end"])
        length = unit["end"] - unit["start"]
        details[uid] = {"covered_chars": count, "required_chars": length, "complete": count == length}
        if count == length:
            covered.append(uid)
    citations, non_gold = [], []
    for key, spans in sorted(ranges.items()):
        message = data["messages"][key]
        if not any(message["content"][a:b].strip() for a, b in spans):
            continue
        citation = {"session_id": key[0], "message_index": key[1]}
        citations.append(citation)
        gold_overlap = any(
            (unit["session_id"], unit["message_index"]) == key
            and overlap_size(spans, unit["start"], unit["end"]) > 0
            for unit in (data["units"][uid] for uid in case["allowed_units"]))
        if not gold_overlap:
            non_gold.append(citation)
    valid = not violations
    required = len(case["required_units"])
    return {
        "case_id": case["id"], "category": case["category"], "answerable": case["answerable"],
        "required_units": required, "full_units": len(covered), "covered_units": covered,
        "missing_units": [uid for uid in case["required_units"] if uid not in covered],
        "source_recall": len(covered) / required if required else None,
        "complete": bool(required) and len(covered) == required and valid,
        "unit_details": details, "source_message_citations": citations,
        "non_gold_citations": non_gold,
        "abstained": valid and response["context"] == "" and response["results"] == [],
        "context_chars": response.get("context_chars") if isinstance(response, dict) else None,
        "budget_chars": case["budget_chars"], "fidelity_ok": valid, "violations": violations,
    }


def aggregate(rows):
    answerable = [r for r in rows if r["answerable"]]
    absent = [r for r in rows if not r["answerable"]]
    units = sum(r["required_units"] for r in answerable)
    full = sum(r["full_units"] for r in answerable)
    citations = sum(len(r["source_message_citations"]) for r in rows)
    non_gold = sum(len(r["non_gold_citations"]) for r in rows)
    chars = [r["context_chars"] for r in rows if isinstance(r["context_chars"], int)]
    return {
        "cases": len(rows), "answerable_cases": len(answerable), "unanswerable_cases": len(absent),
        "required_source_units": units, "fully_covered_source_units": full,
        "source_recall": full / units if units else None,
        "mean_answerable_case_recall": sum(r["source_recall"] for r in answerable) / len(answerable) if answerable else None,
        "complete_cases": sum(r["complete"] for r in answerable),
        "complete_case_rate": sum(r["complete"] for r in answerable) / len(answerable) if answerable else None,
        "source_message_citations": citations, "non_gold_citations": non_gold,
        "non_gold_citation_rate": non_gold / citations if citations else None,
        "abstentions_on_unanswerable": sum(r["abstained"] for r in absent),
        "abstention_rate": sum(r["abstained"] for r in absent) / len(absent) if absent else None,
        "fidelity_failures": sum(not r["fidelity_ok"] for r in rows),
        "context_chars_total": sum(chars), "context_chars_max": max(chars, default=0),
        "context_chars_mean": sum(chars) / len(chars) if chars else None,
    }


def compare(before, after):
    result = {"source_gains": [], "source_losses": [], "complete_gains": [],
              "complete_losses": [], "abstention_gains": [], "abstention_losses": []}
    for a, b in zip(before, after):
        require(a["case_id"] == b["case_id"], "comparison case order")
        for label, units in (("source_gains", set(b["covered_units"]) - set(a["covered_units"])),
                             ("source_losses", set(a["covered_units"]) - set(b["covered_units"]))):
            if units:
                result[label].append({"case_id": a["case_id"], "units": sorted(units)})
        for metric, prefix in (("complete", "complete"), ("abstained", "abstention")):
            if metric == "abstained" and a["answerable"]:
                continue
            if a[metric] != b[metric]:
                result[prefix + ("_gains" if b[metric] else "_losses")].append(a["case_id"])
    return result


def evaluate(fixture, pages, entries):
    data = corpus(fixture)
    expected = [(method, case["id"]) for method in METHODS for case in fixture["cases"]]
    require([(entry["method"], entry["case_id"]) for entry in entries] == expected,
            "missing, duplicate, reordered, or unexpected raw cases")
    rows = {method: [] for method in METHODS}
    for entry in entries:
        case = data["cases"][entry["case_id"]]
        rows[entry["method"]].append(score_case(case, entry, pages, data))
    return {
        "per_case": rows,
        "methods": {method: aggregate(items) for method, items in rows.items()},
        "by_category": {method: {category: aggregate([r for r in items if r["category"] == category])
                                for category in sorted({r["category"] for r in items})}
                        for method, items in rows.items()},
        "comparisons": {f"{a}_to_{b}": compare(rows[a], rows[b])
                        for a, b in (("native", "v1"), ("native", "guarded"), ("v1", "guarded"))},
    }


def source_hashes(root):
    return {str(path.relative_to(root)): sha(path.read_bytes())
            for path in sorted((root / "src").rglob("*"))
            if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"}


def audit_run(directory):
    manifest = json.loads((directory / "manifest.json").read_text())
    require(set(manifest) == {"fixture.json", "pages.json", "responses.jsonl", "started.json", "report.json"},
            "incomplete or unexpected manifest")
    for name, digest in manifest.items():
        require(Path(name).name == name, "unsafe manifest path")
        require(sha((directory / name).read_bytes()) == digest, f"artifact digest mismatch: {name}")
    fixture_bytes = (directory / "fixture.json").read_bytes()
    require(sha(fixture_bytes) == FIXTURE_SHA256, "frozen fixture digest mismatch")
    fixture = json.loads(fixture_bytes)
    pages = json.loads((directory / "pages.json").read_text())
    entries = [json.loads(line) for line in (directory / "responses.jsonl").read_text().splitlines()]
    recomputed = evaluate(fixture, pages, entries)
    report = json.loads((directory / "report.json").read_text())
    require(report["evaluation"] == recomputed, "report differs from independently recomputed raw outcomes")
    require(report["official_rank"] is None and report["schema"] == VERSION, "unsupported report scope")
    require(report["provenance"]["fixture_sha256"] == FIXTURE_SHA256, "reported fixture mismatch")
    require(report["provenance"]["auditor_sha256"] == sha(Path(__file__).read_bytes()), "auditor changed")
    require(report["provenance"]["source_before"] == report["provenance"]["source_after"], "source changed during run")
    require(report["provenance"]["source_before"]["src/memory_book/selective_recall.py"] == CANDIDATE_SHA256,
            "recorded source differs from frozen candidate")
    require(report["provenance"]["candidate_sha256"] == CANDIDATE_SHA256, "candidate freeze mismatch")
    require(sha(canonical(report["provenance"]["candidate_parameters"])) == PARAMETERS_SHA256, "parameter freeze mismatch")
    return {"status": "verified", "raw_cases": len(entries), "fixture_sha256": sha(fixture_bytes),
            "report_sha256": sha((directory / "report.json").read_bytes()),
            "fidelity_failures": sum(m["fidelity_failures"] for m in recomputed["methods"].values())}


def run(args):
    root, output = args.source_root.resolve(), args.output_dir.resolve()
    fixture_bytes = args.fixture.read_bytes()
    require(sha(fixture_bytes) == FIXTURE_SHA256, "frozen fixture digest mismatch")
    fixture = json.loads(fixture_bytes)
    data = corpus(fixture)
    freeze = json.loads(args.candidate_freeze.read_text())
    require(sha(canonical(freeze["parameters"])) == PARAMETERS_SHA256
            == freeze["parameters_sha256"], "frozen parameter digest mismatch")
    require(freeze["selected_policy"] == freeze["parameters"]["policy"] == "guarded_aspect_frontier", "frozen policy mismatch")
    candidate_path = root / "src/memory_book/selective_recall.py"
    require(sha(candidate_path.read_bytes()) == CANDIDATE_SHA256 == freeze["source_sha256"], "frozen candidate digest mismatch")
    before = source_hashes(root)
    require(not output.exists(), "output directory already exists; preserve previous results")
    output.mkdir(parents=True)
    (output / "fixture.json").write_bytes(fixture_bytes)
    save(output / "started.json", {"started_at": datetime.now(timezone.utc).isoformat(),
                                  "evaluator": VERSION, "fixture_sha256": FIXTURE_SHA256,
                                  "candidate_sha256": CANDIDATE_SHA256, "parameters_sha256": PARAMETERS_SHA256})
    # Import only after all freezes authenticate. No labels are passed below.
    sys.path.insert(0, str(root / "src"))
    from memory_book import MemoryBook
    import memory_book
    require(Path(memory_book.__file__).resolve() == root / "src/memory_book/__init__.py", "wrong source import")
    v1 = importlib.import_module("memory_book.precision_recall")
    candidate = importlib.import_module("memory_book.selective_recall")
    require(Path(candidate.__file__).resolve() == candidate_path, "wrong candidate import")
    pages = None
    entries, source_violations = [], []
    with (output / "responses.jsonl").open("x", encoding="utf-8") as journal:
        for method in METHODS:
            book = MemoryBook(":memory:", **fixture["ingestion"])
            try:
                for sid in fixture["ingestion_order"]:
                    book.ingest(data["sources"][sid])
                original_export = sha(canonical(book.export()))
                snapshot = {row[0]: book.read(row[0], limit=100_000)
                            for row in book.db.execute("SELECT id FROM pages ORDER BY id").fetchall()}
                for page in snapshot.values():
                    authenticate_page(page, data)
                if pages is None:
                    pages = snapshot
                    save(output / "pages.json", pages)
                require(snapshot == pages, "method ingestion differs from native snapshot")
                for case in fixture["cases"]:
                    entry = {"method": method, "case_id": case["id"]}
                    kwargs = {**fixture["shared_recall"], **{k: case[k] for k in ("project", "budget_chars", "limit", "temporal")}}
                    try:
                        if method == "native":
                            response = book.recall(case["query"], **kwargs)
                        elif method == "v1":
                            response = v1.recall(book, case["query"], **kwargs)
                        else:
                            response = candidate.recall(book, case["query"], policy=freeze["selected_policy"], **kwargs)
                        entry["response"] = response
                    except Exception as exc:
                        entry["error"] = f"{type(exc).__name__}: {exc}"
                        entry["traceback"] = traceback.format_exc()
                    journal.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
                    journal.flush()
                    entries.append(entry)
                if sha(canonical(book.export())) != original_export:
                    source_violations.append(f"{method}: original sessions changed during retrieval")
            finally:
                book.close()
    after = source_hashes(root)
    evaluation = evaluate(fixture, pages, entries)
    if before != after:
        source_violations.append("implementation source bytes changed during retrieval")
    violations = source_violations + [f"{m}/{r['case_id']}: {v}" for m, rows in evaluation["per_case"].items()
                                     for r in rows for v in r["violations"]]
    report = {
        "schema": VERSION, "official_rank": None,
        "status": "completed" if not violations else "completed_with_integrity_failures",
        "candidate_decision": "Frozen experimental result only; no holdout-driven selection or default change.",
        "scope": fixture["scope"], "metrics": fixture["metrics"],
        "limits": ["Authored synthetic corpus; not a random external sample or official leaderboard.",
                   "No generated answers or judge model; these are source preservation measurements.",
                   "Non-gold citations count unique source messages per case with no overlap with authored allowed ranges; they are not universal relevance judgments.",
                   "No-evidence success requires an empty context and empty result list; related context is not abstention.",
                   "Fixed whole-range completeness is strict, including original whitespace and Unicode characters.",
                   "No confidence interval or population-level significance claim is supported by these 48 authored cases."],
        "provenance": {
            "fixture_sha256": FIXTURE_SHA256, "fixture_seed": fixture["seed"],
            "candidate_sha256": CANDIDATE_SHA256, "candidate_parameters_sha256": PARAMETERS_SHA256,
            "candidate_parameters": freeze["parameters"],
            "auditor_path": "benchmarks/selective_recall_validation.py",
            "auditor_sha256": sha(Path(__file__).read_bytes()),
            "source_before": before, "source_after": after,
            "python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
            "methods": {"native": "MemoryBook.recall", "v1": "memory_book.precision_recall.recall",
                        "guarded": "memory_book.selective_recall.recall(policy='guarded_aspect_frontier')"},
            "holdout_ingestion": fixture["ingestion"], "holdout_shared_recall": fixture["shared_recall"],
            "holdout_budget_counts": dict(Counter(str(c["budget_chars"]) for c in fixture["cases"])),
            "development_call_options_are_not_holdout_overrides": freeze["parameters"]["call_options"],
        },
        "integrity_violations": violations, "evaluation": evaluation,
    }
    save(output / "report.json", report)
    save(output / "manifest.json", {path.name: sha(path.read_bytes()) for path in sorted(output.iterdir()) if path.is_file()})
    audited = audit_run(output)
    save(output / "audit.json", {**audited, "auditor_sha256": sha(Path(__file__).read_bytes())})
    print(json.dumps({"status": report["status"], "methods": evaluation["methods"],
                      "comparisons": evaluation["comparisons"], "offline_audit": audited}, ensure_ascii=False, indent=2))
    return 2 if violations else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=ROOT / "benchmarks/fixtures/selective-recall-holdout-20261210.json")
    parser.add_argument("--candidate-freeze", type=Path)
    parser.add_argument("--source-root", type=Path, default=ROOT)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--audit", type=Path, help="Offline re-score of an existing run; does not import or invoke retrieval.")
    args = parser.parse_args()
    if args.audit:
        print(json.dumps(audit_run(args.audit), ensure_ascii=False, indent=2))
        return 0
    if not args.candidate_freeze or not args.output_dir:
        parser.error("--candidate-freeze and --output-dir are required")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
