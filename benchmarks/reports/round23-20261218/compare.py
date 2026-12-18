"""Paired comparisons across two complete runs. No model calls or data downloads."""
import json
from collections import Counter
from pathlib import Path
from statistics import fmean, pstdev
import sys


ROOT = Path(__file__).resolve().parent
PREVIOUS = ROOT.parent / "round22-20261218"
TASKS = {"locomo": 1540, "beam100k": 400, "beam10m": 200, "halumem": 3467}


def run(task):
    versions = []
    for folder in (PREVIOUS, ROOT):
        data = json.loads((folder / task / "audit.json").read_bytes())
        rows = data["records"]
        if len(rows) != TASKS[task] or not all(r["index"] == i for i, r in enumerate(rows)):
            raise ValueError("wrong denominator or index order")
        if task.startswith("beam") and data["parse_failures"]:
            raise ValueError("inspect failed judge parses before comparing")
        versions.append(rows)
    pairs = list(zip(*versions, strict=True))
    if not all((a["group"], a["category"]) == (b["group"], b["category"]) for a, b in pairs):
        raise ValueError("different history or question ordering")

    score = "nugget_score" if task.startswith("beam") else "correct"

    def summary(items):
        left, right = ([r[i][score] for r in items] for i in (0, 1))
        if not all(0 <= x <= 1 for x in left + right):
            raise ValueError("score outside range")
        delta = [b - a for a, b in zip(left, right, strict=True)]
        return dict(
            n=len(items), previous=round(100 * fmean(left), 6),
            latest=round(100 * fmean(right), 6), sd_pp=round(100 * pstdev(right), 6),
            change_pp=round(100 * fmean(delta), 6),
            higher=sum(x > 1e-12 for x in delta), lower=sum(x < -1e-12 for x in delta),
            equal=sum(abs(x) <= 1e-12 for x in delta),
        )

    sizes = Counter(a["category"] for a, _ in pairs)
    by_category = {str(k): summary([(a, b) for a, b in pairs if a["category"] == k])
                   for k in sorted(sizes)}
    return dict(overall=summary(pairs), categories=by_category)


if __name__ == "__main__":
    for name in sys.argv[1:] or [t for t in TASKS if (ROOT / t / "audit.json").exists()]:
        actual = run(name)
        expected = json.loads((ROOT / name / "comparison-by-question.json").read_bytes())
        if actual != expected:
            raise ValueError(name + " arithmetic mismatch")
        print(name, actual["overall"])
