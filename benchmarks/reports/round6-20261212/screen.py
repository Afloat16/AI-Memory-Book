"""Frozen development-only context novelty selector; no evaluator inputs."""
from __future__ import annotations
import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
OLD = ROOT / "benchmarks/reports/round5-20261211/convomem-quality"
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
from benchmarks.dialogue_multihop import HybridSelection, select_hybrid

def require(ok, why):
    if not ok:
        raise ValueError(why)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read(path):
    return json.loads(path.read_bytes())

def novelty_tail(positions, own, context, prefix, depth, policy):
    """Only original coordinates and relevance features; no labels or question IDs."""
    require(policy in ("discount-overlapping-context", "boost-isolated-context", "combined-context-novelty"), "Unknown policy")
    require(len(positions) == len(own) == len(context), "Feature lengths differ")
    require(len(set(positions)) == len(positions), "Duplicate coordinate")
    require(all(math.isfinite(v) for v in (*own, *context)), "Nonfinite feature")
    require(len(prefix) <= depth <= 10 and len(set(prefix)) == len(prefix) and set(prefix) <= set(positions), "Invalid prefix")
    selected = list(prefix)
    remaining = set(range(len(positions))) - {positions.index(p) for p in selected}
    while remaining and len(selected) < depth:
        def rank(i):
            s, t = positions[i]
            overlap = max((max(0.0, 1.0 - abs(t - u) / 3.0)
                           for j, u in selected if j == s), default=0.0)
            gain = max(0.0, context[i] - own[i])
            score = .75 * own[i] + .25 * context[i]
            if policy != "boost-isolated-context":
                score -= .25 * gain * overlap
            if policy != "discount-overlapping-context":
                score += .25 * gain * (1.0 - overlap)
            return -score, positions[i]
        i = min(remaining, key=rank)
        selected.append(positions[i])
        remaining.remove(i)
    return selected

def contracts():
    p = [(0, 1), (0, 2), (1, 4), (0, 7)]
    own = [2., 0., 0., 1.]
    ctx = [2., 4., 4., 1.]
    for policy in ("discount-overlapping-context", "boost-isolated-context", "combined-context-novelty"):
        result = novelty_tail(p, own, ctx, p[:1], 2, policy)
        require(result == [p[0], p[2]] or (policy == "discount-overlapping-context" and result == [p[0], p[3]]), "Complementary evidence contract")
        require(novelty_tail(p, own, ctx, p[:1], 1, policy) == p[:1], "Protected-only cap")
        require(novelty_tail([], [], [], [], 0, policy) == [], "Empty source")
        try:
            novelty_tail(p, own, [2., float("nan"), 4., 1.], p[:1], 2, policy)
        except ValueError:
            pass
        else:
            raise ValueError("Nonfinite scores accepted")
    print("Selector synthetic contracts: 12 passed; no model loaded")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    contracts()
    plan = read(HERE / "plan.json")
    pins = plan["inputs"]
    freeze_path = OLD / "development-freeze.json"
    features_path = OLD / "development/features.jsonl.gz"
    require(sha(freeze_path) == pins["featureFreezeSha256"], "Historical freeze changed")
    require(sha(features_path) == pins["featureSha256"], "Historical features changed")
    require(sha(args.source) == pins["sourceOnlySha256"], "Source-only input changed")
    freeze = read(freeze_path)
    completion = read(OLD / "development/completion.json")
    require(completion["featuresSha256"] == sha(features_path) and completion["freezeSha256"] == sha(freeze_path), "Feature receipt differs")
    require(completion["sourceOnlySha256"] == sha(args.source), "Feature source input differs")
    for rel in ("benchmarks/dialogue_multihop.py", "benchmarks/dialogue_retrieval.py"):
        require(sha(ROOT / rel) == freeze["sourceHashes"][rel], "Original selector source changed: " + rel)
    old = read(OLD / "development-rankings.json")
    require(old["freezeSha256"] == sha(freeze_path) and old["featuresSha256"] == sha(features_path), "Historical ranks do not bind features")
    sources = read(args.source)
    require(len(sources) == pins["full"], "Full source population changed")
    indices = freeze["developmentIndices"]
    rows = [json.loads(line) for line in gzip.decompress(features_path.read_bytes()).splitlines()]
    require(len(indices) == pins["development"] and [row["index"] for row in rows] == indices, "Frozen development population changed")
    archived = old["candidates"]["mix025-protected5"]
    require([r["index"] for r in archived] == indices, "Historical control row order changed")
    outputs = {name: [] for name in plan["policies"]}
    messages = 0
    for row, prior in zip(rows, archived):
        index = row["index"]
        source = sources[index]
        require(set(source) == {"question", "sessions"}, "Evaluator fields entered source")
        originals = {(si, ti) for si, session in enumerate(source["sessions"]) for ti in range(len(session))}
        count = len(originals)
        messages += count
        cap = min(10, max(0, count - 1))
        ordinals = [si for si, session in enumerate(source["sessions"]) if session]
        require(row["sourceMessages"] == row["indexedMessages"] == row["semanticSources"] == count, "Source coverage changed")
        require(row["sourceAudit"] is True and row["effectiveCap"] == cap and row["originalOrdinals"] == ordinals, "Source audit/cap changed")
        f = row["features"]
        require(set(f) == {"positions", "lexical", "own", "context", "lexical_ranks", "dense_ranks", "baseline_count"}, "Unexpected features")
        positions = [tuple(p) for p in f["positions"]]
        require(len(positions) <= min(80, count) and len(set(positions)) == len(positions), "Candidate budget changed")
        require(all(len(p) == 2 and all(type(v) is int for v in p) and 0 <= p[0] < len(ordinals) and (ordinals[p[0]], p[1]) in originals for p in positions), "Cross-scope candidate")
        control = select_hybrid(source["question"], **f, selection=HybridSelection(**plan["control"]), limit=cap)
        convert = lambda chosen: [[ordinals[s], t] for s, t in chosen]
        require(convert(control) == prior["coordinates"], "Current control does not match historical ordered ranking")
        for name in outputs:
            selected = control if name == "control" else novelty_tail(positions, f["own"], f["context"], control[:5], cap, name)
            coordinates = convert(selected)
            require(coordinates[:5] == prior["coordinates"][:5] and len(coordinates) == len(prior["coordinates"]) <= cap and len({tuple(p) for p in coordinates}) == len(coordinates) and all(tuple(p) in originals for p in coordinates), "Output contract changed")
            outputs[name].append({"index":index,"sourceMessages":count,"effectiveCap":cap,"coordinates":coordinates})
    require(messages == pins["developmentMessages"], "Development source denominator changed")
    receipt = {"planSha256":sha(HERE / "plan.json"),"featureSha256":sha(features_path),"sourceOnlySha256":sha(args.source),"inputQuestions":len(rows),"sourceMessages":messages,"modelInferenceCalls":0,"candidates":outputs}
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(receipt, stream, separators=(",", ":"), allow_nan=False)
        stream.write("\n")
    print(json.dumps({"inputQuestions":len(rows),"sourceMessages":messages,"candidates":list(outputs),"modelInferenceCalls":0,"controlOrderedParity":True}))
if __name__ == "__main__":
    main()
