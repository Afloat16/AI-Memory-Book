"""Observe cross-CPU logits on new synthetic text; no benchmark quality scoring."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import sys
from time import perf_counter
import uuid

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from runner import (ExportCrossEncoder, MODEL_PINS, NAMES, TOKENIZER_PIN,
                    checked_child, check_pin, json_bytes, new_output, require, sha)


def load_catalog(catalog_path):
    catalog = json.loads(catalog_path.read_bytes())
    require(tuple(m["name"] for m in catalog["models"]) == NAMES, "Fixed export set/order changed")
    for model in catalog["models"]:
        require(model["repository"] == "cross-encoder/ms-marco-MiniLM-L6-v2" and
                model["revision"] == "233902d25c440f23af6f7d6e94d2946bac0bee0a", "Model checkpoint changed")
        mp, tp = model["files"]["rerank.onnx"], model["files"]["tokenizer.json"]
        require((mp["sha256"], mp["bytes"]) == MODEL_PINS[model["name"]], "Model export changed")
        require((tp["sha256"], tp["bytes"]) == TOKENIZER_PIN, "Tokenizer changed")
    return catalog


def download_crossencoders(catalog_path, model_root):
    """Workflow helper: download only three fixed cross-encoders, never embedding."""
    import urllib.request
    catalog = load_catalog(catalog_path)
    model_root.mkdir(parents=True, exist_ok=True)
    receipts = []
    for model in catalog["models"]:
        directory = checked_child(model_root, model["directory"])
        directory.mkdir(parents=True, exist_ok=True)
        for name, pin in model["files"].items():
            target = checked_child(directory, name)
            require(not target.is_symlink(), "Symlink model target")
            url = ("https://huggingface.co/" + model["repository"] + "/resolve/" +
                   model["revision"] + "/" + pin.get("source", name))
            if not target.exists():
                partial = target.with_name(target.name + ".part")
                total = 0
                digest = hashlib.sha256()
                with urllib.request.urlopen(url, timeout=90) as response, partial.open("xb") as output:
                    while chunk := response.read(1024 * 1024):
                        total += len(chunk)
                        require(total <= pin["bytes"], "Oversized model download")
                        digest.update(chunk)
                        output.write(chunk)
                require(total == pin["bytes"] and digest.hexdigest() == pin["sha256"], "Downloaded bytes differ")
                partial.rename(target)
            check_pin(target, pin)
            receipt = {"model": model["name"], "path": name, "bytes": target.stat().st_size,
                       "sha256": sha(target), "url": url}
            receipts.append(receipt)
            print(json.dumps(receipt), flush=True)
    return {"catalogSha256": sha(catalog_path), "files": receipts,
            "embeddingDownloaded": False, "modelInferenceCalls": 0}


def cpu_observation():
    source = Path("/proc/cpuinfo")
    cpu_text = source.read_text() if source.is_file() else ""
    models, vendors, flags = set(), set(), set()
    for line in cpu_text.splitlines():
        key, separator, value = line.partition(":")
        if not separator:
            continue
        key, value = key.strip(), value.strip()
        if key == "model name": models.add(value)
        elif key == "vendor_id": vendors.add(value)
        elif key in ("flags", "Features"): flags.update(value.split())
    return {"platform": platform.platform(), "machine": platform.machine(),
            "logicalCpuCount": os.cpu_count(), "cpuModelNames": sorted(models),
            "cpuVendors": sorted(vendors), "cpuFlags": sorted(flags),
            "affinity": sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None,
            "cpuInfoSha256": hashlib.sha256(cpu_text.encode()).hexdigest() if cpu_text else None}


def session_observation(session):
    options = session.get_session_options()
    return {"providers": session.get_providers(), "providerOptions": session.get_provider_options(),
            "intraOpThreads": options.intra_op_num_threads, "interOpThreads": options.inter_op_num_threads,
            "executionMode": str(options.execution_mode), "graphOptimizationLevel": str(options.graph_optimization_level),
            "enableCpuMemArena": options.enable_cpu_mem_arena, "enableMemPattern": options.enable_mem_pattern,
            "inputs": [{"name": i.name, "shape": i.shape, "type": i.type} for i in session.get_inputs()],
            "outputs": [{"name": i.name, "shape": i.shape, "type": i.type} for i in session.get_outputs()]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--model-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    fixture_path = HERE / "synthetic-probe.json"
    fixture = json.loads(fixture_path.read_bytes())
    require(len(fixture["probes"]) == 12, "Fixed twelve probes required")
    require(len({p["probe_id"] for p in fixture["probes"]}) == 12, "Repeated synthetic probe")
    for i, probe in enumerate(fixture["probes"]):
        require(set(probe) == {"probe_id", "query", "passages", "expected_batch_sizes"}, "Unexpected probe fields")
        require(type(probe["query"]) is str and all(type(p) is str for p in probe["passages"]), "Invalid synthetic text")
        require(len(probe["passages"]) == (8, 16, 17)[i % 3], "Fixed synthetic passage population changed")
        expected = [min(16, len(probe["passages"]) - offset) for offset in range(0, len(probe["passages"]), 16)]
        require(probe["expected_batch_sizes"] == expected, "Predict batch shape changed")
    catalog = load_catalog(args.catalog)
    file_receipts = []
    for model in catalog["models"]:
        directory = checked_child(args.model_root, model["directory"])
        for name, pin in model["files"].items():
            file = checked_child(directory, name)
            check_pin(file, pin)
            file_receipts.append({"model": model["name"], "path": name,
                                  "bytes": file.stat().st_size, "sha256": sha(file)})
    new_output(args.output, [args.catalog, args.model_root, fixture_path, Path(__file__), HERE / "runner.py"])
    import onnxruntime as ort
    versions = {name: importlib.metadata.version(name) for name in ("numpy", "onnxruntime", "tokenizers")}
    require(versions == {"numpy": "2.4.3", "onnxruntime": "1.24.3", "tokenizers": "0.22.2"}, "Fixed numeric packages required")
    args.output.mkdir(parents=True, exist_ok=False)
    identity = {"schema": 1, "executionId": str(uuid.uuid4()), "pid": os.getpid(),
                "startedAt": datetime.now(timezone.utc).isoformat(), "python": sys.version,
                "numericPackages": versions, "ortBuildInfo": ort.get_build_info(),
                "cpu": cpu_observation(), "catalogSha256": sha(args.catalog),
                "syntheticInputSha256": sha(fixture_path), "probeSourceSha256": sha(Path(__file__)),
                "runnerSourceSha256": sha(HERE / "runner.py"), "modelFiles": file_receipts,
                "github": {name: os.environ.get(name) for name in
                           ("GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "RUNNER_OS", "RUNNER_ARCH")},
                "scope": "Synthetic numeric portability only; no benchmark quality, generalization or cause inferred."}
    (args.output / "started.json").write_bytes(json_bytes(identity))
    (args.output / "synthetic-probe.json").write_bytes(fixture_path.read_bytes())
    sessions, outputs = {}, []
    start = perf_counter()
    result_path = args.output / "logits.jsonl"
    with result_path.open("xb") as stream:
        for model in catalog["models"]:
            name = model["name"]
            encoder = ExportCrossEncoder(checked_child(args.model_root, model["directory"]))
            sessions[name] = session_observation(encoder.session)
            (args.output / "session-settings.json").write_bytes(json_bytes(sessions))
            require(sessions[name]["providers"] == ["CPUExecutionProvider"] and
                    (sessions[name]["intraOpThreads"], sessions[name]["interOpThreads"]) == (2, 1), "Actual session changed")
            for probe in fixture["probes"]:
                logits = list(encoder.predict(probe["query"], probe["passages"]))
                require(len(logits) == len(probe["passages"]) and all(math.isfinite(x) for x in logits), "Incomplete/nonfinite logits")
                record = {"model": name, "probe_id": probe["probe_id"], "query": probe["query"],
                          "passages": probe["passages"], "batchSizes": probe["expected_batch_sizes"],
                          "inputSha256": hashlib.sha256(json_bytes([probe["query"], probe["passages"]])).hexdigest(),
                          "logits": logits, "floatHex": [float(x).hex() for x in logits],
                          "logitsSha256": hashlib.sha256(json_bytes(logits)).hexdigest(),
                          "rankedPassageIndices": sorted(range(len(logits)), key=lambda j: (-logits[j], j))}
                stream.write(json_bytes(record)); stream.flush()
                outputs.append({k: record[k] for k in ("model", "probe_id", "inputSha256", "logitsSha256", "rankedPassageIndices")})
            del encoder
    complete = {**identity, "completedAt": datetime.now(timezone.utc).isoformat(),
                "durationMs": 1000 * (perf_counter() - start), "status": "COMPLETE_SYNTHETIC_NUMERIC_PROBE",
                "models": list(NAMES), "probesEach": 12, "passagesEach": 164,
                "predictCalls": 36, "actualSessionSettings": sessions,
                "logitsFileSha256": sha(result_path), "outputs": outputs,
                "semanticQualityScored": False, "causalExplanationEstablished": False}
    (args.output / "completion.json").write_bytes(json_bytes(complete))
    print(json.dumps({"status": complete["status"], "executionId": identity["executionId"],
                      "models": list(NAMES), "predictCalls": 36, "semanticQualityScored": False}), flush=True)


if __name__ == "__main__":
    main()
