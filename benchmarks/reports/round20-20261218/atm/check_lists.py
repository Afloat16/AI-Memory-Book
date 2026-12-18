"""Compare ID-list answers from the same adaptive answer policy on two rankings."""
import argparse
import hashlib
import json
from pathlib import Path

import evaluate20
import list_probe


def compare(data, raw, checkout):
    records = Path(__file__).with_name("results.json")
    if hashlib.sha256(raw).hexdigest() != json.loads(records.read_text())["raw_ranks_sha256"]:
        raise ValueError("unexpected rank bytes")
    ids, texts = evaluate20.replay.evaluate.materialize(data)
    results = {}
    for method, ranking in json.loads(raw).items():
        report = list_probe.probe(data, ids, texts, ranking, checkout.resolve())
        results[method] = {
            split: {"n": r["scored"], "adaptive": r["methods"]["adaptive"]["mean"]}
            for split, r in report.items()
        }
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("checkout", type=Path)
    parser.add_argument("ranks", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--cache", type=Path)
    args = parser.parse_args()
    value = compare(evaluate20.replay.inputs(args.cache), args.ranks.read_bytes(), args.checkout)
    args.out.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
