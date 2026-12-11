"""Fresh paired inference on the pre-existing development conversations 0–1.

The original baseline is executed independently with its original 40-candidate
batches. Hybrid inference repeats that baseline block separately from its extra
semantic candidates, and an exact ranking check detects accidental drift.
"""
import argparse
from dataclasses import asdict
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import sys
import time

from benchmarks.dialogue_multihop import HybridDialogue, HybridSelection, select_hybrid
from memory_book._text_backend import NATIVE
from memory_book.semantic import SemanticModel

parser = argparse.ArgumentParser()
parser.add_argument("dataset", type=Path)
parser.add_argument("reranker", type=Path)
parser.add_argument("embedding", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
raw = args.dataset.read_bytes()
if hashlib.sha256(raw).hexdigest() != "79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4":
    raise ValueError("dataset hash mismatch")
if NATIVE is None:
    raise RuntimeError("native backend required for baseline equivalence")
data = json.loads(raw)[:2]
root = Path(__file__).resolve().parents[4]
frozen = root / "benchmarks/reports/round3-20261210/dialogue-neural"
sys.path.insert(0, str(frozen))
import neural_dialogue
from rerank import CrossEncoder
args.output.mkdir(parents=True, exist_ok=False)
configurations = [("frozen-neural-fresh", None)] + [
    (f"hybrid40-mix{mix}-fusion{weight}-protect3",
     HybridSelection(context_mix=mix, fusion_weight=weight, protected=3))
    for mix in (0.5, 0.75) for weight in (0, 4, 8, 12)
]
reranker = CrossEncoder(args.reranker)
embedding = SemanticModel(args.embedding)
neural_dialogue._MODEL = reranker
provenance = {
    "kind": "fresh paired development inference; no remaining conversations used",
    "developmentConversations": [0, 1],
    "datasetSha256": hashlib.sha256(raw).hexdigest(),
    "baseline": "frozen neural40 independently executed; exact first40 inference batches retained",
    "configurations": [{"name": name, "selection": asdict(c) if c else None} for name, c in configurations],
    "models": {"reranker": json.loads((args.reranker / "manifest.json").read_text()),
               "embedding": embedding.identity},
    "runtime": {"python": sys.version, "platform": platform.platform(),
                "packages": {name: importlib.metadata.version(name)
                             for name in ("onnxruntime", "tokenizers", "numpy")}},
    "sourceSha256": {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
                     for path in (root / "benchmarks/dialogue_multihop.py", Path(__file__))},
    "sourceReceipt": "development features and baseline timings are measured; per-configuration timings are not separately inferred",
}
(args.output / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")
all_features, baseline_ranks, timings = [], [], []
started = time.perf_counter()
for ci, conversation in enumerate(data):
    baseline = neural_dialogue.Dialogue()
    hybrid = HybridDialogue(reranker, embedding)
    sessions = [v for k, v in conversation["conversation"].items()
                if isinstance(v, list) and not k.endswith("_date_time")]
    sessions = [[turn for turn in session if turn.get("dia_id")] for session in sessions]
    try:
        index_started = time.perf_counter()
        for session in sessions:
            baseline.add([(turn["speaker"], turn["text"]) for turn in session])
        baseline.flush()
        baseline_index = time.perf_counter() - index_started
        index_started = time.perf_counter()
        for session in sessions:
            hybrid.add([(turn["speaker"], turn["text"]) for turn in session])
        hybrid.flush()
        hybrid_index = time.perf_counter() - index_started
        features, ranks, query_timings = [], [], []
        for qi, q in enumerate(conversation["qa"]):
            tick = time.perf_counter()
            original = baseline.search(q["question"], 10)
            baseline_ms = 1000 * (time.perf_counter() - tick)
            tick = time.perf_counter()
            feature = hybrid.hybrid_features(q["question"])
            hybrid_ms = 1000 * (time.perf_counter() - tick)
            replayed = select_hybrid(q["question"], **feature, selection=None)
            if original != replayed:
                raise ValueError(f"frozen baseline drift at development query {ci}:{qi}")
            features.append(feature)
            ranks.append(original)
            query_timings.append({"baselineMs": baseline_ms, "hybridFeatureMs": hybrid_ms,
                                  "candidateCount": len(feature["positions"])})
            if qi % 20 == 0:
                print(f"development conversation={ci} question={qi} seconds={time.perf_counter()-started:.1f}", flush=True)
        all_features.append(features)
        baseline_ranks.append(ranks)
        timings.append({"baselineIndexSeconds": baseline_index, "hybridIndexSeconds": hybrid_index,
                        "queries": query_timings})
        (args.output / "features.json").write_text(json.dumps(all_features, separators=(",", ":")) + "\n")
        (args.output / "timings.json").write_text(json.dumps(timings, separators=(",", ":")) + "\n")
    finally:
        baseline.close()
        hybrid.close()
trials = []
for name, configuration in configurations:
    results = [[select_hybrid(q["question"], **f, selection=configuration)
                for q, f in zip(c["qa"], fs, strict=True)]
               for c, fs in zip(data, all_features, strict=True)]
    if configuration is None and results != baseline_ranks:
        raise ValueError("baseline replay changed")
    trials.append({"name": name, "selection": asdict(configuration) if configuration else None,
                   "results": results})
(args.output / "ranks.json").write_text(json.dumps(trials, separators=(",", ":")) + "\n")
(args.output / "completion.json").write_text(json.dumps({"status": "complete", "questions": 304,
    "seconds": time.perf_counter()-started, "allFrozenBaselineRanksMatched": True}, indent=2) + "\n")
print(args.output, flush=True)
