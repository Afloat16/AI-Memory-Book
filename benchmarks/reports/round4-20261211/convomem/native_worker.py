"""Fresh, source-only native ConvoMem transfer. No evaluator input is read."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
from time import perf_counter
import uuid

HERE = Path(__file__).resolve().parent
REPOSITORY = HERE.parents[3]
sys.path.insert(0, str(REPOSITORY))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def utc():
    return datetime.now(timezone.utc).isoformat()


def source_count(query):
    require(type(query) is dict and set(query) == {"question", "sessions"}, "Worker input must contain only question and sessions")
    require(type(query["question"]) is str and type(query["sessions"]) is list, "Invalid source-only query")
    count = 0
    for session in query["sessions"]:
        require(type(session) is list, "Each session must be an ordered list")
        for message in session:
            require(type(message) is dict and set(message) == {"speaker", "text"}, "Message input includes non-source metadata")
            require(type(message["speaker"]) is str and type(message["text"]) is str, "Source message fields must be strings")
            count += 1
    return count


def cap_for_count(count):
    require(type(count) is int and count >= 0, "Source count must be a nonnegative integer")
    return min(10, max(0, count - 1))


def query_once(query):
    """Ingest original messages, audit source bijection, then perform one recall."""
    from benchmarks.dialogue_retrieval import Dialogue

    count = source_count(query)
    cap = cap_for_count(count)
    started = perf_counter()
    dialogue = Dialogue(variant="native")
    # Empty conversations contain no source units. Keep a reversible ordinal map
    # rather than inventing a dummy turn for the core's nonempty-session API.
    original_ordinals = []
    expected = {}
    try:
        for original_ordinal, session in enumerate(query["sessions"]):
            if not session:
                continue
            ordinal = len(original_ordinals)
            original_ordinals.append(original_ordinal)
            dialogue.add([(message["speaker"], message["text"]) for message in session])
            expected[ordinal] = [{"role": "user", "content": f"{m['speaker']}: {m['text']}"} for m in session]
        dialogue.flush()
        expected_coordinates = {(ordinal, turn) for ordinal, messages in expected.items() for turn in range(len(messages))}
        require(len(dialogue.keys) == count and set(dialogue.keys.values()) == expected_coordinates,
                "Original-message/page/source-coordinate bijection failed")
        stored = list(dialogue.book.db.execute("SELECT external_id, project_id, raw_json FROM sessions"))
        require(len(stored) == len(expected), "Fresh store session count changed")
        seen = set()
        for row in stored:
            ordinal = int(row["external_id"])
            require(row["project_id"] == "chat" and ordinal in expected and ordinal not in seen,
                    "Stored source is outside the isolated query scope")
            seen.add(ordinal)
            require(json.loads(row["raw_json"])["messages"] == expected[ordinal],
                    "Stored original speaker/text message bytes changed")
        index_ms = (perf_counter() - started) * 1000
        search_started = perf_counter()
        internal = dialogue.search(query["question"], cap)
        search_ms = (perf_counter() - search_started) * 1000
        require(len(internal) <= cap and len(set(internal)) == len(internal), "Duplicate or over-budget retrieval")
        require(all(key in expected_coordinates for key in internal), "Retrieved coordinate outside original query scope")
        coordinates = [[original_ordinals[ordinal], turn] for ordinal, turn in internal]
        return {"sourceMessages": count, "indexedMessages": len(dialogue.keys), "effectiveCap": cap,
                "sourceAudit": True, "coordinates": coordinates,
                "indexLatencyMs": index_ms, "latencyMs": search_ms}
    finally:
        dialogue.close()


def verify_environment(freeze):
    import memory_book
    from memory_book._text_backend import NATIVE

    require(NATIVE is not None, "The frozen native backend is mandatory")
    require(sys.version_info[:2] == (3, 12), "This experiment freezes Python 3.12")
    for rel, expected in freeze["sourceHashes"].items():
        require(sha((REPOSITORY / rel).read_bytes()) == expected, f"Frozen harness/retriever hash mismatch: {rel}")
    core = Path(memory_book.__file__).resolve().parent
    for rel, expected in freeze["coreSourceHashes"].items():
        require(sha((core / rel).read_bytes()) == expected, f"Frozen core source hash mismatch: {rel}")
    binary = Path(NATIVE.__file__).resolve()
    require(sha(binary.read_bytes()) == freeze["runtime"]["nativeBinarySha256"], "Frozen native binary changed")
    return {"python": sys.version, "platform": platform.platform(), "machine": platform.machine(),
            "memoryBookVersion": memory_book.__version__, "nativeBinarySha256": sha(binary.read_bytes()),
            "coreSourceHashesVerified": len(freeze["coreSourceHashes"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-input", required=True, type=Path)
    parser.add_argument("--freeze", required=True, type=Path)
    parser.add_argument("--trial", required=True, type=int, choices=(1, 2, 3))
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    freeze_raw = args.freeze.read_bytes()
    freeze = json.loads(freeze_raw)
    require(freeze["trials"] == 3 and freeze["variant"] == "native", "Unexpected frozen experiment")
    payload = args.source_input.read_bytes()
    require(sha(payload) == freeze["inputs"]["sourceOnly"]["sha256"], "Source-only input hash changed")
    queries = json.loads(payload)
    require(type(queries) is list and len(queries) == 525, "All 525 source-only queries must be present")
    for query in queries:
        source_count(query)
    runtime = verify_environment(freeze)
    require(not args.out.exists() and not args.out.is_symlink(), "Refusing to overwrite a trial or follow an output symlink")
    resolved = args.out.resolve()
    for protected in (args.source_input.resolve(), args.freeze.resolve()):
        require(resolved != protected and resolved not in protected.parents, "Output aliases an input")
    args.out.mkdir(parents=True, exist_ok=False)
    identity = {"trial": args.trial, "executionId": str(uuid.uuid4()), "pid": os.getpid(),
                "startedAt": utc(), "freezeSha256": sha(freeze_raw), "sourceOnlySha256": sha(payload),
                "runtime": runtime}
    (args.out / "started.json").write_text(json.dumps(identity, indent=2) + "\n")
    total_started = perf_counter()
    raw_file = args.out / "retrieval.jsonl"
    with raw_file.open("x", encoding="utf-8") as handle:
        for index, query in enumerate(queries):
            row = {"index": index, **query_once(query)}
            handle.write(json.dumps(row, separators=(",", ":"), ensure_ascii=False) + "\n")
            handle.flush()
            if (index + 1) % 100 == 0:
                print(json.dumps({"trial": args.trial, "completed": index + 1, "total": 525}), flush=True)
    completion = {**identity, "completedAt": utc(), "inputQuestions": len(queries),
                  "rawSha256": sha(raw_file.read_bytes()), "durationMs": (perf_counter() - total_started) * 1000,
                  "status": "complete: all 525 fresh source-only queries retrieved"}
    (args.out / "completion.json").write_text(json.dumps(completion, indent=2) + "\n")
    print(json.dumps({"trial": args.trial, "completed": 525, "seconds": completion["durationMs"] / 1000}), flush=True)


if __name__ == "__main__":
    main()
