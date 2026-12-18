"""Independent arithmetic check on public per-item records, no model needed."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re


def check(ok):
    if not ok:
        raise ValueError("unexpected audit records")


data = json.loads(Path(__file__).with_name("audit.json").read_bytes())
rows = data["records"]
check(len(rows) == data["calls"] == 1540)
check(len(set(r["key"] for r in rows)) == 1529)
check(Counter(r["category"] for r in rows) == {1: 282, 2: 321, 3: 96, 4: 841})
for i, r in enumerate(rows):
    check(type(r["correct"]) is bool and r["index"] == i)
    check(all(re.fullmatch("[a-f0-9]{64}", r[k]) for k in ("answer_sha256", "verdict_sha256", "key")))
    verdict = '{"label":"CORRECT"}' if r["correct"] else '{"label":"WRONG"}'
    check(sha256(verdict.encode()).hexdigest() == r["verdict_sha256"])
for cat in ("1", "2", "3", "4", "overall"):
    items = [r for r in rows if cat == "overall" or str(r["category"]) == cat]
    check(data["counts"][cat] == dict(n=len(items), correct=sum(r["correct"] for r in items)))
for field in ("input", "output", "judge_input", "judge_output"):
    check(all(type(r[field]) is int and r[field] >= 0 for r in rows))
    check(sum(r[field] for r in rows) == data["tokens"][field])
print(data["counts"], data["tokens"])
