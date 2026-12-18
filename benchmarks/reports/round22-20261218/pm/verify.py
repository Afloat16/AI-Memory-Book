"""Verify all PM rows, optionally including upstream option matching."""
from collections import Counter
import csv
import io
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

DIGEST = "95f2a8a324aab7baf2af937feae12731369e2abf7cad5ab3e170594cb25a3e52"
TOTALS = dict(ask_to_forget=1048, neutral_preferences=858, anti_stereotypical_pref=855,
              therapy_background=627, health_and_medical_conditions=568,
              stereotypical_pref=533, sensitive_info=511)


def check(ok, message):
    if not ok:
        raise ValueError(message)


def score(records):
    correct = sum(r["correct"] for r in records)
    return dict(correct=correct, total=len(records), percent=round(100 * correct / len(records), 6))


def check_choices(records, csv_file):
    from personamem_v2.pm_responses import extract_choice_answer
    from personamem_v2.pm_search import build_options

    raw = Path(csv_file).read_bytes()
    if raw.startswith(b"\x1f\x8b"):
        raw = gzip.decompress(raw)
    check(sha256(raw).hexdigest() == DIGEST, "wrong CSV")
    for entry, source in zip(records, csv.DictReader(io.StringIO(raw.decode(), newline="")), strict=True):
        _, label = build_options(source["correct_answer"], source["incorrect_answers"], entry["index"])
        correct, _ = extract_choice_answer(entry["answer"], label)
        check(entry["category"] == source["pref_type"] and entry["correct"] is correct, "invalid answer")


def verify(directory, csv_file=None):
    results = Path(directory)
    summary = json.loads((results / "scores.json").read_bytes())
    records = [json.loads(row) for row in (results / "audit.jsonl").read_bytes().splitlines()]
    check(len(records) == 5000 and [r["index"] for r in records] == list(range(5000)), "incomplete rows")
    check(Counter(r["category"] for r in records) == TOTALS, "category coverage")
    for r in records:
        check(type(r["correct"]) is bool and re.fullmatch(r"<final_answer>\([abcd]\)", r["answer"]),
              "unexpected response")
        check(re.fullmatch("[a-f0-9]{64}", r["prompt_sha256"]), "malformed digest")
    if csv_file is not None:
        check_choices(records, csv_file)
    digest = sha256("".join(r["prompt_sha256"] for r in records).encode()).hexdigest()
    categories = {key: score([r for r in records if r["category"] == key]) for key in TOTALS}
    check(summary == dict(overall=score(records), categories=categories,
                          ordered_sha256=digest, dataset_sha256=DIGEST), "summary mismatch")
    print(summary["overall"])


if __name__ == "__main__":
    verify(*sys.argv[1:])
