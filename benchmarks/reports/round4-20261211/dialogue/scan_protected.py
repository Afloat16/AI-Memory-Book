"""One bounded tail-preservation follow-up on fresh development-only features.

The first eight hybrid fusions lost correct baseline evidence. This follow-up
limits replacement to the last five/two slots; no new model inference occurs.
"""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path

from benchmarks.dialogue_multihop import HybridSelection, select_hybrid

parser = argparse.ArgumentParser()
parser.add_argument("dataset", type=Path)
parser.add_argument("features", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
raw = args.dataset.read_bytes()
if hashlib.sha256(raw).hexdigest() != "79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4":
    raise ValueError("dataset hash mismatch")
data = json.loads(raw)[:2]
features = json.loads(args.features.read_bytes())
if len(features) != 2 or [len(c) for c in features] != [199, 105]:
    raise ValueError("expected complete development conversations 0 and 1")
configurations = [("frozen-neural-fresh", None)] + [
    (f"hybrid40-mix0.75-fusion{weight}-protect{protected}",
     HybridSelection(context_mix=0.75, fusion_weight=weight, protected=protected))
    for protected in (5, 8) for weight in (0, 4, 8, 12)
]
args.output.mkdir(parents=True, exist_ok=False)
trials = [{"name": name, "selection": asdict(selection) if selection else None,
           "results": [[select_hybrid(q["question"], **f, selection=selection)
                        for q, f in zip(c["qa"], fs, strict=True)]
                       for c, fs in zip(data, features, strict=True)]}
          for name, selection in configurations]
(args.output / "ranks.json").write_text(json.dumps(trials, separators=(",", ":")) + "\n")
(args.output / "provenance.json").write_text(json.dumps({
    "kind": "development-only tail-preservation follow-up; cached fresh features, no new inference/timing",
    "developmentConversations": [0, 1],
    "featuresSha256": hashlib.sha256(args.features.read_bytes()).hexdigest(),
    "reason": "Eight first-stage hybrid fusions improved some multi-hop cases but regressed all three overall recall-family metrics.",
    "configurations": [{"name": name, "selection": asdict(c) if c else None} for name, c in configurations],
}, indent=2) + "\n")
