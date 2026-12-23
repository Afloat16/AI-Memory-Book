"""Paired ATM-Bench replay using pinned Round 22 inputs and the upstream scorer."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

import evaluate22 as prior
from benchmarks.round24.episodes import EpisodeRanker


def rerank():
    # Scoring metadata, split and source identifiers stay in the parent.
    from events import minutes

    texts, questions, rankings = json.load(sys.stdin)
    index = EpisodeRanker(texts, minutes(texts))
    result = [index.rerank(q, row) for q, row in zip(questions, rankings, strict=True)]
    json.dump(result, sys.stdout)


def evaluate(args):
    data = prior.replay.inputs(args.cache)
    ids, payload = prior.payload(data)
    if args.control:
        raw = args.control.read_bytes()
    else:
        command = [sys.executable, "-B", str(prior.HERE / "retrieve22.py"), str(args.model)]
        raw = subprocess.run(command, input=payload, stdout=subprocess.PIPE, check=True).stdout
    expected = json.loads((prior.HERE / "results.json").read_bytes())
    if prior.score(data, ids, raw, args.checkout) != expected:
        raise ValueError("previous scorer or ordered rankings changed")
    before = json.loads(raw)["candidate"]
    texts, questions, _ = json.loads(payload)
    command = [sys.executable, "-B", "-m", "benchmarks.round24.atm", "--rank"]
    inputs = json.dumps([texts, questions, before]).encode()
    after = json.loads(subprocess.run(command, input=inputs, stdout=subprocess.PIPE, check=True).stdout)
    result = prior.replay.compare(data, ids, {"previous": before, "candidate": after},
                                  args.checkout, args.export)
    changes = {}
    i = 0
    for split in ("main", "hard"):
        counts = {k: Counter() for k in (1, 5, 10)}
        for row in data[split]:
            relevant = set(row["evidence_ids"])
            if sorted(before[i]) != sorted(after[i]):
                raise ValueError("different candidate set")
            for k in counts:
                a, b = (len(relevant.intersection(ids[j] for j in run[i][:k])) for run in (before, after))
                counts[k]["up" if b > a else "down" if b < a else "equal"] += 1
            i += 1
        changes[split] = counts
    result["paired"] = changes
    return result


if __name__ == "__main__":
    if sys.argv[1:] == ["--rank"]:
        rerank()
    else:
        parser = argparse.ArgumentParser()
        parser.add_argument("checkout", type=Path)
        parser.add_argument("model", type=Path)
        parser.add_argument("--cache", type=Path)
        parser.add_argument("--control", type=Path, help="exact local Round 22 ranks, verified before use")
        parser.add_argument("--export", type=Path, help="optional private top-ten export")
        print(json.dumps(evaluate(parser.parse_args()), indent=2, sort_keys=True))
