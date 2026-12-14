"""Frozen export comparison using source-only inputs and common candidate geometry.

This is a paired model-export experiment, not an end-to-end latency comparison.
No evaluator input, question ID, answer, category or gold is read here.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import importlib.metadata
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import sys
from time import perf_counter
import uuid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OLD = ROOT / "benchmarks/reports/round5-20261211/convomem-quality"
NAMES = ("control", "u8u8", "fp32")
SELECTION = {"dense_candidates": 40, "context_mix": .25, "fusion_weight": 0,
             "protected": 5, "neighbor_penalty": 0}
MODEL_PINS = {
    "control": ("3573b6b9593cb2f75987a31815d409ca3dd8808629118fd20451bb1a5d90cec7", 23200716),
    "u8u8": ("c80a8b34256ea453093d612e3ac48d3d965a0c0a48c7906709af8b8e28461bf9", 23200716),
    "fp32": ("5d3e70fd0c9ff14b9b5169a51e957b7a9c74897afd0a35ce4bd318150c1d4d4a", 91011230),
}
TOKENIZER_PIN = ("d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66", 711396)


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def utc():
    return datetime.now(timezone.utc).isoformat()


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode()


def checked_child(root, rel):
    child = (root / rel).resolve()
    require(child != root.resolve() and root.resolve() in child.parents, "Pinned path escapes its root")
    return child


def check_pin(path, pin):
    require(path.is_file() and path.stat().st_size == pin["bytes"] and sha(path) == pin["sha256"],
            "Pinned bytes changed: " + str(path))


def new_output(path, protected):
    require(not path.exists() and not path.is_symlink(), "Fresh output directory required")
    out = path.resolve()
    for item in protected:
        item = item.resolve()
        require(out != item and out not in item.parents and item not in out.parents,
                "Output aliases protected inputs/models")


class ExportCrossEncoder:
    """Identical old tokenization, padding, batching and CPU thread settings."""
    def __init__(self, root):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer
        self.np = np
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(root / "rerank.onnx"), sess_options=options,
                                            providers=["CPUExecutionProvider"])
        self.tokenizer = Tokenizer.from_file(str(root / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=384, strategy="longest_first")
        self.tokenizer.enable_padding()

    def predict(self, query, passages):
        result = []
        for offset in range(0, len(passages), 16):
            encoded = self.tokenizer.encode_batch([(query, p) for p in passages[offset:offset + 16]])
            features = {name: self.np.asarray([getattr(e, field) for e in encoded], dtype=self.np.int64)
                        for name, field in (("input_ids", "ids"), ("attention_mask", "attention_mask"),
                                            ("token_type_ids", "type_ids"))}
            result.extend(self.session.run(None, features)[0].reshape(-1).tolist())
        return result


class MultiReranker:
    """Fan the exact same predict call into every frozen export; return control."""
    def __init__(self, models):
        require(tuple(models) == NAMES, "Model set/order changed")
        self.models, self.calls = models, []

    def reset(self):
        self.calls = []

    def predict(self, query, passages):
        require(type(query) is str and all(type(p) is str for p in passages), "Non-source model input")
        immutable = tuple(passages)
        record = {"passages": len(immutable),
                  "inputSha256": hashlib.sha256(json_bytes([query, immutable])).hexdigest(),
                  "logits": {}, "observedPredictMs": {}}
        for name, model in self.models.items():
            started = perf_counter()
            values = list(model.predict(query, list(immutable)))
            require(len(values) == len(immutable) and all(math.isfinite(v) for v in values),
                    "Nonfinite or incomplete logits: " + name)
            record["logits"][name] = values
            record["observedPredictMs"][name] = 1000 * (perf_counter() - started)
        self.calls.append(record)
        return list(record["logits"]["control"])


def feature_exports(features, calls):
    """Check the old baseline/extra, own/context call boundaries before mapping."""
    n, baseline = len(features["positions"]), features["baseline_count"]
    require(type(baseline) is int and 0 <= baseline <= min(40, n), "Invalid baseline geometry")
    block_sizes = [size for size in (baseline, n - baseline) if size]
    require([c["passages"] for c in calls] == [size for size in block_sizes for _ in (0, 1)],
            "Original reranker predict boundaries changed")
    result = {}
    for name in NAMES:
        own = [v for c in calls[::2] for v in c["logits"][name]]
        context = [v for c in calls[1::2] for v in c["logits"][name]]
        require(len(own) == len(context) == n, "Export feature length changed")
        require(all(math.isfinite(v) for v in own + context), "Nonfinite export feature")
        result[name] = {**features, "own": own, "context": context}
    require(result["control"]["own"] == features["own"] and
            result["control"]["context"] == features["context"], "Control logits mapping differs")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-input", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--model-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    plan, old = read(args.plan), read(OLD / "development-freeze.json")
    pins = plan["inputs"]
    require(sha(OLD / "development-freeze.json") == pins["featureFreezeSha256"], "Original development freeze changed")
    require(sha(args.source_input) == pins["sourceOnlySha256"], "Source-only input changed")
    require(plan["selection"] == SELECTION, "Selection changed")
    require(tuple(m["name"] for m in plan["models"]) == NAMES, "Fixed export set/order changed")
    require(pins["full"] == 525 and pins["development"] == 105 and
            pins["developmentScoreable"] == 76 and pins["developmentMessages"] == 4822, "Population changed")
    indices = old["developmentIndices"]
    require(indices == sorted(set(indices)) and len(indices) == 105, "Development split changed")
    require(bool(plan["sourceHashes"]), "Frozen source closure required")
    require(plan["coreSourceHashes"] == old["coreSourceHashes"], "Original core source closure changed")
    for rel, digest in plan["sourceHashes"].items():
        require(sha(checked_child(ROOT, rel)) == digest, "Source changed: " + rel)
    for rel in ("benchmarks/dialogue_multihop.py", "benchmarks/dialogue_retrieval.py",
                "benchmarks/reports/round5-20261211/convomem-quality/collect_features.py"):
        require(sha(ROOT / rel) == old["sourceHashes"][rel], "Original collector/selector changed")
    new_output(args.output, [args.plan, args.source_input, args.model_root])
    for model in plan["models"]:
        directory = checked_child(args.model_root, model["directory"])
        for name, pin in model["files"].items():
            check_pin(checked_child(directory, name), pin)
        mp, tp = model["files"]["rerank.onnx"], model["files"]["tokenizer.json"]
        require((mp["sha256"], mp["bytes"]) == MODEL_PINS[model["name"]], "Undeclared model export")
        require((tp["sha256"], tp["bytes"]) == TOKENIZER_PIN, "Tokenizer changed")
    require(plan["embedding"] == old["models"]["embedding"], "Embedding identity changed")
    embedding_root = args.model_root / "embedding"
    for pin in plan["embedding"]["files"]:
        check_pin(checked_child(embedding_root, pin["path"]), pin)
    sys.path.insert(0, str(ROOT))
    spec = importlib.util.spec_from_file_location("portable_model_original_collector", OLD / "collect_features.py")
    collector = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(collector)
    from benchmarks.dialogue_multihop import HybridSelection, select_hybrid
    import memory_book
    from memory_book._text_backend import NATIVE
    from memory_book.semantic import SemanticModel
    require(NATIVE is not None, "Native backend required")
    core = Path(memory_book.__file__).resolve().parent
    for rel, digest in plan["coreSourceHashes"].items():
        require(sha(checked_child(core, rel)) == digest, "Core source changed: " + rel)
    actual = {"python": sys.version, "nativeBinarySha256": sha(Path(NATIVE.__file__)),
              **{name: importlib.metadata.version(name) for name in ("onnxruntime", "tokenizers", "numpy")}}
    require(set(plan["runtime"]) == set(actual) and all(actual[k] == v for k, v in plan["runtime"].items()),
            "Frozen numerical runtime changed")
    portable_path = OLD / "portable/replay.py"
    portable_spec = importlib.util.spec_from_file_location("r7_runtime_observer", portable_path)
    portable = importlib.util.module_from_spec(portable_spec)
    portable_spec.loader.exec_module(portable)
    runtime_detail, installed_files, runtime_locations = portable.capture_runtime(read(OLD / "full-freeze.json"))
    require(runtime_detail == plan["runtimeFingerprint"], "Published CPU/package runtime fingerprint changed")
    queries = read(args.source_input)
    require(type(queries) is list and len(queries) == 525, "Full source-only input required")
    for query in queries:
        collector.source_count(query)
    models = {m["name"]: ExportCrossEncoder(checked_child(args.model_root, m["directory"])) for m in plan["models"]}
    multi, embedding = MultiReranker(models), SemanticModel(embedding_root)
    require(embedding.identity == plan["embedding"], "Loaded embedding identity changed")
    selection = HybridSelection(**SELECTION)
    args.output.mkdir(parents=True, exist_ok=False)
    runtime_file = args.output / "runtime-files.json.gz"
    with runtime_file.open("xb") as handle:
        with gzip.GzipFile(fileobj=handle, mode="wb", filename="", mtime=0, compresslevel=9) as compressed:
            compressed.write(json_bytes({"runtime": runtime_detail, "installedFiles": installed_files,
                                         "locations": runtime_locations}))
    sessions = {name: portable.session_settings(model.session) for name, model in models.items()}
    sessions["embedding"] = portable.session_settings(embedding.session)
    require(all(v["providers"] == ["CPUExecutionProvider"] for v in sessions.values()), "Non-CPU session")
    require(all((sessions[name]["intraOpThreads"], sessions[name]["interOpThreads"]) == (2, 1)
                for name in NAMES), "Reranker thread settings changed")
    require((sessions["embedding"]["intraOpThreads"], sessions["embedding"]["interOpThreads"]) == (1, 1),
            "Embedding thread settings changed")
    identity = {"executionId": str(uuid.uuid4()), "pid": os.getpid(), "startedAt": utc(),
                "planSha256": sha(args.plan), "sourceOnlySha256": sha(args.source_input),
                "developmentIndices": indices, "inputQuestions": 105, "runtime": actual,
                "platform": platform.platform(), "machine": platform.machine(),
                "runtimeFingerprint": runtime_detail, "runtimeFilesSha256": sha(runtime_file),
                "actualSessionSettings": sessions,
                "sourceIsolation": "Only source-only.json opened; no evaluator, IDs, categories or gold",
                "perModelEndToEndLatencyMeasured": False,
                "pairing": "Common fresh embedding/candidate geometry per query; exact shared predict calls"}
    (args.output / "started.json").write_bytes(json_bytes(identity))
    results, messages = {name: [] for name in NAMES}, 0
    started = perf_counter()
    target = args.output / "features.jsonl.gz"
    with target.open("xb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0, compresslevel=9) as stream:
            for completed, index in enumerate(indices, 1):
                multi.reset()
                query = queries[index]
                record = collector.collect(query, multi, embedding, selection)
                exports = feature_exports(record["features"], multi.calls)
                ordinals, cap = record["originalOrdinals"], record["effectiveCap"]
                originals = {(si, ti) for si, session in enumerate(query["sessions"]) for ti in range(len(session))}
                for name, features in exports.items():
                    chosen = select_hybrid(query["question"], **features, selection=selection, limit=cap)
                    coordinates = [[ordinals[si], ti] for si, ti in chosen]
                    require(len(coordinates) <= cap and len({tuple(p) for p in coordinates}) == len(coordinates) and
                            all(tuple(p) in originals for p in coordinates), "Output contract changed")
                    results[name].append({"index": index, "sourceMessages": record["sourceMessages"],
                                          "effectiveCap": cap, "sourceAudit": True, "coordinates": coordinates})
                stream.write(json_bytes({"index": index, **record, "exportFeatures": exports,
                                         "rerankerCalls": multi.calls}))
                stream.flush()
                messages += record["sourceMessages"]
                if completed % 10 == 0 or completed == 105:
                    print(json.dumps({"completed": completed, "total": 105,
                                      "elapsedSeconds": perf_counter() - started}), flush=True)
    require(messages == 4822, "Development source denominator changed")
    ranks = {"planSha256": sha(args.plan), "sourceOnlySha256": sha(args.source_input),
             "featuresSha256": sha(target), "inputQuestions": 105, "sourceMessages": messages,
             "executionId": identity["executionId"], "perModelEndToEndLatencyMeasured": False,
             "candidates": results}
    (args.output / "rankings.json").write_bytes(json_bytes(ranks))
    completion = {**identity, "completedAt": utc(), "durationMs": 1000 * (perf_counter() - started),
                  "sourceMessages": messages, "featuresSha256": sha(target),
                  "rankingsSha256": sha(args.output / "rankings.json"),
                  "status": "COMPLETE_PAIRED_DEVELOPMENT_105", "scoringExecuted": False}
    (args.output / "completion.json").write_bytes(json_bytes(completion))


if __name__ == "__main__":
    main()
