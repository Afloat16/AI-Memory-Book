"""Independently tally the public labels and verify the coverage and category counts."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys


def verify(report, original):
    source = Path(original).read_bytes()
    assert sha256(source).hexdigest() == report["digests"]["source.json"] == (
        "d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442")
    rows = json.loads(source)
    outcomes = report["outcomes"]
    assert len({r['question_id'] for r in rows}) == len(rows) == len(outcomes) == 500
    assert report["read"]["responses"] == report["judge"]["responses"] == 500
    assert report["judge_model"] == "gpt-4o-mini-2024-07-18"
    types, successes = Counter(), Counter()
    for row, (qid, predicted, bit) in zip(rows, outcomes, strict=True):
        assert qid == sha256(row["question_id"].encode()).hexdigest()
        assert len(bytes.fromhex(predicted)) == 32 and type(bit) == int and bit in (0, 1)
        types[row["question_type"]] += 1
        successes[row["question_type"]] += bit
    assert dict(types) == report["questions_by_type"]
    assert dict(successes) == report["correct_by_type"]
    assert sum(successes.values()) == report["correct"] == report["percent"] * 5
    print(sum(successes.values()), "/", sum(types.values()), "=", report["percent"], "%")


if __name__ == "__main__":
    verify(json.loads(Path(sys.argv[1]).read_text()), sys.argv[2])
