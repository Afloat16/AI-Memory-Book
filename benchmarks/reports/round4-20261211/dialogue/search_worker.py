"""Label-free worker for paired frozen-baseline and semantic-union inference."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import sqlite3
import sys
import time

import memory_book
from memory_book import __version__
from memory_book._text_backend import NATIVE
from memory_book.semantic import SemanticModel
from benchmarks.dialogue_multihop import HybridDialogue, HybridSelection, select_hybrid

parser = argparse.ArgumentParser()
parser.add_argument("variant", choices=("baseline", "hybrid", "paired"))
parser.add_argument("freeze", type=Path)
args = parser.parse_args()
root = Path(__file__).resolve().parents[4]
freeze = json.loads(args.freeze.read_bytes())
for name, expected in freeze["sourceHashes"].items():
    path = root / name
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError("source freeze mismatch: " + name)
core = Path(memory_book.__file__).resolve().parent
for name, expected in freeze["coreSourceHashes"].items():
    if hashlib.sha256((core / name).read_bytes()).hexdigest() != expected:
        raise ValueError("loaded core source freeze mismatch: " + name)
if NATIVE is None:
    raise RuntimeError("native backend required")
sys.path.insert(0, str(root / "benchmarks/reports/round3-20261210/dialogue-neural"))
import neural_dialogue
from rerank import CrossEncoder

start = time.perf_counter()
reranker_directory = Path(os.environ["MEMORY_BOOK_RERANK_MODEL"])
if json.loads((reranker_directory / "manifest.json").read_bytes()) != freeze["models"]["reranker"]:
    raise ValueError("reranker identity differs from the frozen candidate")
for name, entry in freeze["models"]["reranker"]["files"].items():
    content = (reranker_directory / name).read_bytes()
    if len(content) != entry["bytes"] or hashlib.sha256(content).hexdigest() != entry["sha256"]:
        raise ValueError("reranker model bytes differ from freeze: " + name)
reranker = CrossEncoder(reranker_directory)
neural_dialogue._MODEL = reranker
embedding = (SemanticModel(os.environ["MEMORY_BOOK_EMBEDDING_MODEL"])
             if args.variant != "baseline" else None)
if embedding is not None and embedding.identity != freeze["models"]["embedding"]:
    raise ValueError("embedding identity differs from the frozen candidate")
models_seconds = time.perf_counter() - start
selection = HybridSelection(**freeze["selection"])
payload = json.load(sys.stdin)
results = []
for ci, task in enumerate(payload):
    if set(task) != {"sessions", "queries"}:
        raise ValueError("worker accepts raw sessions and question strings only")
    if not isinstance(task["sessions"], list) or not isinstance(task["queries"], list):
        raise ValueError("sessions and queries must be lists")
    engine = (neural_dialogue.Dialogue() if args.variant == "baseline"
              else HybridDialogue(reranker, embedding, selection))
    try:
        tick = time.perf_counter()
        for session in task["sessions"]:
            if not isinstance(session, list) or any(not isinstance(row, list) or len(row) != 2 or
                   any(not isinstance(value, str) for value in row) for row in session):
                raise ValueError("each turn must contain only speaker and original text")
            engine.add(session)
        engine.flush()
        index_seconds = time.perf_counter() - tick
        rows = []
        for qi, question in enumerate(task["queries"]):
            if not isinstance(question, str):
                raise ValueError("each query must be a string")
            tick = time.perf_counter()
            if args.variant == "paired":
                features = engine.hybrid_features(question)
                positions = select_hybrid(question, **features, selection=selection)
                candidate_ms = 1000 * (time.perf_counter() - tick)
                original_positions = select_hybrid(question, **features, selection=None)
                rows.append([positions, candidate_ms, original_positions])
            else:
                positions = engine.search(question, 10)
                rows.append([positions, 1000 * (time.perf_counter() - tick)])
            if qi % 50 == 0:
                print(f"{args.variant} conversation={ci} question={qi} elapsed={time.perf_counter()-start:.1f}s",
                      file=sys.stderr, flush=True)
        results.append({"rows": rows, "index_seconds": index_seconds})
    finally:
        engine.close()
json.dump({"results": results, "seconds": time.perf_counter()-start,
           "modelsSeconds": models_seconds, "sqlite": sqlite3.sqlite_version,
           "python": sys.version, "memory_book": __version__,
           "runtime": {name: importlib.metadata.version(name)
                       for name in ("onnxruntime", "tokenizers", "numpy")},
           "sourceHashes": freeze["sourceHashes"], "coreSourceHashes": freeze["coreSourceHashes"]}, sys.stdout)
