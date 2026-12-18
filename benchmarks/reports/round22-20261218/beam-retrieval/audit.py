"""Offline source-turn audit using the actual BEAM adapter and search dispatch.

A diagnostic only. No answer model, judge or benchmark score is involved.
"""

from collections import Counter, defaultdict
from contextlib import redirect_stdout
import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import duckdb
from beam.beam_ingestion import ingest_conversation, session_time_anchor, parse_time_anchor
from beam.beam_search import parse_probing_questions
from client_factory import create_client
from utils.search_helpers import dispatch_search, unpack_search_result
from benchmarks import thread_context
import paired

SNAPSHOT = "c0519be25907005ba873c927c50877471d550873039d96c041554d0075a78ace"
FRAME = "aimemorybook"


def flatten(ids):
    if isinstance(ids, dict):
        ids = list(ids.values())
    if isinstance(ids, list):
        for item in ids:
            yield from flatten(item)
    elif type(ids) is int:
        yield ids
    else:
        raise TypeError("Unexpected source ID")


def records(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SNAPSHOT:
        raise ValueError("Unexpected parquet file")
    table = duckdb.read_parquet(str(path))
    for row in table.fetchall():
        yield dict(zip(table.columns, row))


def source_data(conv):
    source = {}
    for session in conv["chat"]:
        date = parse_time_anchor(session_time_anchor(session)).strftime("%Y/%m/%d (%a) %H:%M")
        for turn in session:
            if turn["id"] in source:
                raise ValueError("Duplicate id")
            source[turn["id"]] = (date, turn["role"], turn["content"])
    return source


def check(path):
    total = defaultdict(Counter)
    dimensions = defaultdict(lambda: defaultdict(Counter))
    hashes = defaultdict(hashlib.sha256)
    counts = Counter()
    os.environ["AIMEMORYBOOK_READER"] = "0"
    methods = {"thread": thread_context.build_context, "paired": paired.build_context}
    for conv in records(path):
        source = source_data(conv)
        available = Counter(source.values())
        counts["conversations"] += 1
        counts["sessions"] += len(conv["chat"])
        counts["turns"] += len(source)
        counts["source_duplicate_occurrences"] += len(source) - len(available)
        with TemporaryDirectory() as d:
            os.environ["AIMEMORYBOOK_DIR"] = d
            with open(Path(d) / "progress", "w") as f, open(os.devnull, "w") as out, redirect_stdout(out):
                _, _, times, failed = ingest_conversation(conv, "audit", FRAME, set(), f)
            if failed or len(times) != len(conv["chat"]):
                raise AssertionError("Incomplete ingestion")
            client = create_client(FRAME)
            uid = "beam_exp_user_audit_" + str(conv["conversation_id"])
            for category, questions in parse_probing_questions(conv).items():
                for meta in questions:
                    q = meta["question"]
                    counts["questions"] += 1
                    counts["expected_grader_calls"] += (
                        1 if category == "event_ordering" else max(1, len(meta["rubric"]))
                    )
                    retrieved = {}
                    for name, build in methods.items():
                        with patch.object(thread_context, "build_context", build):
                            result = dispatch_search(FRAME, client, q, uid, 200)
                        _, _, answer, raw = unpack_search_result(result)
                        if answer or not raw.strip():
                            raise AssertionError("Unexpected search response")
                        blocks = [json.loads(s) for s in raw.split("\n")]
                        size = paired._size(blocks)
                        if size > 58000:
                            raise AssertionError("Exceeded byte budget")
                        hashes[name].update(hashlib.sha256(raw.encode()).digest())
                        emitted = Counter((b["date"], t["role"], t["content"])
                                          for b in blocks for t in b["turns"])
                        if emitted - available:
                            raise AssertionError("Unattributed source")
                        retrieved[name] = emitted
                        total[name]["context_bytes"] += size
                    if "source_chat_ids" not in meta:
                        counts["no_source_field"] += 1
                        continue
                    ids = set(flatten(meta["source_chat_ids"]))
                    if not ids:
                        counts["empty_source_field"] += 1
                        continue
                    targets = Counter(source[i] for i in ids)
                    counts["questions_with_sources"] += 1
                    counts["source_turns"] += sum(targets.values())
                    all_kept = {}
                    for name, emitted in retrieved.items():
                        hit = sum((targets & emitted).values())
                        all_kept[name] = not (targets - emitted)
                        for counter in (total[name], dimensions[category][name]):
                            counter["eligible"] += 1
                            counter["any_source"] += int(hit > 0)
                            counter["all_sources"] += int(all_kept[name])
                            counter["source_turns"] += sum(targets.values())
                            counter["retained_turns"] += hit
                    counts["both" if all(all_kept.values()) else
                           "thread_only" if all_kept["thread"] else
                           "paired_only" if all_kept["paired"] else "neither"] += 1
        print(counts["questions"], file=sys.stderr, flush=True)
    if counts["questions"] != 400 or counts["questions_with_sources"] != 355:
        raise AssertionError("Scope changed")
    return dict(scope=counts, result=total, by_dimension=dimensions,
                context_digest={k: v.hexdigest() for k, v in hashes.items()})


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1])), sort_keys=True, indent=2))
