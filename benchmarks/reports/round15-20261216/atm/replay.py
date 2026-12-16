"""Repeat the three-arm ATM-Bench retrieval diagnostic, exporting aggregates only."""

import argparse
import hashlib
import importlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "round13-20261216" / "atm"))
prior = importlib.import_module("evaluate")


def retrieve(data):
    ids, base, calendar = prior.retrieve(data)
    texts = prior.materialize(data)[1]
    queries = [q["question"] for split in ("main", "hard") for q in data[split]]

    def candidate():
        return subprocess.run(
            [sys.executable, "-B", str(HERE / "candidate.py")],
            input=json.dumps([texts, queries]).encode(),
            stdout=subprocess.PIPE,
            check=True,
        ).stdout

    first = candidate()
    if candidate() != first:
        raise ValueError("different results after rebuilding DocumentIndex")
    return ids, base, calendar, json.loads(first)["candidate"]


def compare(data, checkout, ids, base, calendar, document):
    previous = json.loads((prior.HERE / "paired.json").read_bytes())
    output = {"corpus_count": len(ids)}
    arms = {"base": base, "calendar": calendar, "document": document}
    for name, rows in arms.items():
        if len(rows) != len(data["main"]) + len(data["hard"]):
            raise ValueError("incomplete retrieval")
        for row in rows:
            if (
                len(row) != 50
                or len(set(row)) != 50
                or any(type(i) is not int or not 0 <= i < len(ids) for i in row)
            ):
                raise ValueError("invalid ranking")
        report = prior.evaluate(data, ids, rows, checkout)
        if name != "document" and previous[name] != report:
            raise ValueError(f"{name} differs from round 13")
        output["evaluator_sha256"] = report["evaluator_sha256"]
        for split in ("main", "hard"):
            arm = report[split]
            top = arm["checks"]["10"]
            summary = output.setdefault(split, {"queries": len(data[split])})
            summary[name] = {
                **arm["official"]["metrics"],
                "any@10": top["any_count"],
                "all@10": top["all_count"],
                "ranks_sha256": arm["ranks_sha256"],
            }

    offset = 0
    for split in ("main", "hard"):
        changes = {}
        for arm in ("base", "calendar"):
            wins = losses = ties = 0
            for i, item in enumerate(data[split], offset):
                gold = set(item["evidence_ids"])
                left = len(gold & {ids[j] for j in arms[arm][i][:10]})
                right = len(gold & {ids[j] for j in document[i][:10]})
                wins += right > left
                losses += right < left
                ties += left == right
            changes[arm] = {"up": wins, "down": losses, "equal": ties}
        output[split]["document_recall@10_vs"] = changes
        offset += len(data[split])
    return output


def released_inputs(cache):
    if cache is None:
        return prior.inputs()
    data = {}
    for key, (_, size, expected) in importlib.import_module("load").FILES.items():
        raw = (cache / key).read_bytes()
        actual = (
            hashlib.sha256(raw)
            if len(expected) == 64
            else hashlib.sha1(f"blob {len(raw)}\0".encode() + raw)
        )
        if len(raw) != size or actual.hexdigest() != expected:
            raise ValueError(f"{key} differs from the release")
        data[key] = json.loads(raw)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--cache", type=Path, help="verified local input directory")
    parser.add_argument(
        "--export", type=Path, help="save local top-ten lists for audit"
    )
    args = parser.parse_args()
    data = released_inputs(args.cache)
    ids, base, calendar, document = retrieve(data)
    result = compare(data, args.checkout, ids, base, calendar, document)
    if args.export:
        with args.export.open("x", encoding="utf-8") as output:
            questions = data["main"] + data["hard"]
            for question, row in zip(questions, document, strict=True):
                record = {
                    "id": question["id"],
                    "retrieval_ids": [ids[i] for i in row[:10]],
                }
                print(json.dumps(record), file=output)
    print(json.dumps(result, indent=2))
