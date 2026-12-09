"""Reproducible, label-isolated retrieval diagnostics for public memory data.

This is NOT the official LoCoMo/LongMemEval answer scorer or an AML submission.
Gold annotations are used only after recall, never to construct memory/query.
See ``public_memory_protocol.json`` for the frozen first experiment.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import gzip
import importlib
import inspect
import json
from pathlib import Path
import platform
import re
import sqlite3
import subprocess
import sys
import time
from typing import Any

from memory_book import MemoryBook
from memory_book.segmentation import make_turns

VERSION = "public-memory-v1"
SCORER_VERSION = "public-memory-evidence-v2"
PINS = {
    "locomo": {
        "revision": "3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376",
        "source_url": "https://raw.githubusercontent.com/snap-research/locomo/3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376/data/locomo10.json",
        "sha256": "79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4",
    },
    "longmemeval": {
        "revision": "98d7416c24c778c2fee6e6f3006e7a073259d48f",
        "source_url": "https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned/resolve/98d7416c24c778c2fee6e6f3006e7a073259d48f/longmemeval_s_cleaned.json",
        "sha256": "d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442",
    },
}


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def file_digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            h.update(block)
    return h.hexdigest()


def data_fingerprint(path: Path) -> tuple[str, int]:
    """Hash original dataset bytes, regardless of lossless gzip storage."""
    h, size = hashlib.sha256(), 0
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rb") as stream:
        while block := stream.read(1024 * 1024):
            h.update(block)
            size += len(block)
    return h.hexdigest(), size


def load_data(path: Path) -> list[dict]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as stream:
        value = json.load(stream)
    if not isinstance(value, list) or not value or not all(isinstance(x, dict) for x in value):
        raise ValueError("dataset must be a nonempty JSON list of objects")
    return value


def split_groups(ids: list[str]) -> dict[str, list[str]]:
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate group IDs")
    ordered = sorted(ids, key=lambda x: (digest((VERSION + ":" + x).encode()), x))
    n = max(1, len(ids) // 5)
    return {"development": ordered[:n], "test": ordered[n:]}


def group_id(dataset: str, row: dict) -> str:
    value = row["sample_id" if dataset == "locomo" else "question_id"]
    if not isinstance(value, str) or not value:
        raise ValueError("group IDs must be nonempty strings")
    return value


def query_ids(dataset: str, row: dict) -> list[str]:
    gid = group_id(dataset, row)
    return [f"{gid}/q{i}" for i in range(len(row["qa"]))] if dataset == "locomo" else [gid]


def freeze(paths: dict[str, Path], output: Path) -> dict:
    if output.exists():
        raise FileExistsError("refusing to replace a frozen protocol")
    protocol = {
        "version": VERSION,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "pre-score freeze; retrieval diagnostics, not leaderboard scores",
        "split_rule": "sha256('public-memory-v1:' + group_id), ascending; first floor(N/5) development, remainder test",
        "baseline": {"segmentation": ["adaptive", "turn", "session"], "max_page_chars": 900,
                     "min_page_chars": 400, "limit": 5, "budget_chars": 2400,
                     "temporal": "relevance", "coverage": False, "use_cache": False},
        "label_boundary": "Only original conversation fields enter ingestion. QA answers, evidence, category, has_answer, answer_session_ids, question_type, summaries and observations never enter memory or retrieval queries. Query is the original question only.",
        "locomo_source": "Every original dialog is a separate user message containing speaker: text and optional public BLIP caption. One original session per MemoryBook session. Gold dia_id points only to original text, excluding role/speaker/caption prefixes.",
        "longmemeval_source": "Only role/content from every haystack session are ingested; has_answer is scoring-only. Original question_date is retained for downstream QA but not added to retrieval query. Answer-bearing message content is the strict evidence unit; labeled answer_session_ids also receive a separate session-hit diagnostic.",
        "dates": "Published naive session dates are parsed and assigned UTC solely for deterministic storage/order; this does not establish their real-world timezone.",
        "metrics": {
            "partial_unit_recall": "Fraction of gold text units with non-whitespace original-text overlap in authenticated returned spans, excluding metadata.",
            "full_unit_recall": "Fraction of gold text units whose entire original text is covered by the union of authenticated returned spans.",
            "all_full": "All gold units fully covered for an eligible question; stricter than needed to answer many questions.",
            "page_full_unit_recall": "Same full-unit diagnostic on complete returned page IDs before excerpt truncation; not actual context coverage.",
            "session_recall": "LME answer-session IDs with actual text overlap; weak session-level diagnostic, not answer evidence accuracy.",
        },
        "denominator_policy": "Category-5 LoCoMo and LME question_id ending _abs are unanswerable controls, excluded from answerable evidence rates but retained in raw output. Questions without gold text units are separately counted. Unresolved listed gold units remain misses in denominator. No reference-only hit counts as text coverage.",
        "test_policy": "Test remains locked until the candidate/configuration is frozen. Any inspected test used for tuning becomes development evidence. --allow-test is an explicit evaluation gate, not proof of independence.",
        "comparison_policy": "Compare segmentation policies at equal character budget, k, scorer, scope and query. Different k/coverage are explicitly labeled ablations. Recall time excludes ingestion and scoring, and is not end-to-end LLM latency.",
        "datasets": {},
    }
    for name, path in paths.items():
        sha, size = data_fingerprint(path)
        if sha != PINS[name]["sha256"]:
            raise ValueError(f"{name}: bytes do not match pinned official dataset")
        rows = load_data(path)
        gids = [group_id(name, row) for row in rows]
        split = split_groups(gids)
        by_id = {group_id(name, row): row for row in rows}
        entry = {**PINS[name], "bytes": size, "groups": len(rows), "queries": sum(len(query_ids(name, row)) for row in rows), "splits": {}}
        for part, selected in split.items():
            ids = [qid for gid in selected for qid in query_ids(name, by_id[gid])]
            if len(ids) != len(set(ids)):
                raise ValueError("duplicate query IDs")
            entry["splits"][part] = {"group_ids": selected, "case_ids": ids, "case_ids_sha256": digest(canonical(ids)), "groups": len(selected), "queries": len(ids)}
        protocol["datasets"][name] = entry
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(protocol, ensure_ascii=False, indent=2) + "\n")
    return protocol


@dataclass(frozen=True)
class EvidenceUnit:
    session_id: str
    turn_index: int
    start: int
    end: int
    text: str
    original_session_id: str = ""


@dataclass
class Query:
    id: str
    text: str
    category: str
    evidence: list[str]
    answer_sessions: list[str]
    answerable: bool
    question_date: str = ""


@dataclass
class Corpus:
    id: str
    sessions: list[dict]
    units: dict[str, EvidenceUnit]
    queries: list[Query]


def parse_date(value: str, dataset: str) -> str:
    pattern = "%I:%M %p on %d %B, %Y" if dataset == "locomo" else "%Y/%m/%d (%a) %H:%M"
    return datetime.strptime(value, pattern).replace(tzinfo=timezone.utc).isoformat()


def message_units(session_id: str, messages: list[dict]) -> dict[int, EvidenceUnit]:
    """Map original message text into authenticated MemoryBook turn coordinates."""
    units = {}
    for turn in make_turns(messages):
        offset = 0
        for i, index in enumerate(turn.message_indices):
            message = messages[index]
            if i:
                offset += 2
            offset += len(message["role"].upper()) + 2
            text = message["content"]
            if turn.content[offset:offset + len(text)] != text:
                raise AssertionError("message-to-turn coordinate mismatch")
            units[index] = EvidenceUnit(session_id, turn.index, offset, offset + len(text), text)
            offset += len(text)
    return units


def evidence_ids(values: list[str]) -> list[str]:
    """Expand documented-looking dialog lists without guessing unknown labels."""
    if not isinstance(values, list) or not all(isinstance(x, str) for x in values):
        raise ValueError("evidence must be a list of strings")
    result = []
    for value in values:
        if re.fullmatch(r"\s*D\d+:\d+(?:[\s;,]+D\d+:\d+)*\s*", value):
            result.extend(re.findall(r"D\d+:\d+", value))
        else:
            # Keep an unknown annotation in the miss denominator.
            result.append(value)
    return list(dict.fromkeys(result))


def locomo_corpus(row: dict) -> Corpus:
    gid = group_id("locomo", row)
    conversation = row["conversation"]
    sessions, units = [], {}
    for key in sorted((k for k in conversation if re.fullmatch(r"session_\d+", k)), key=lambda k: int(k.split("_")[1])):
        messages = []
        for dialog in conversation[key]:
            text = dialog["text"]
            if not isinstance(text, str) or not isinstance(dialog["speaker"], str):
                raise ValueError("LoCoMo dialog must have text and speaker")
            body = f'{dialog["speaker"]}: {text}'
            caption = dialog.get("blip_caption")
            if isinstance(caption, str) and caption:
                body += f"\nImage caption: {caption}"
            messages.append({"role": "user", "content": body})
        mapped = message_units(key, messages)
        for i, dialog in enumerate(conversation[key]):
            identity = dialog["dia_id"]
            if identity in units:
                raise ValueError("duplicate LoCoMo dialog ID")
            base = mapped[i]
            start = base.start + len(dialog["speaker"]) + 2
            units[identity] = EvidenceUnit(key, base.turn_index, start, start + len(dialog["text"]), dialog["text"])
        sessions.append({"project": gid, "session_id": key, "title": key,
                         "created_at": parse_date(conversation[key + "_date_time"], "locomo"),
                         "messages": messages})
    queries = [Query(f"{gid}/q{i}", q["question"], str(q["category"]), evidence_ids(q.get("evidence", [])), [], q["category"] != 5)
               for i, q in enumerate(row["qa"])]
    return Corpus(gid, sessions, units, queries)


def longmemeval_corpus(row: dict) -> Corpus:
    gid = group_id("longmemeval", row)
    # Question IDs encode abstention with _abs. Each case has its own database,
    # so use a constant storage scope that cannot disclose that answer label.
    project = "public-memory-history"
    session_ids, raw_sessions, dates = row["haystack_session_ids"], row["haystack_sessions"], row["haystack_dates"]
    if not len(session_ids) == len(raw_sessions) == len(dates):
        raise ValueError("LongMemEval session IDs/dates must align")
    sessions, units, evidence = [], {}, []
    for ordinal, (original_sid, raw, date) in enumerate(zip(session_ids, raw_sessions, dates)):
        # The official file contains duplicate session IDs. Keep every input
        # occurrence and its timestamp instead of silently overwriting one.
        sid = f"history-{ordinal}-{digest(original_sid.encode())[:20]}"
        # Allowlist is intentional: has_answer and every other field are removed.
        messages = [{"role": message["role"], "content": message["content"]} for message in raw]
        mapped = message_units(sid, messages)
        for index, unit in mapped.items():
            identity = f"{sid}/m{index}"
            units[identity] = EvidenceUnit(unit.session_id, unit.turn_index, unit.start,
                                           unit.end, unit.text, original_sid)
            if raw[index].get("has_answer") is True:
                evidence.append(identity)
        sessions.append({"project": project, "session_id": sid, "title": sid,
                         "created_at": parse_date(date, "longmemeval"), "messages": messages})
    query = Query(gid, row["question"], row["question_type"], evidence,
                  list(dict.fromkeys(row.get("answer_session_ids", []))), not gid.endswith("_abs"), row["question_date"])
    return Corpus(project, sessions, units, [query])


def covered_length(start: int, end: int, intervals: list[tuple[int, int]]) -> int:
    merged = []
    for left, right in sorted((max(start, a), min(end, b)) for a, b in intervals):
        if right <= left:
            continue
        if merged and left <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(right, merged[-1][1]))
        else:
            merged.append((left, right))
    return sum(b - a for a, b in merged)


def authenticated_ranges(book: MemoryBook, result: dict) -> tuple[dict, dict]:
    """Derive coverage from source page spans, not unverified response metadata."""
    returned, pages = defaultdict(list), defaultdict(list)
    context = result["context"]
    for hit in result["results"]:
        if hit["text"] not in context:
            raise ValueError("returned text is absent from actual context")
        page = book.read(hit["id"], limit=100000)
        parts, page_refs = [page["content"]], list(page["source_refs"])
        offset = page["next_offset"]
        while offset is not None:
            page = book.read(hit["id"], offset=offset, limit=100000)
            parts.append(page["content"])
            page_refs.extend(page["source_refs"])
            following = page["next_offset"]
            if following is not None and following <= offset:
                raise ValueError("source reader did not advance")
            offset = following
        content = "".join(parts)
        spans = hit["excerpt_spans"]
        position = 0
        for a, b in spans:
            if type(a) is not int or type(b) is not int or not 0 <= a < b <= len(content):
                raise ValueError("invalid excerpt span")
            piece = content[a:b]
            found = hit["text"].find(piece, position)
            if found < 0:
                raise ValueError("claimed original span is absent from returned text")
            position = found + len(piece)
        for ref in page_refs:
            key = (ref["session_id"], ref["turn_index"])
            pages[key].append((ref["turn_start"], ref["turn_end"]))
            for a, b in spans:
                lo, hi = max(a, ref["start"]), min(b, ref["end"])
                if lo < hi:
                    start = ref["turn_start"] + lo - ref["start"]
                    returned[key].append((start, start + hi - lo))
    return returned, pages


def score_query(query: Query, units: dict[str, EvidenceUnit], returned: dict, pages: dict) -> dict:
    partial, full, page_full, unknown = [], [], [], []
    for identity in query.evidence:
        unit = units.get(identity)
        if unit is None or not unit.text.strip():
            unknown.append(identity)
            continue
        key = (unit.session_id, unit.turn_index)
        actual = returned.get(key, [])
        if any(unit.text[max(0, a - unit.start):max(0, min(unit.end, b) - unit.start)].strip()
               for a, b in actual if max(unit.start, a) < min(unit.end, b)):
            partial.append(identity)
        if covered_length(unit.start, unit.end, actual) == len(unit.text):
            full.append(identity)
        if covered_length(unit.start, unit.end, pages.get(key, [])) == len(unit.text):
            page_full.append(identity)
    # Session recall also needs real content, not a role/speaker-only range.
    retrieved_sessions = set()
    if query.answer_sessions:
        for unit in units.values():
            original_sid = unit.original_session_id or unit.session_id
            if original_sid not in query.answer_sessions:
                continue
            for a, b in returned.get((unit.session_id, unit.turn_index), []):
                lo, hi = max(unit.start, a), min(unit.end, b)
                if lo < hi and unit.text[lo - unit.start:hi - unit.start].strip():
                    retrieved_sessions.add(original_sid)
                    break
    n = len(query.evidence)
    eligible = query.answerable and n > 0
    return {
        "eligible": eligible, "answerable": query.answerable, "gold_units": n,
        "partial_units": len(partial), "full_units": len(full), "page_full_units": len(page_full),
        "partial_unit_recall": len(partial) / n if n else None,
        "full_unit_recall": len(full) / n if n else None,
        "page_full_unit_recall": len(page_full) / n if n else None,
        "all_full": len(full) == n if eligible else None,
        "unresolved_gold_ids": unknown,
        "missed_full_ids": [x for x in query.evidence if x not in full],
        "gold_sessions": len(query.answer_sessions), "hit_sessions": len(retrieved_sessions),
        "session_recall": len(retrieved_sessions) / len(query.answer_sessions) if query.answer_sessions else None,
    }


def runtime_manifest() -> dict:
    import memory_book
    from memory_book._text_backend import BACKEND_NAME, NATIVE
    base = Path(memory_book.__file__).resolve().parent
    sources = {str(p.relative_to(base)): file_digest(p) for p in sorted(base.glob("*.py"))}
    native_sources = {str(p.relative_to(base)): file_digest(p)
                      for p in sorted([*base.glob("*.c"), *base.glob("*.h")])}
    binary = Path(NATIVE.__file__).resolve() if NATIVE is not None else None
    try:
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        head = None
    return {"git_head": head, "source_files": sources, "source_sha256": digest(canonical(sources)),
            "native_sources": native_sources, "native_sources_sha256": digest(canonical(native_sources)),
            "native_binary": {"path": str(binary), "sha256": file_digest(binary)} if binary else None,
            "python": sys.version, "sqlite": sqlite3.sqlite_version, "platform": platform.platform(),
            "backend": BACKEND_NAME}


def summarize(records: list[dict]) -> dict:
    eligible = [r for r in records if r["metrics"]["eligible"]]
    unit_total = sum(r["metrics"]["gold_units"] for r in eligible)
    result = {"queries": len(records), "eligible_queries": len(eligible), "gold_units": unit_total,
              "unanswerable_queries": sum(not r["metrics"]["answerable"] for r in records),
              "answerable_without_gold_units": sum(r["metrics"]["answerable"] and not r["metrics"]["gold_units"] for r in records),
              "queries_with_unresolved_gold": sum(bool(r["metrics"]["unresolved_gold_ids"]) for r in records),
              "all_full_queries": sum(r["metrics"]["all_full"] is True for r in eligible),
              "mean_context_chars": sum(r["context_chars"] for r in records) / len(records) if records else None}
    for key in ("partial", "full", "page_full"):
        count = sum(r["metrics"][key + "_units"] for r in eligible)
        result[key + "_units"] = count
        result[key + "_unit_micro_recall"] = count / unit_total if unit_total else None
        result[key + "_unit_macro_recall"] = sum(r["metrics"][key + "_unit_recall"] for r in eligible) / len(eligible) if eligible else None
    latencies = sorted(r["retrieval_seconds"] for r in records)
    if latencies:
        import math
        result["retrieval_seconds"] = {"mean": sum(latencies) / len(latencies), "p50": latencies[math.ceil(.5 * len(latencies)) - 1], "p95": latencies[math.ceil(.95 * len(latencies)) - 1]}
    for key in ("gold_sessions", "hit_sessions"):
        result[key] = sum(r["metrics"][key] for r in records if r["metrics"]["answerable"])
    result["session_micro_recall"] = result["hit_sessions"] / result["gold_sessions"] if result["gold_sessions"] else None
    return result


def family_strata_summary(records: list[dict], protocol_path: Path) -> dict:
    """Apply the pre-test metadata-only LME family-overlap stratification."""
    if not records or records[0]["dataset"] != "longmemeval" or records[0]["split"] != "test":
        return {}
    path = protocol_path.with_name("longmemeval_family_strata.json")
    strata = json.loads(path.read_text())
    if strata["source_protocol_sha256"] != file_digest(protocol_path):
        raise ValueError("family strata refer to another frozen protocol")
    ids = [r["case_id"] for r in records]
    union = []
    result = {}
    for name, definition in strata["strata"].items():
        expected = definition["case_ids"]
        if digest(canonical(expected)) != definition["case_ids_sha256"]:
            raise ValueError("family stratum checksum mismatch")
        selected = set(expected)
        selected_records = [r for r in records if r["case_id"] in selected]
        if [r["case_id"] for r in selected_records] != expected:
            raise ValueError("family stratum is incomplete or reordered")
        union.extend(expected)
        result[name] = {"case_ids_sha256": definition["case_ids_sha256"], "overall": summarize(selected_records)}
    if len(union) != len(set(union)) or set(union) != set(ids):
        raise ValueError("family strata are not a disjoint complete test partition")
    return result


def run(args) -> dict:
    protocol = json.loads(args.protocol.read_text())
    pin = protocol["datasets"][args.dataset]
    data_sha, data_bytes = data_fingerprint(args.input)
    if data_sha != pin["sha256"] or data_bytes != pin["bytes"]:
        raise ValueError("data checksum does not match frozen protocol")
    if args.split == "test" and not args.allow_test:
        raise ValueError("test split is locked; freeze candidate, then explicitly pass --allow-test")
    if args.output.exists():
        raise FileExistsError("refusing to overwrite prior run")
    args.output.mkdir(parents=True)
    selected = pin["splits"][args.split]
    expected_ids = selected["case_ids"]
    if digest(canonical(expected_ids)) != selected["case_ids_sha256"]:
        raise ValueError("protocol case ID checksum mismatch")
    kwargs = dict(project=None, budget_chars=args.budget_chars, limit=args.limit,
                  temporal="relevance", coverage=args.coverage, use_cache=False)
    extra = json.loads(args.recall_options)
    if not isinstance(extra, dict) or set(extra) & {"project", "query", "session", "chapter"}:
        raise ValueError("recall-options cannot override query or scope")
    kwargs.update(extra)
    recall = None
    if args.recall_function:
        module, name = args.recall_function.split(":", 1)
        recall = getattr(importlib.import_module(module), name)
    config = {"dataset": args.dataset, "split": args.split, "segmentation": args.segmentation,
              "max_page_chars": 900, "min_page_chars": 400, "recall": kwargs,
              "recall_function": args.recall_function, "label": args.label}
    recall_source = Path(inspect.getfile(recall)).resolve() if recall is not None else None
    addendum = args.protocol.with_name("public_memory_protocol_addendum.json")
    meta = {"protocol_sha256": file_digest(args.protocol), "data": pin, "scorer_version": SCORER_VERSION,
            "protocol_addendum_sha256": file_digest(addendum) if addendum.exists() else None,
            "harness_sha256": file_digest(Path(__file__)),
            "data_storage": {"path": str(args.input), "bytes": args.input.stat().st_size,
                             "file_sha256": file_digest(args.input), "format": "gzip" if args.input.suffix == ".gz" else "json",
                             "original_bytes": data_bytes, "original_sha256": data_sha},
            "recall_function_source": ({"path": str(recall_source), "sha256": file_digest(recall_source)}
                                       if recall_source is not None else None),
            "config": config, "runtime": runtime_manifest(), "started_at": datetime.now(timezone.utc).isoformat(),
            "metric_scope": "retrieval evidence diagnostic; no answer model or official leaderboard scoring"}
    strata_path = args.protocol.with_name("longmemeval_family_strata.json")
    if args.dataset == "longmemeval" and strata_path.exists():
        meta["family_strata_sha256"] = file_digest(strata_path)
    (args.output / "metadata.json").write_text(json.dumps(meta, indent=2) + "\n")
    rows = load_data(args.input)
    by_id = {group_id(args.dataset, row): row for row in rows}
    if len(by_id) != len(rows):
        raise ValueError("duplicate dataset groups")
    records, group_stats = [], []
    with (args.output / "results.jsonl").open("w", encoding="utf-8") as output:
        for gid in selected["group_ids"]:
            corpus = (locomo_corpus if args.dataset == "locomo" else longmemeval_corpus)(by_id[gid])
            database = args.output / "databases" / (digest(gid.encode())[:24] + ".db")
            started = time.perf_counter()
            with MemoryBook(database, segmentation=args.segmentation, max_page_chars=900, min_page_chars=400, cache_size=0) as book:
                for session in corpus.sessions:
                    book.ingest(session)
                ingestion = time.perf_counter() - started
                group_stats.append({"group_id": gid, "ingestion_seconds": ingestion, "sessions": len(corpus.sessions), "pages": book.stats()["pages"]})
                for query in corpus.queries:
                    options = {**kwargs, "project": corpus.id}
                    started = time.perf_counter()
                    response = recall(book, query.text, **options) if recall else book.recall(query.text, **options)
                    latency = time.perf_counter() - started
                    if len(response["context"]) > options["budget_chars"]:
                        raise ValueError("returned context exceeds configured character budget")
                    returned, pages = authenticated_ranges(book, response)
                    metrics = score_query(query, corpus.units, returned, pages)
                    record = {"dataset": args.dataset, "case_id": query.id, "group_id": gid, "split": args.split,
                              "query": query.text, "category": query.category, "question_date": query.question_date,
                              "context": response["context"], "results": response["results"],
                              "context_chars": len(response["context"]), "retrieval_seconds": latency, "metrics": metrics}
                    output.write(json.dumps(record, ensure_ascii=False) + "\n")
                    output.flush()
                    records.append(record)
            print(json.dumps({"finished_group": gid, "queries": len(corpus.queries), "ingestion_seconds": ingestion}), flush=True)
            if not args.keep_databases:
                for suffix in ("", "-wal", "-shm"):
                    Path(str(database) + suffix).unlink(missing_ok=True)
    actual_ids = [r["case_id"] for r in records]
    if actual_ids != expected_ids:
        raise ValueError("run did not produce all expected IDs exactly once in frozen order")
    summary = {"complete": True, "dataset": args.dataset, "split": args.split, "scorer_version": SCORER_VERSION,
               "metric_scope": meta["metric_scope"], "config": config,
               "overall": summarize(records),
               "by_category": {category: summarize([r for r in records if r["category"] == category]) for category in sorted({r["category"] for r in records})},
               "groups": group_stats, "case_ids_sha256": digest(canonical(actual_ids)),
               "results_sha256": file_digest(args.output / "results.jsonl"),
               "completed_at": datetime.now(timezone.utc).isoformat()}
    if args.dataset == "longmemeval" and args.split == "test":
        summary["family_strata"] = family_strata_summary(records, args.protocol)
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({"complete": True, "summary": str(args.output / "summary.json"), "overall": summary["overall"]}), flush=True)
    return summary


def rescore(args) -> dict:
    """Rescore a complete saved trace without another retrieval or model call."""
    original_meta = json.loads((args.run / "metadata.json").read_text())
    original_summary = json.loads((args.run / "summary.json").read_text())
    if original_summary.get("complete") is not True:
        raise ValueError("rescore requires a complete original run")
    config = original_meta["config"]
    dataset, split = config["dataset"], config["split"]
    if split == "test" and not args.allow_test:
        raise ValueError("test rescore requires --allow-test after candidate freeze")
    protocol = json.loads(args.protocol.read_text())
    pin = protocol["datasets"][dataset]
    if original_meta["protocol_sha256"] != file_digest(args.protocol):
        raise ValueError("original trace was produced under a different frozen protocol")
    if original_meta["data"]["sha256"] != pin["sha256"]:
        raise ValueError("original trace used different source data")
    if data_fingerprint(args.input) != (pin["sha256"], pin["bytes"]):
        raise ValueError("input differs from frozen dataset")
    source = args.run / "results.jsonl"
    if file_digest(source) != original_summary["results_sha256"]:
        raise ValueError("saved result file differs from original completion receipt")
    records = [json.loads(line) for line in source.read_text().splitlines()]
    selected = pin["splits"][split]
    if [r["case_id"] for r in records] != selected["case_ids"]:
        raise ValueError("saved results do not match complete frozen case list")
    if args.output.exists():
        raise FileExistsError("refusing to overwrite a prior rescore")
    args.output.mkdir(parents=True)
    meta = {"scorer_version": SCORER_VERSION, "source_run": str(args.run),
            "source_results_sha256": file_digest(source),
            "source_metadata_sha256": file_digest(args.run / "metadata.json"),
            "protocol_sha256": file_digest(args.protocol),
            "protocol_addendum_sha256": file_digest(args.protocol.with_name("public_memory_protocol_addendum.json")),
            "harness_sha256": file_digest(Path(__file__)), "runtime": runtime_manifest(),
            "config": config, "data": pin,
            "method": "Rebuild source pages, authenticate original saved returned spans, and recompute evidence metrics. No retrieval/model calls. Latency and context sizes remain the original observations."}
    (args.output / "metadata.json").write_text(json.dumps(meta, indent=2) + "\n")
    rows = {group_id(dataset, row): row for row in load_data(args.input)}
    by_group = defaultdict(list)
    for record in records:
        by_group[record["group_id"]].append(record)
    rescored = []
    output_file = args.output / "metrics.jsonl"
    with output_file.open("w", encoding="utf-8") as output:
        for gid in selected["group_ids"]:
            corpus = (locomo_corpus if dataset == "locomo" else longmemeval_corpus)(rows[gid])
            queries = {q.id: q for q in corpus.queries}
            database = args.output / "source.db"
            with MemoryBook(database, segmentation=config["segmentation"], max_page_chars=900, min_page_chars=400, cache_size=0) as book:
                for session in corpus.sessions:
                    book.ingest(session)
                for record in by_group[gid]:
                    returned, pages = authenticated_ranges(book, record)
                    metrics = score_query(queries[record["case_id"]], corpus.units, returned, pages)
                    item = {key: record[key] for key in ("dataset", "case_id", "group_id", "split", "category", "context_chars", "retrieval_seconds")}
                    item.update(metrics=metrics, source_record_sha256=digest(canonical(record)))
                    output.write(json.dumps(item, ensure_ascii=False) + "\n")
                    rescored.append(item)
            for suffix in ("", "-wal", "-shm"):
                Path(str(database) + suffix).unlink(missing_ok=True)
    summary = {"complete": True, "scorer_version": SCORER_VERSION, "dataset": dataset, "split": split,
               "metric_scope": "retrieval evidence diagnostic; no answer model or official leaderboard scoring",
               "config": config, "overall": summarize(rescored),
               "by_category": {category: summarize([r for r in rescored if r["category"] == category]) for category in sorted({r["category"] for r in rescored})},
               "case_ids_sha256": digest(canonical([r["case_id"] for r in rescored])),
               "metrics_sha256": file_digest(output_file), "source_results_sha256": file_digest(source),
               "completed_at": datetime.now(timezone.utc).isoformat()}
    if dataset == "longmemeval" and split == "test":
        summary["family_strata"] = family_strata_summary(rescored, args.protocol)
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({"complete": True, "summary": str(args.output / "summary.json"), "overall": summary["overall"]}), flush=True)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    freezing = sub.add_parser("freeze", help="freeze pinned data, split IDs and baseline before looking at results")
    freezing.add_argument("--locomo", type=Path)
    freezing.add_argument("--longmemeval", type=Path)
    freezing.add_argument("--output", type=Path, required=True)
    running = sub.add_parser("run", help="run label-isolated retrieval diagnostics")
    running.add_argument("--dataset", choices=PINS, required=True)
    running.add_argument("--input", type=Path, required=True)
    running.add_argument("--protocol", type=Path, default=Path("benchmarks/public_memory_protocol.json"))
    running.add_argument("--output", type=Path, required=True)
    running.add_argument("--split", choices=["development", "test"], default="development")
    running.add_argument("--allow-test", action="store_true")
    running.add_argument("--keep-databases", action="store_true", help="retain rebuildable per-group databases (large for LongMemEval)")
    running.add_argument("--segmentation", choices=["adaptive", "turn", "session"], default="adaptive")
    running.add_argument("--budget-chars", type=int, default=2400)
    running.add_argument("--limit", type=int, default=5)
    running.add_argument("--coverage", action="store_true")
    running.add_argument("--recall-function", help="optional module:function with MemoryBook.recall-compatible keyword args")
    running.add_argument("--recall-options", default="{}", help="JSON keyword options; no query/scope override")
    running.add_argument("--label", default="native-baseline")
    rescoring = sub.add_parser("rescore", help="authenticate and rescore a saved complete run without rerunning retrieval")
    rescoring.add_argument("--run", type=Path, required=True)
    rescoring.add_argument("--input", type=Path, required=True)
    rescoring.add_argument("--protocol", type=Path, default=Path("benchmarks/public_memory_protocol.json"))
    rescoring.add_argument("--output", type=Path, required=True)
    rescoring.add_argument("--allow-test", action="store_true")
    args = parser.parse_args()
    if args.command == "freeze":
        paths = {name: getattr(args, name) for name in PINS if getattr(args, name)}
        if not paths:
            parser.error("at least one data path is required")
        protocol = freeze(paths, args.output)
        print(json.dumps({name: {part: {"groups": v["groups"], "queries": v["queries"]} for part, v in item["splits"].items()} for name, item in protocol["datasets"].items()}))
    elif args.command == "run":
        run(args)
    else:
        rescore(args)


if __name__ == "__main__":
    main()
