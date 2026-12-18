"""Join the two judgments by row order, IDs and prediction digests."""
import collections
import json
from pathlib import Path

here = Path(__file__).resolve().parent
a = [json.loads(s) for s in (here.parent / "omni/audit.jsonl").read_text().splitlines()]
b = [json.loads(s) for s in (here / "labels.jsonl").read_text().splitlines()]
if len(a) != len(b) or len(a) != len({x["question_id"] for x in a}) or len(a) != 500:
    raise ValueError("coverage")
counts = collections.Counter()
agreement = collections.Counter()
for i, (omni, original) in enumerate(zip(a, b)):
    for key in ("index", "question_id", "answer_sha256"):
        if omni[key] != original[key]:
            raise ValueError("mismatched input")
    label = original["correct"]
    if type(label) is not int or label not in (0, 1) or original["index"] != i:
        raise ValueError("invalid outcome")
    counts[omni["category"]] += label
    agreement[omni["correct"], label] += 1
print(sum(counts.values()), "of", len(b))
print(counts)
print(agreement)
