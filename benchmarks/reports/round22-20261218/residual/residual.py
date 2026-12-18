"""Join public labels to verified reader inputs. No model outputs or API needed."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path


SPLIT = "d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442"
ORIGINAL = "83c325d0d11f1bd96d65b87ab71efcd47c1448a4c775fb5e8f10ec2234c99e3f"
OMNI = "557477182d7219beaa0fd2ec794ae302fa2767d59796889396fb0875c0465072"
PROMPTS = "063553455ae9a666fafec4719f5fa5a0e0e4251b4b1bdb39680d3fa1466b192e"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def verified(path, digest):
    raw = path.read_bytes()
    check(sha256(raw).hexdigest() == digest, "unexpected file digest")
    return raw


def evidence(row, prompt):
    """Count original marked turns as a multiset of (date, role, full text)."""
    required = Counter()
    sessions = 0
    for date, session in zip(row["haystack_dates"], row["haystack_sessions"], strict=True):
        cited = [(date, t["role"], t["content"]) for t in session if t.get("has_answer") is True]
        sessions += int(bool(cited))
        required.update(cited)
    positions = {
        (i, j): (session["date"], turn["role"], turn["content"])
        for i, session in enumerate(prompt["history"]) for j, turn in enumerate(session["turns"])
    }
    shown = Counter(positions.values()) & required
    hinted = any(positions[i, j] in required for i, j, *_ in prompt["calendar_hints"])
    if "_abs" in row["question_id"]:
        coverage = "abstention"
    elif not required:
        coverage = "unmarked"
    elif shown == required:
        coverage = "full"
    elif shown:
        coverage = "partial"
    else:
        coverage = "none"
    return coverage, sessions, hinted, required.total(), shown.total()


def cell():
    return dict(n=0, both_correct=0, both_wrong=0, original_only_wrong=0,
                omni_only_wrong=0, original_wrong=0, omni_wrong=0)


def audit(root, dataset, prompts):
    rows = json.loads(verified(dataset, SPLIT))
    original = [json.loads(b) for b in verified(root / "original/labels.jsonl", ORIGINAL).splitlines()]
    omni = [json.loads(b) for b in verified(root / "omni/audit.jsonl", OMNI).splitlines()]
    check(len(rows) == len({r["question_id"] for r in rows}) == len(original) == len(omni) == 500,
          "missing or duplicate questions")
    ordered = "".join(r["key"] for r in omni)
    check(sha256(ordered.encode()).hexdigest() == PROMPTS, "prompt order")
    stats = defaultdict(cell)
    marked = Counter()
    for i, (row, a, b) in enumerate(zip(rows, original, omni, strict=True)):
        check(a["index"] == b["index"] == i and a["answer_sha256"] == b["answer_sha256"],
              "different predictions or order")
        check(row["question_id"] == a["question_id"] == b["question_id"]
              and row["question_type"] == b["category"], "metadata mismatch")
        check(type(a["correct"]) is int and a["correct"] in (0, 1) and type(b["correct"]) is bool,
              "invalid judgment")
        prompt = json.loads(verified(prompts / (b["key"] + ".json"), b["key"]))
        check(prompt["question"] == row["question"] and prompt["as_of"] == row["question_date"],
              "mismatched prompt")
        coverage, sessions, hinted, total, present = evidence(row, prompt)
        category = b["category"]
        fields = ["overall", "coverage/" + coverage, "category/" + category,
                  "cross/" + category + "/" + coverage]
        if coverage in ("full", "partial", "none"):
            marked["items"] += 1
            marked["cited_turns"] += total
            marked["retained_turns"] += present
            if category == "multi-session":
                fields.append("multi_cited_sessions/" + (str(sessions) if sessions <= 3 else "4+"))
            if category == "temporal-reasoning":
                fields.append("temporal_hint/" + ("on_cited_turn" if hinted else "no_cited_turn_hint"))
        wrong_a, wrong_b = not a["correct"], not b["correct"]
        label = {(False, False): "both_correct", (True, True): "both_wrong",
                 (True, False): "original_only_wrong", (False, True): "omni_only_wrong"}[wrong_a, wrong_b]
        for name in fields:
            group = stats[name]
            group["n"] += 1
            group[label] += 1
            group["original_wrong"] += int(wrong_a)
            group["omni_wrong"] += int(wrong_b)
    return {"marked": marked, "groups": stats}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("prompts", type=Path)
    parser.add_argument("--reports", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    print(json.dumps(audit(args.reports, args.dataset, args.prompts), sort_keys=True, indent=2))
