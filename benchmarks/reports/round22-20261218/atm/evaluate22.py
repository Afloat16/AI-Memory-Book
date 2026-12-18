"""Score local retrieval with the original evaluator. Keep identifiers and raw inputs local."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parents[1] / "round21-20261218" / "atm"
sys.path.insert(0, str(PREVIOUS))
import retrieve21
import replay


def payload(data):
    ids, texts = replay.evaluate.materialize(data)
    # The original materializer emits all emails first, then images, then videos.
    cities = [""] * len(data["email"])
    cities.extend(s.get("city") or "" for k in ("image", "video") for s in data[k])
    return ids, json.dumps([texts, [r["question"] for r in data["main"] + data["hard"]], cities]).encode()


def score(data, ids, raw, checkout):
    ranks = json.loads(raw)
    if set(ranks) != {"round21", "candidate"}:
        raise ValueError("missing or unexpected arm")
    reports = replay.compare(data, ids, ranks, checkout)
    previous = json.loads((PREVIOUS / "results.json").read_text())["candidate"]
    cursor = 0
    paired = {}
    for split in ("main", "hard"):
        if reports["round21"][split]["ranks_sha256"] != previous[split]["ranks_sha256"]:
            raise ValueError("control rank digest mismatch on " + split)
        counts = dict(up=0, equal=0, down=0)
        for row in data[split]:
            relevant = set(row["evidence_ids"])
            old, new = (
                len(relevant.intersection(ids[j] for j in ranks[arm][cursor][:10]))
                for arm in ("round21", "candidate")
            )
            counts["up" if new > old else "down" if new < old else "equal"] += 1
            cursor += 1
        paired[split] = counts
    reports["paired_recall_at_10"] = paired
    reports["raw_ranks_sha256"] = hashlib.sha256(raw).hexdigest()
    return reports


def run(args):
    data = replay.inputs(args.cache)
    ids, inputs = payload(data)
    cmd = [sys.executable, "-B", str(HERE / "retrieve22.py"), str(args.model_dir)]
    raw = subprocess.run(cmd, input=inputs, stdout=subprocess.PIPE, check=True).stdout
    reports = score(data, ids, raw, args.checkout)
    if args.local_ranks:
        with args.local_ranks.open("xb") as f:
            f.write(raw)
    print(json.dumps(reports, indent=2, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("checkout", type=Path)
    parser.add_argument("model_dir", type=Path)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--local-ranks", type=Path)
    run(parser.parse_args())
