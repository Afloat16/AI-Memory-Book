"""Inspect a pinned release or check both complete runs before upstream packaging."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import math
from pathlib import Path
import sys

from benchmarks.longmemeval_v2 import MEMORY_TYPE, _sha256, normalize_params

RELEASE = "f152293e235517d504809563c833d7190b8c713b"
DIGESTS = {
    "questions.jsonl": "0a3ae5ebea938c24d7800e1e0b0828e08ae1646f939a53853b2b8cdc08e292b7",
    "haystacks/lme_v2_small.json": "9b5301defb23a088a5f06e45ff8d5f35e569d78305a66d492046a9fff9b46593",
    "haystacks/lme_v2_medium.json": "4756d5126347f0d18f045bb6c47b08cb3b23e9db24386cc48a9b2879e7969b59",
    "trajectories.jsonl": "363cec9a8e87aa8d9101ce4e600aadbf7031d674056ebe4f969e8424abc5f3c6",
}


def checked(root, name):
    path = root / name
    if _sha256(path) != DIGESTS[name]:
        raise ValueError(f"{name} differs from the pinned release")
    return path


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def validate_inputs(run, questions, stacks):
    inputs = run / "runtime_inputs"
    expected = {}
    for row in questions:
        question = row["question"]
        if row["image"]:
            question = {"text": question, "image": str(row["image"])}
        expected[row["id"]] = {**{k: v for k, v in row.items() if k != "image"},
                               "question": question}
    actual = load(inputs / "questions.json")
    if (len(actual) != len(expected)
            or any(row != expected.get(row["id"]) for row in actual)
            or {row["id"] for row in actual} != set(expected)):
        raise ValueError(f"{run} has partial or changed questions")
    if load(inputs / "haystack.json") != {qid: stacks[qid] for qid in expected}:
        raise ValueError(f"{run} has a different ordered haystack")
    config = load(inputs / "memory_config.json")
    if config["memory_type"] != MEMORY_TYPE:
        raise ValueError("Different memory method")
    return normalize_params(config["memory_params"])


def check_pair(root, tier, runs, rows, stacks):
    from leaderboard import submission_utils as api
    from data.public_data import resolve_question_image

    checked(root, "trajectories.jsonl")
    params, validated = [], []
    for domain, run in runs.items():
        questions = [{**q, "image": resolve_question_image(root, q["image"])}
                     for q in rows if q["domain"] == domain]
        params.append(validate_inputs(run, questions, stacks))
        validated.append(api.validate_run(run, domain, tier, method_override=MEMORY_TYPE))
        with (run / "per_question.jsonl").open(encoding="utf-8") as stream:
            for line in stream:
                record = json.loads(line)
                if record["haystack_ids"] != stacks[record["question_id"]]:
                    raise ValueError("Log does not match the released haystack")
    if params[0] != params[1]:
        raise ValueError("Different memory settings between domains")
    api.validate_run_pair(*validated)
    overview = api.build_metric_overview(api.combine_domain_metrics(*validated))
    accuracy, latency = overview["overall_full_set"], overview["memory_query_avg_seconds"]
    if not (0 <= accuracy <= 1 and math.isfinite(latency) and latency > 0):
        raise ValueError("Invalid accuracy or latency")
    return overview


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", required=True, type=Path)
    parser.add_argument("--data-root", required=True, type=Path)
    parser.add_argument("--tier", choices=["small", "medium"], required=True)
    parser.add_argument("--web", type=Path)
    parser.add_argument("--enterprise", type=Path)
    parser.add_argument("--target-gain", type=float)
    args = parser.parse_args()
    if bool(args.web) != bool(args.enterprise):
        parser.error("Provide both run directories or neither")
    if args.target_gain is not None and not math.isfinite(args.target_gain):
        parser.error("Target gain must be finite")
    sys.path.insert(0, str(args.upstream.resolve()))
    from leaderboard import compute_lafs as metric

    root = args.data_root.resolve()
    tier = args.tier
    with checked(root, "questions.jsonl").open(encoding="utf-8") as stream:
        rows = list(map(json.loads, stream))
    stacks = load(checked(root, f"haystacks/lme_v2_{tier}.json"))
    runs = {"web": args.web, "enterprise": args.enterprise}
    report = {"release": RELEASE, "tier": tier, "scope": "manifest only",
              "questions": len(rows), "images": sum(bool(r["image"]) for r in rows),
              "eval_functions": dict(Counter(r["eval_function"].split("|")[0] for r in rows))}
    for domain in runs:
        groups = [stacks[r["id"]] for r in rows if r["domain"] == domain]
        report[domain] = {"questions": len(groups), "ordered_haystacks": len(set(map(tuple, groups))),
                          "min_trajectories": min(map(len, groups)), "max_trajectories": max(map(len, groups))}

    def gain(pct, seconds):
        return metric.lafs_gain_for_submission(metric.fixed_frontier_points[tier],
                                               [metric.Point("single", pct, seconds)])

    if args.target_gain is not None:
        report["target_gain"] = args.target_gain
        report["hypothetical_min_correct_by_seconds"] = {
            t: next((n for n in range(len(rows) + 1)
                     if gain(100 * n / len(rows), t) > args.target_gain), None)
            for t in (1, 2, 5, 10, 20, 30, 60, 100, 150)}
    if args.web:
        overview = check_pair(root, tier, runs, rows, stacks)
        report.update(scope="local scored pair", overview=overview,
                      single_point_gain=gain(overview["overall_full_set"] * 100,
                                             overview["memory_query_avg_seconds"]))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
