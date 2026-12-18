"""Check the HaluMem public arithmetic. Uses only the Python standard library."""
from collections import Counter
import json
from pathlib import Path
import re
import sys

BOUND = "dfcea857f40357357d3234f794876c3e4cd6993e4efc3626cfdaad47306894d6"
COUNTS = {"Basic Fact Recall": 746, "Memory Boundary": 828, "Memory Conflict": 769,
          "Generalization & Application": 746, "Multi-hop Inference": 198, "Dynamic Update": 180}
USAGE = ["input", "output", "judge_input", "judge_output"]


def check(ok, message):
    if not ok:
        raise ValueError(message)


def score(rows):
    correct = sum(r["correct"] for r in rows)
    return dict(correct=correct, total=len(rows), percent=round(100 * correct / len(rows), 6))


def verify(data):
    rows = data["records"]
    check(len(rows) == 3467 and data["queue_sha256"] == BOUND, "incomplete results or wrong queue")
    check([row["index"] for row in rows] == list(range(3467)), "wrong indices")
    check(len({row["key"] for row in rows}) == data["unique_prompts"] == 3189, "wrong prompt coverage")
    check({row["group"] for row in rows} == set(range(20)), "wrong history coverage")
    check(Counter(row["category"] for row in rows) == COUNTS, "wrong question categories")
    for row in rows:
        check(type(row["correct"]) is bool, "unrecognized decision")
        check(len(row["tokens"]) == len(USAGE) and all(type(n) is int and n >= 0 for n in row["tokens"]),
              "invalid token count")
        check(all(re.fullmatch("[a-f0-9]{64}", row[k]) for k in ("key", "answer_sha256")), "bad digest")
    check(data["overall"] == score(rows), "overall score")
    check(data["categories"] == {k: score([r for r in rows if r["category"] == k]) for k in COUNTS},
          "category scores")
    check(data["token_fields"] == USAGE, "usage columns")
    check(data["usage"] == {k: sum(r["tokens"][i] for r in rows) for i, k in enumerate(USAGE)},
          "token totals")
    check(sum(data["models"]["reader"].values()) == sum(data["models"]["judge"].values()) == 3467,
          "model counts")
    print(data["overall"])


if __name__ == "__main__":
    verify(json.loads(Path(sys.argv[1]).read_bytes()))
