"""Offline scoring with a checksum-pinned evaluator and independent control."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parents[1] / "round18-20261217" / "atm"
sys.path.insert(0, str(PREVIOUS))
import replay


def evaluate(data, ids, ranks, checkout, export=None):
    if set(ranks) != {"round18", "candidate"}:
        raise ValueError("missing or unexpected arm")
    reports = replay.compare(data, ids, ranks, checkout)
    previous = json.loads((PREVIOUS / "results.json").read_text())["candidate"]
    paired = {}
    cursor = 0
    for split in ("main", "hard"):
        if reports["round18"][split]["ranks_sha256"] != previous[split]["ranks_sha256"]:
            raise ValueError("control rank digest mismatch on " + split)
        counts = dict(up=0, equal=0, down=0)
        for row in data[split]:
            sources = set(row["evidence_ids"])
            old, new = (
                len(sources.intersection(ids[j] for j in ranks[name][cursor][:10]))
                for name in ("round18", "candidate")
            )
            counts["up" if new > old else "down" if new < old else "equal"] += 1
            cursor += 1
        paired[split] = counts
    reports["paired_recall_at_10"] = paired
    if export:
        with export.open("x") as out:
            for row, positions in zip(data["main"] + data["hard"], ranks["candidate"], strict=True):
                json.dump(dict(id=row["id"], retrieval_ids=[ids[j] for j in positions[:10]]), out)
                out.write("\n")
    return reports


def run(args):
    data = replay.inputs(args.cache)
    ids, texts = replay.evaluate.materialize(data)
    questions = [r["question"] for r in data["main"] + data["hard"]]
    payload = json.dumps([texts, questions]).encode()
    cmd = [sys.executable, "-B", str(HERE / "retrieve19.py"), str(args.model_dir)]

    def invoke():
        return subprocess.run(cmd, input=payload, stdout=subprocess.PIPE, check=True).stdout

    raw = invoke()
    if raw != invoke():
        raise ValueError("ranking replay mismatch")
    reports = evaluate(data, ids, json.loads(raw), args.checkout, args.export)
    print(json.dumps(reports, indent=2, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("checkout", type=Path)
    parser.add_argument("model_dir", type=Path)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--export", type=Path)
    run(parser.parse_args())
