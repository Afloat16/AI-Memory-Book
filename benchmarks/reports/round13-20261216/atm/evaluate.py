"""Offline retrieval and official scoring, with aggregate-only output."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from load import inputs

HERE = Path(__file__).resolve().parent


def materialize(data):
    """Build the upstream text fields with include_id=False and no file lookups."""
    ids, bodies = [], []
    for item in data["email"]:
        ids.append(item["id"])
        bodies.append(
            "\n".join(
                f"{label}: {item.get(key) or ''}"
                for label, key in (
                    ("Timestamp", "timestamp"),
                    ("Summary", "short_summary"),
                    ("Detail", "detail"),
                )
            )
        )
    for kind in ("image", "video"):
        for item in data[kind]:
            ids.append(Path(item[kind + "_path"]).stem)
            fields = [f"Type: {kind}"]
            fields.extend(
                f"{label}: {item.get(key) or ''}"
                for label, key in (
                    ("Timestamp", "timestamp"),
                    ("Location", "location_name"),
                    ("Short Caption", "short_caption"),
                    ("Caption", "caption"),
                    ("OCR", "ocr_text"),
                )
            )
            tags = item.get("tags") or []
            fields.append(
                "Tags: " + (", ".join(tags) if isinstance(tags, list) else str(tags))
            )
            bodies.append("\n".join(fields))
    if len(ids) != 11034 or len(set(ids)) != len(ids) or not all(ids):
        raise ValueError("unexpected source IDs")
    return ids, bodies


def retrieve(data):
    ids, texts = materialize(data)
    queries = [q["question"] for split in ("main", "hard") for q in data[split]]
    run = subprocess.run(
        [sys.executable, "-B", str(HERE / "retrieve.py")],
        input=json.dumps([texts, queries]).encode(),
        stdout=subprocess.PIPE,
        check=True,
    )
    original, calendar = json.loads(run.stdout)
    if len(original) != len(queries) or len(calendar) != len(queries):
        raise ValueError("incomplete retrieval")
    for row, other in zip(original, calendar):
        if (
            len(row) > 50
            or len(set(row)) != len(row)
            or sorted(row) != sorted(other)
            or any(type(i) is not int or not 0 <= i < len(ids) for i in row)
        ):
            raise ValueError("invalid ranking")
    return ids, original, calendar


def evaluate(data, ids, ranked, checkout):
    import runpy
    import statistics

    evaluator = (
        checkout / "memqa/utils/evaluator/evaluate_retrieval/comprehensive_eval.py"
    )
    digest = hashlib.sha256(evaluator.read_bytes()).hexdigest()
    if digest != "eeda90fa3338b84906048b918ae0d6efdaf675ef28442884784a4f3e0d5c4d7b":
        raise ValueError("unexpected public scorer")
    score = runpy.run_path(str(evaluator))["compute_metrics"]
    source_ids = set(ids)
    results = {"evaluator_sha256": digest, "corpus_count": len(ids)}
    cursor = 0
    for split, n in [("main", 1013), ("hard", 31)]:
        questions = data[split]
        if len(questions) != n or len({item["id"] for item in questions}) != n:
            raise ValueError("QA coverage mismatch")
        ranks = ranked[cursor : cursor + n]
        cursor += n
        details = []
        for item, row in zip(questions, ranks, strict=True):
            gold = list(dict.fromkeys(str(g) for g in item["evidence_ids"] if g))
            if not gold or not set(gold) <= source_ids or len(gold) > 50:
                raise ValueError("missing evidence or insufficient depth")
            details.append(
                {
                    "id": item["id"],
                    "gt_evidence_ids": gold,
                    "retrieval_ids": [ids[i] for i in row],
                }
            )
        values = [1, 5, 10]
        official = score(details, values)
        if official["gt_stats"]["count_with_gt"] != n:
            raise ValueError("incomplete denominator")
        checks = {}
        for k in values:
            totals = []
            for item in details:
                expected = set(item["gt_evidence_ids"])
                found = set(item["retrieval_ids"][:k])
                totals.append(sum(e in found for e in expected) / len(expected))
            macro = statistics.mean(totals)
            if abs(macro - official["metrics"][f"recall@{k}"]) > 1e-12:
                raise ValueError("inconsistent macro average")
            checks[str(k)] = {
                "any_count": sum(v > 0 for v in totals),
                "all_count": totals.count(1),
                "mean": macro,
            }
        results[split] = {
            "official": official,
            "checks": checks,
            "fewer_than_ten": sum(len(row) < 10 for row in ranks),
            "over_ten_gold": sum(len(x["gt_evidence_ids"]) > 10 for x in details),
            "ranks_sha256": hashlib.sha256(json.dumps(ranks).encode()).hexdigest(),
        }
    if cursor != len(ranked):
        raise ValueError("extraneous ranking")
    return results


def compare(data, checkout):
    ids, original, calendar = retrieve(data)
    results = {
        "base": evaluate(data, ids, original, checkout),
        "calendar": evaluate(data, ids, calendar, checkout),
    }
    pairs = {}
    cursor = 0
    for split in ("main", "hard"):
        changes = {k: {"up": 0, "down": 0, "equal": 0} for k in (1, 5, 10)}
        for item in data[split]:
            gold = set(item["evidence_ids"])
            for k, counts in changes.items():
                base = len({ids[i] for i in original[cursor][:k]} & gold)
                new = len({ids[i] for i in calendar[cursor][:k]} & gold)
                counts["up" if new > base else "down" if new < base else "equal"] += 1
            cursor += 1
        pairs[split] = changes
    results["paired"] = pairs
    return results


if __name__ == "__main__":
    print(json.dumps(compare(inputs(), Path(sys.argv[1])), indent=2))
