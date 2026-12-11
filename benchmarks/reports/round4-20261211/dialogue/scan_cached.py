"""Development-only scan of complementary selection over preserved logits.

No fresh inference or latency claim. Only conversations 0 and 1 are used.
The separate Node scorer loads the pinned, unchanged upstream implementation.
"""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path

from benchmarks.dialogue_multihop import Selection, select_turns

parser = argparse.ArgumentParser()
parser.add_argument("dataset", type=Path)
parser.add_argument("features", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
data_bytes = args.dataset.read_bytes()
if hashlib.sha256(data_bytes).hexdigest() != "79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4":
    raise ValueError("dataset hash mismatch")
data = json.loads(data_bytes)[:2]
features = json.loads(args.features.read_bytes())
if len(features) != 2 or [len(c) for c in features] != [199, 105]:
    raise ValueError("expected two complete development conversations")
configurations = [("frozen-neural", None)]
configurations.extend(
    (f"collection80-mix{mix}-penalty{penalty}", Selection(context_mix=mix, neighbor_penalty=penalty))
    for mix in (0.25, 0.5, 0.75) for penalty in (0, 1.5, 3)
)
configurations.extend(
    (f"all80-mix0.75-penalty{penalty}", Selection(context_mix=0.75, neighbor_penalty=penalty, collection_only=False))
    for penalty in (0, 1.5, 3)
)
results = []
for name, configuration in configurations:
    conversations = []
    for conversation, cached in zip(data, features, strict=True):
        conversations.append([
            select_turns(question["question"], **feature, selection=configuration)
            for question, feature in zip(conversation["qa"], cached, strict=True)
        ])
    results.append(dict(name=name, selection=asdict(configuration) if configuration else None,
                        results=conversations))
args.output.mkdir(parents=True, exist_ok=False)
(args.output / "ranks.json").write_text(json.dumps(results, separators=(",", ":")) + "\n")
(args.output / "provenance.json").write_text(json.dumps({
    "kind": "development-only cached-logit selection; no inference or latency measured",
    "developmentConversations": [0, 1],
    "configurations": [{"name": name, "selection": asdict(c) if c else None} for name, c in configurations],
    "datasetSha256": hashlib.sha256(data_bytes).hexdigest(),
    "featuresSha256": hashlib.sha256(args.features.read_bytes()).hexdigest(),
    "featuresSource": "https://github.com/Afloat16/memos/blob/5008ac9697259529ff291b2d5f44595613468a5a/benchmarks/leaderboard/artifacts/ai-memory-book-neural-dialogue/neural-dev-features.json",
    "priorDevelopment": "213 prior configurations plus a separate 9-trial conversation-0 screen; these are not new heldout data.",
    "caveat": "Historical cached logits use 80-candidate batches; fresh inference must preserve baseline40 batches and rescore before promotion.",
}, indent=2) + "\n")
print(args.output)
