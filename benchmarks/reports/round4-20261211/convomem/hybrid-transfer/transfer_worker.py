"""Source-only transfer of the unchanged, already frozen LoCoMo hybrid."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import sys
from time import perf_counter
import uuid

HERE = Path(__file__).resolve().parent
NATIVE_REPORT = HERE.parent
REPOSITORY = HERE.parents[4]
sys.path.insert(0, str(REPOSITORY))
sys.path.insert(0, str(NATIVE_REPORT))
from native_worker import cap_for_count, require, sha, source_count


def utc():
    return datetime.now(timezone.utc).isoformat()


def query_once(query, reranker, embedding, selection):
    """A new model-backed source scope for every single question."""
    from benchmarks.dialogue_multihop import HybridDialogue

    count = source_count(query)
    cap = cap_for_count(count)
    started = perf_counter()
    engine = HybridDialogue(reranker, embedding, selection)
    original_ordinals, expected = [], {}
    try:
        for original_ordinal, session in enumerate(query["sessions"]):
            if not session:
                continue
            ordinal = len(original_ordinals)
            original_ordinals.append(original_ordinal)
            engine.add([(message["speaker"], message["text"]) for message in session])
            expected[ordinal] = [{"role": "user", "content": f"{m['speaker']}: {m['text']}"} for m in session]
        engine.flush()
        coordinates = {(ordinal, turn) for ordinal, messages in expected.items() for turn in range(len(messages))}
        require(len(engine.keys) == count and set(engine.keys.values()) == coordinates,
                "Original source-message/page bijection failed")
        require(set(engine.raw) == coordinates, "Model source coordinates differ from original messages")
        require(set(engine._vector_keys) == coordinates, "Semantic source coverage differs from original messages")
        stored = list(engine.book.db.execute("SELECT external_id, project_id, raw_json FROM sessions"))
        require(len(stored) == len(expected), "Fresh source scope has wrong session count")
        seen = set()
        for row in stored:
            ordinal = int(row["external_id"])
            require(row["project_id"] == "chat" and ordinal in expected and ordinal not in seen,
                    "Stored source escaped the fresh query scope")
            seen.add(ordinal)
            require(json.loads(row["raw_json"])["messages"] == expected[ordinal], "Stored original source bytes changed")
        for (ordinal, turn), (speaker, text) in engine.raw.items():
            require(f"{speaker}: {text}" == expected[ordinal][turn]["content"], "Model source text differs from original message")
        index_ms = (perf_counter() - started) * 1000
        tick = perf_counter()
        found = engine.search(query["question"], cap)
        latency_ms = (perf_counter() - tick) * 1000
        require(len(found) <= cap and len(set(found)) == len(found), "Over-budget or duplicate output")
        require(all(key in coordinates for key in found), "Output source coordinate escaped the query scope")
        return {"sourceMessages": count, "indexedMessages": len(engine.keys), "semanticSources": len(set(engine._vector_keys)),
                "effectiveCap": cap, "sourceAudit": True,
                "coordinates": [[original_ordinals[ordinal], turn] for ordinal, turn in found],
                "indexLatencyMs": index_ms, "latencyMs": latency_ms}
    finally:
        engine.close()


def load_models(freeze, model_root):
    import memory_book
    from memory_book._text_backend import NATIVE
    from memory_book.semantic import SemanticModel
    from benchmarks.dialogue_multihop import HybridSelection

    require(NATIVE is not None, "Native backend required")
    require(sys.version_info[:2] == (3, 12), "Frozen Python 3.12 runtime required")
    for rel, expected in freeze["sourceHashes"].items():
        require(sha((REPOSITORY / rel).read_bytes()) == expected, f"Frozen source mismatch: {rel}")
    core = Path(memory_book.__file__).resolve().parent
    for rel, expected in freeze["coreSourceHashes"].items():
        require(sha((core / rel).read_bytes()) == expected, f"Core source mismatch: {rel}")
    require(sha(Path(NATIVE.__file__).read_bytes()) == freeze["runtime"]["nativeBinarySha256"], "Native binary changed")
    for name in ("onnxruntime", "tokenizers", "numpy"):
        require(importlib.metadata.version(name) == freeze["runtime"][name], f"Numerical runtime mismatch: {name}")
    reranker_root, embedding_root = model_root / "reranker", model_root / "embedding"
    require(json.loads((reranker_root / "manifest.json").read_bytes()) == freeze["models"]["reranker"], "Reranker identity differs")
    for name, pin in freeze["models"]["reranker"]["files"].items():
        raw = (reranker_root / name).read_bytes()
        require(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], f"Reranker bytes changed: {name}")
    for pin in freeze["models"]["embedding"]["files"]:
        raw = (embedding_root / pin["path"]).read_bytes()
        require(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], f"Embedding bytes changed: {pin['path']}")
    sys.path.insert(0, str(REPOSITORY / "benchmarks/reports/round3-20261210/dialogue-neural"))
    from rerank import CrossEncoder
    tick = perf_counter()
    reranker = CrossEncoder(reranker_root)
    embedding = SemanticModel(embedding_root)
    require(embedding.identity == freeze["models"]["embedding"], "Loaded embedding identity differs")
    selection = HybridSelection(**freeze["selection"])
    return reranker, embedding, selection, (perf_counter() - tick) * 1000


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-input", required=True, type=Path)
    parser.add_argument("--freeze", required=True, type=Path)
    parser.add_argument("--model-root", required=True, type=Path)
    parser.add_argument("--trial", required=True, type=int, choices=(1, 2, 3))
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    freeze_raw = args.freeze.read_bytes()
    freeze = json.loads(freeze_raw)
    require(freeze["variant"] == "frozen-hybrid-transfer", "Wrong experiment freeze")
    payload = args.source_input.read_bytes()
    require(sha(payload) == freeze["inputs"]["sourceOnly"]["sha256"], "Source-only input changed")
    queries = json.loads(payload)
    require(type(queries) is list and len(queries) == 525, "Full 525-question input required")
    for query in queries:
        source_count(query)
    require(not args.out.exists() and not args.out.is_symlink(), "Output must be new; no overwriting trials")
    out = args.out.resolve()
    for protected in (args.source_input.resolve(), args.freeze.resolve(), args.model_root.resolve()):
        require(out != protected and out not in protected.parents and protected not in out.parents, "Output aliases a protected source/model path")
    if args.trial > 1:
        gate_path = args.out.parent / "trial-1/audit.json"
        gate = json.loads(gate_path.read_bytes())
        require(gate["freezeSha256"] == sha(freeze_raw) and gate["nativeNonRegression"] is True,
                "Trial 1 must pass the predeclared native non-regression gate")
        first_complete = json.loads((args.out.parent / "trial-1/completion.json").read_bytes())
        require(gate["rawSha256"] == first_complete["rawSha256"] and
                gate["rawSha256"] == sha((args.out.parent / "trial-1/retrieval.jsonl").read_bytes()),
                "First-trial gate no longer binds preserved raw evidence")
    reranker, embedding, selection, model_ms = load_models(freeze, args.model_root)
    args.out.mkdir(parents=True, exist_ok=False)
    identity = {"trial": args.trial, "executionId": str(uuid.uuid4()), "pid": os.getpid(),
                "startedAt": utc(), "freezeSha256": sha(freeze_raw), "sourceOnlySha256": sha(payload),
                "modelLoadMs": model_ms, "runtime": {"python": sys.version, "platform": platform.platform(),
                 **{name: importlib.metadata.version(name) for name in ("onnxruntime", "tokenizers", "numpy")}}}
    (args.out / "started.json").write_text(json.dumps(identity, indent=2) + "\n")
    started = perf_counter()
    raw_file = args.out / "retrieval.jsonl"
    with raw_file.open("x", encoding="utf-8") as handle:
        for index, query in enumerate(queries):
            row = {"index": index, **query_once(query, reranker, embedding, selection)}
            handle.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
            handle.flush()
            if (index + 1) % 25 == 0:
                print(json.dumps({"trial": args.trial, "completed": index + 1, "total": 525,
                                  "elapsedSeconds": perf_counter() - started}), flush=True)
    completion = {**identity, "completedAt": utc(), "inputQuestions": 525,
                  "durationMs": (perf_counter() - started) * 1000,
                  "rawSha256": sha(raw_file.read_bytes()), "status": "complete: all 525 fresh source-only hybrid queries"}
    (args.out / "completion.json").write_text(json.dumps(completion, indent=2) + "\n")
    print(json.dumps({"trial": args.trial, "completed": 525, "durationMs": completion["durationMs"]}), flush=True)


if __name__ == "__main__":
    main()
