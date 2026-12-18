"""Local diagnostics for list answer generation. Never print prompts or IDs."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import statistics
import sys

import numpy as np

import retrieve19
import replay
from events import minutes


def choices(query, positions, times):
    """Generate candidate lists without seeing query IDs, labels or split membership."""
    if not positions:
        raise ValueError("empty ranking")
    pool = np.array(positions[:50])
    methods = {f"first_{n}": positions[:n] for n in (1, 3, 5, 10)}
    top = pool[:10]
    # Choose the densest set of high-ranking records from one event. Avoid
    # assuming that all top-ranked hits should be emitted in an ID list.
    for radius in (10, 30, 180, 1440):
        stamps = times[pool]
        eligible = (stamps[:, None] > 0) & (stamps[None, :] > 0)
        linked = (np.abs(stamps[:, None] - stamps[None, :]) <= radius) & eligible
        np.fill_diagonal(linked, True)
        strength = linked[:len(top), :len(top)] @ (1 / np.arange(1, len(top) + 1))
        anchor = int(np.argmax(strength))
        matches = linked[anchor]
        for depth in (10, 20, 50):
            methods[f"event_{radius}_from_{depth}"] = pool[:depth][matches[:depth]].tolist()
    plural = re.search(r"\b(?:all|every|both|multiple|collection|images|videos|photos|photographs|emails|pictures|ids|moments|memories|clips)\b", query, re.I)
    wide = re.search(r"\b(?:occasions|all|every|times|years|visits|collection|multiple|several)\b", query, re.I)
    for limit in (3, 5, 10):
        methods[f"plural_{limit}"] = positions[:limit if plural else 1]
    methods["adaptive"] = positions[:10] if wide else methods["event_10_from_10"] if plural else positions[:1]
    return methods


def probe(data, ids, texts, ranks, checkout):
    file = checkout / "memqa/utils/evaluator/evaluate_qa.py"
    if hashlib.sha256(file.read_bytes()).hexdigest() != "0581963c1c6b9729398d8007f3d40664b2c026499c9cbf0436a92f77dcb1b66e":
        raise ValueError("unexpected evaluator")
    sys.path.insert(0, str(checkout))
    from memqa.utils.evaluator.evaluate_qa import list_jaccard_score
    times = minutes(texts)
    # Complete every prediction before selecting the list subset for scoring.
    prompts = [r["question"] for r in data["main"] + data["hard"]]
    proposed = [choices(q, row, times) for q, row in zip(prompts, ranks, strict=True)]
    cut = len(data["main"])
    if len(proposed) != cut + len(data["hard"]):
        raise ValueError("wrong count of answers")
    return {name: summarize(data[name], groups, ids, list_jaccard_score, n)
            for name, groups, n in (("main", proposed[:cut], 139), ("hard", proposed[cut:], 12))}


def summarize(rows, proposed, ids, list_jaccard_score, n):
    scores = {}
    for row, predictions in zip(rows, proposed, strict=True):
        if row["qtype"] != "list_recall":
            continue
        for name, values in predictions.items():
            value = list_jaccard_score(row["answer"], ", ".join(ids[j] for j in values))
            scores.setdefault(name, []).append(value)
    if len(scores["first_10"]) != n:
        raise ValueError("unexpected list item count")
    out = {}
    for name, values in scores.items():
        diffs = Counter("gain" if v > b else "loss" if v < b else "tie"
                        for v, b in zip(values, scores["first_10"], strict=True))
        out[name] = {"mean": statistics.mean(values), "vs_first_10": dict(diffs)}
    return {"scored": n, "development_only": True, "methods": out}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("checkout", type=Path)
    p.add_argument("cache", type=Path)
    p.add_argument("ranks", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    data = replay.inputs(args.cache)
    ids, texts = replay.evaluate.materialize(data)
    raw = args.ranks.read_bytes()
    if hashlib.sha256(raw).hexdigest() != "4f4a65d4ef4351592ced413355cd47ab6c5edb4f0f5940ad337622411993bf93":
        raise ValueError("unexpected ranking digest")
    ranks = json.loads(raw)["candidate"]
    result = probe(data, ids, texts, ranks, args.checkout.resolve())
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
