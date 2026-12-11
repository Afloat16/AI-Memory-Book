"""Execute only the predeclared LoCoMo native-anchor development family."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import importlib.metadata
import json
from pathlib import Path
import sys
from time import perf_counter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
from benchmarks.dialogue_multihop import HybridSelection, select_hybrid
from benchmarks.dialogue_retrieval import Dialogue
from anchored_selection import select_anchored


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    plan = json.loads((HERE / "plan.json").read_bytes())
    for name, expected in plan["sources"].items():
        require(digest(ROOT / name) == expected, "Pre-score source changed: " + name)
    require(digest(args.data) == "79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4", "Wrong original dataset")
    require(not args.output.exists(), "Choose a new output; preserve all attempts")
    args.output.mkdir(parents=True)
    from memory_book._text_backend import NATIVE
    require(NATIVE is not None, "Native backend required")
    meta = {"started_at": datetime.now(timezone.utc).isoformat(), "plan_sha256": digest(HERE / "plan.json"),
            "harness_sha256": digest(Path(__file__)), "python": sys.version,
            "native_binary_sha256": digest(Path(NATIVE.__file__)),
            "numpy": importlib.metadata.version("numpy"), "questions": 304,
            "hybrid_model_inference": False, "native_inference": True,
            "source_only": True, "source_stores": 2}
    (args.output / "started.json").write_text(json.dumps(meta, indent=2) + "\n")
    data = json.loads(args.data.read_bytes())[:2]
    features = json.loads(gzip.decompress((ROOT / "benchmarks/reports/round4-20261211/dialogue/development/hybrid-fresh/features.json.gz").read_bytes()))
    require([len(x) for x in features] == [199, 105], "Wrong cached development coverage")
    selection = HybridSelection(dense_candidates=40, context_mix=0.75, fusion_weight=0, protected=5, neighbor_penalty=0)
    variants = [{"name": "frozen-hybrid-control", "selection": {"native_anchors": 0}, "results": []},
                {"name": "native-only-diagnostic", "selection": None, "results": []}] + [
                {"name": f"native-anchor-{count}", "selection": {"native_anchors": count}, "results": []}
                for count in (1, 2, 3)]
    source_receipts, timings = [], []
    for ci, conversation in enumerate(data):
        engine = Dialogue("native")
        try:
            sessions = [v for k, v in conversation["conversation"].items()
                        if isinstance(v, list) and not k.endswith("_date_time")]
            sessions = [[x for x in values if x.get("dia_id")] for values in sessions]
            for session in sessions:
                engine.add([(x["speaker"], x.get("text", "")) for x in session])
            engine.flush()
            allowed = {(s, p) for s, messages in enumerate(sessions) for p in range(len(messages))}
            require(set(engine.keys.values()) == allowed, "Original source mapping differs")
            rows = [[] for _ in variants]
            started = perf_counter()
            for qa, feature in zip(conversation["qa"], features[ci], strict=True):
                hybrid = select_hybrid(qa["question"], **feature, selection=selection)
                native = engine.search(qa["question"], 10)
                choices = [hybrid, native] + [select_anchored(hybrid, native, native_anchors=count) for count in (1, 2, 3)]
                for target, coordinates in zip(rows, choices, strict=True):
                    require(len(coordinates) <= 10 and len(set(coordinates)) == len(coordinates), "Return budget/uniqueness violation")
                    require(set(coordinates) <= allowed, "Foreign source coordinate")
                    target.append(coordinates)
            timings.append({"conversation": ci, "queries": len(conversation["qa"]), "native_plus_selector_seconds": perf_counter() - started})
            source_receipts.append({"conversation": ci, "original_messages": len(allowed), "indexed_pages": len(engine.keys), "exact_source_coordinates": True})
            for variant, rows_for_variant in zip(variants, rows, strict=True):
                variant["results"].append(rows_for_variant)
        finally:
            engine.close()
    (args.output / "ranks.json").write_text(json.dumps(variants, separators=(",", ":")) + "\n")
    (args.output / "completion.json").write_text(json.dumps({**meta, "completed_at": datetime.now(timezone.utc).isoformat(),
        "ranks_sha256": digest(args.output / "ranks.json"), "source_receipts": source_receipts, "timings": timings,
        "status": "all 304 development inputs retained; no full-corpus evaluation"}, indent=2) + "\n")
    print(json.dumps({"completed_development_inputs": 304, "candidate_policies": 3, "output": str(args.output)}), flush=True)


if __name__ == "__main__":
    main()
