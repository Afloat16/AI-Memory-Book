"""Verify the public LoCoMo audit using only the Python standard library."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ORDER = "acac0c45e6f6c8b6c171cb4db4eff448bc93ac59715ee3c24344280966cc6d3a"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def verify(data):
    rows = data["records"]
    check(len(rows) == data["calls"] == 1540, "incomplete results")
    check(len(set(r["key"] for r in rows)) == 1529, "unexpected deduplication")
    order = [[r[k] for k in ("index", "key", "group", "category")] for r in rows]
    encoded = json.dumps(order, separators=(",", ":")).encode()
    check(sha256(encoded).hexdigest() == ORDER, "inconsistent prompt order or category")
    check(Counter(r["category"] for r in rows) == {1: 282, 2: 321, 3: 96, 4: 841}, "split")
    for i, row in enumerate(rows):
        check(type(row["correct"]) is bool and row["index"] == i, "unexpected row")
        for field in ("answer_sha256", "verdict_sha256", "key"):
            check(re.fullmatch("[a-f0-9]{64}", row[field]), "invalid digest")
        label = "CORRECT" if row["correct"] else "WRONG"
        records = (json.dumps({"label": label}, separators=(",", sep)) for sep in (":", ": "))
        check(row["verdict_sha256"] in {sha256(x.encode()).hexdigest() for x in records},
              f"unexpected judge serialization at row {i}")
    for cat in ("1", "2", "3", "4", "overall"):
        items = [r for r in rows if cat == "overall" or str(r["category"]) == cat]
        check(data["counts"][cat] == dict(n=len(items), correct=sum(r["correct"] for r in items)),
              f"incorrect counts for {cat}")
    for field in ("input", "output", "judge_input", "judge_output"):
        check(all(type(r[field]) is int and r[field] >= 0 for r in rows), field)
        check(sum(r[field] for r in rows) == data["tokens"][field], f"incorrect total for {field}")
    print(data["counts"], data["tokens"])


if __name__ == "__main__":
    audit = Path(sys.argv[1]) if sys.argv[1:] else Path(__file__).with_name("audit.json")
    verify(json.loads(audit.read_bytes()))
