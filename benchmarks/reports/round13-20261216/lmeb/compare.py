"""Compare all six official score rows, failing on partial or mismatched runs."""
from pathlib import Path
import json
from statistics import mean
import sys


def compare(control, candidate):
    inputs = json.loads((control / "inputs.json").read_text())
    if inputs != json.loads((candidate / "inputs.json").read_text()):
        raise ValueError("different dataset or snapshot")
    for name, expected in (
        ("LMEB_SciFact", {"LMEB_SciFact"}),
        ("LoCoMo", {"single_hop", "multi_hop", "temporal_reasoning",
                     "open_domain", "adversarial"}),
    ):
        rows = []
        for root in (control, candidate):
            path, = root.glob(f"results/*/*/{name}.json")
            result = json.loads(path.read_text())
            if (result["task_name"] != name or result["mteb_version"] != "2.28.6"
                    or result["dataset_revision"] != inputs[name]["dataset"]["revision"]):
                raise ValueError("revision mismatch")
            scores = result["scores"]["test"]
            if len(scores) != len(expected) or {s["hf_subset"] for s in scores} != expected:
                raise ValueError("incomplete subsets")
            rows.append(scores)
        for metric in ("ndcg_at_10", "recall_at_10"):
            before, after = [mean(item[metric] for item in scores) for scores in rows]
            print(f"{name} {metric} {before:.6f} -> {after:.6f}")


if __name__ == "__main__":
    literal, fused = map(Path, sys.argv[1:])
    compare(literal, fused)
