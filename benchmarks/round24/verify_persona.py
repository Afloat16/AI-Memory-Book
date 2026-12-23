"""Credential-free arithmetic and per-prompt comparison against the prior run."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys


def load(directory):
    records = [json.loads(s) for s in (directory / "audit.jsonl").read_bytes().splitlines()]
    summary = json.loads((directory / "scores.json").read_bytes())
    if len(records) != 5000 or [r["index"] for r in records] != list(range(5000)):
        raise ValueError("missing, repeated or out-of-order answer")
    for r in records:
        if type(r["correct"]) is not bool or not re.fullmatch(r"<final_answer>\([abcd]\)", r["answer"]):
            raise ValueError("unexpected answer")
    digest = hashlib.sha256("".join(r["prompt_sha256"] for r in records).encode()).hexdigest()
    if digest != "5531d4389ccc50008eb280e394454b02302e8f7f175bfa777abd437ffcc27bbe":
        raise ValueError("changed reader inputs")

    def totals(rows):
        correct = sum(r["correct"] for r in rows)
        return dict(correct=correct, total=len(rows), percent=round(100 * correct / len(rows), 6))

    by_category = {k: totals([r for r in records if r["category"] == k])
                   for k in {r["category"] for r in records}}
    if summary != dict(overall=totals(records), categories=by_category, ordered_sha256=digest,
                       dataset_sha256="95f2a8a324aab7baf2af937feae12731369e2abf7cad5ab3e170594cb25a3e52"):
        raise ValueError("scores disagree with individual answers")
    return records


def compare(old, new):
    changes = Counter()
    for a, b in zip(load(old), load(new), strict=True):
        if (a["category"], a["prompt_sha256"]) != (b["category"], b["prompt_sha256"]):
            raise ValueError("misaligned prompt or category")
        changes["unchanged" if a["correct"] == b["correct"] else "gained" if b["correct"] else "lost"] += 1
    return changes


if __name__ == "__main__":
    print(json.dumps(compare(*(Path(x) for x in sys.argv[1:])), sort_keys=True, indent=2))
