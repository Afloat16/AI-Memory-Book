"""Run both systems outside the scorer and validate the upstream evaluator."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "round13-20261216" / "atm"))
import evaluate
from load import FILES


def inputs(cache):
    if cache is None:
        return evaluate.inputs()
    result = {}
    for key, (_, size, digest) in FILES.items():
        raw = (cache / key).read_bytes()
        actual = (hashlib.sha256(raw) if len(digest) == 64
                  else hashlib.sha1(f"blob {len(raw)}\0".encode() + raw))
        if len(raw) != size or actual.hexdigest() != digest:
            raise ValueError("unverified input")
        result[key] = json.loads(raw)
    return result


def compare(data, ids, ranks, checkout, export=None):
    rows = data["main"] + data["hard"]
    reports = {}
    for arm, ranking in ranks.items():
        if len(ranking) != len(rows) or any(
            len(v) != 50 or len(set(v)) != 50 or
            any(type(n) is not int or not 0 <= n < len(ids) for n in v) for v in ranking
        ):
            raise ValueError("invalid ranks")
        reports[arm] = evaluate.evaluate(data, ids, ranking, checkout)
    if export:
        with export.open("x") as out:
            for q, indices in zip(rows, ranks["candidate"], strict=True):
                print(json.dumps(dict(id=q["id"], retrieval_ids=[ids[n] for n in indices[:10]])), file=out)
    return reports


def run(args):
    data = inputs(args.cache)
    ids, texts = evaluate.materialize(data)
    rows = data["main"] + data["hard"]
    payload = json.dumps([texts, [r["question"] for r in rows]]).encode()
    cmd = [sys.executable, "-B", str(HERE / "rank.py"), str(args.model_dir)]

    def invoke():
        return subprocess.run(cmd, input=payload, stdout=subprocess.PIPE, check=True).stdout

    raw = invoke()
    if raw != invoke():
        raise ValueError("ranking replay mismatch")
    reports = compare(data, ids, json.loads(raw), args.checkout, args.export)
    print(json.dumps(reports, indent=2, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("checkout", type=Path)
    parser.add_argument("model_dir", type=Path)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--export", type=Path)
    run(parser.parse_args())
