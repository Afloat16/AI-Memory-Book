"""Check the public OmniMemEval arithmetic with only Python 3.11+."""
from collections import Counter
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
import sys

SPLIT = "d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442"
INPUT = "063553455ae9a666fafec4719f5fa5a0e0e4251b4b1bdb39680d3fa1466b192e"
FIELDS = ("input", "output", "judge_input", "judge_output")
COUNTS = {"single-session-user": 70, "single-session-assistant": 56,
          "single-session-preference": 30, "temporal-reasoning": 133,
          "multi-session": 133, "knowledge-update": 78}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def score(rows):
    correct = sum(r["correct"] for r in rows)
    return dict(correct=correct, total=len(rows), percent=round(100 * correct / len(rows), 6))


def verify(directory, dataset=None):
    root = Path(directory)
    rows = [json.loads(line) for line in (root / "audit.jsonl").read_bytes().splitlines()]
    check(len(rows) == len({r["question_id"] for r in rows}) == len({r["key"] for r in rows}) == 500,
          "incomplete or duplicate questions")
    check(Counter(r["category"] for r in rows) == COUNTS, "unexpected category counts")
    check(sha256("".join(r["key"] for r in rows).encode()).hexdigest() == INPUT, "prompt list changed")
    if dataset is not None:
        with Path(dataset).open("rb") as f:
            check(file_digest(f, "sha256").hexdigest() == SPLIT, "wrong data")
        originals = json.loads(Path(dataset).read_bytes())
        for record, source in zip(rows, originals, strict=True):
            check(record["question_id"] == source["question_id"] and record["category"] == source["question_type"],
                  "wrong ID or category")
    for i, record in enumerate(rows):
        check(record["index"] == i, "record order")
        for key in ("answer_sha256", "request", "judge_request", "key"):
            check(re.fullmatch("[0-9a-f]{64}", record[key]), "bad digest")
        check(all(type(record[f]) is int and record[f] >= 0 for f in FIELDS), "invalid usage")
        match = re.search(r'\{\s*"label"\s*:\s*"([^"]*)"\s*\}', record["verdict"])
        check(match, "missing verdict")
        label = json.loads(match.group())["label"].strip().lower()
        check(label in ("correct", "wrong") and record["correct"] is (label == "correct"), "wrong label")
    result = dict(overall=score(rows),
                  categories={name: score([r for r in rows if r["category"] == name]) for name in COUNTS},
                  usage={key: sum(r[key] for r in rows) for key in FIELDS})
    check(result == json.loads((root / "scores.json").read_bytes()), "summary mismatch")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    verify(*sys.argv[1:])
