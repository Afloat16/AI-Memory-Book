"""Verify BEAM 100K item, event-ordering, dimension and aggregate arithmetic.

This check needs only the public aggregate and anonymous per-question records.
It cannot authenticate a provider or determine whether verdicts are correct.
"""

from collections import defaultdict
from itertools import combinations
import json
import math
from pathlib import Path
from statistics import fmean, pstdev
import sys


def check(value, reason):
    if not value:
        raise ValueError(reason)


def close(value, target):
    check(math.isclose(value, target, rel_tol=0, abs_tol=1e-11), "value mismatch")


def recompute(row):
    count = row["rubric_count"]
    check(type(count) is int and count > 0, "missing rubric count")
    expected = 1 if row["category"] == "event_ordering" else count
    check(len(row["verdict_sha256"]) == expected, "judge call mismatch")
    if row["category"] != "event_ordering":
        items = row["item_scores"]
        check(row["method"] == "per_rubric_item" and len(items) == count, "rubric details")
        check(all(x in (0, 0.5, 1) for x in items), "invalid atomic score")
        return fmean(items)
    check(row["method"] == "kendall_tau_b", "ordering method")
    positions = row["positions"]
    check(len(positions) == count or (not positions and row["parse_failures"]), "position count")
    found = [p for p in positions if p > 0]
    coverage = len(found) / count
    close(coverage, row["ordering_coverage"])
    if len(found) < 2:
        check(row["tau_b"] is None, "insufficient events for a correlation")
        return coverage * 0.5
    pairs = list(combinations(found, 2))
    denominator = math.sqrt(len(pairs) * sum(x != y for x, y in pairs))
    tau = sum((x < y) - (x > y) for x, y in pairs) / denominator if denominator else 0.0
    close(tau, row["tau_b"])
    return coverage * max(0, (tau + 1) / 2)


def verify(data):
    rows = data["records"]
    check(len(rows) == data["reader_calls"] == data["overall"]["total_questions"] == 400,
          "missing questions")
    check(sum(len(r["verdict_sha256"]) for r in rows) == data["judge_calls"] == 878, "judge count")
    check(sum(r["parse_failures"] for r in rows) == data["parse_failures"], "parse failures")
    for k in ("input", "output", "judge_input", "judge_output"):
        check(sum(r[k] for r in rows) == data["tokens"][k], "token sum")
    by_dim = defaultdict(list)
    for i, row in enumerate(rows):
        check(row["index"] == i and row["group"] == i // 20, "row order")
        score = recompute(row)
        close(score, row["nugget_score"])
        by_dim[row["category"]].append(score)
    check(set(by_dim) == set(data["per_dimension"]) and len(by_dim) == 10, "dimensions")
    for dim, values in by_dim.items():
        metric = data["per_dimension"][dim]
        check(len(values) == metric["count"] == 40, "dimension count")
        close(fmean(values), metric["nugget_score_mean"])
        close(pstdev(values), metric["nugget_score_std"])
    values = [v for bucket in by_dim.values() for v in bucket]
    close(fmean(values), data["overall"]["nugget_score_mean"])
    close(pstdev(values), data["overall"]["nugget_score_std"])
    return 100 * fmean(values), 100 * pstdev(values)


if __name__ == "__main__":
    mean, sd = verify(json.loads(Path(sys.argv[1]).read_bytes()))
    print(f"400 questions, 878 judge calls, nugget mean {mean:.4f}%, population SD {sd:.4f} pp")
