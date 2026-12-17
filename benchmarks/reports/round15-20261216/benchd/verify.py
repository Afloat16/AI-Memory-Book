"""Compare unedited local Bench'd CLI receipts. Needs PyNaCl, never an endpoint."""

import argparse
import hashlib
import json
from pathlib import Path

from nacl.signing import VerifyKey

TASKS = ("knowledge-retrieval-v1", "knowledge-scale-v1", "reliability-v1")


def digest(data):
    payload = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(root, task):
    files = list((root / task).glob("*/manifest.signed.json"))
    require(len(files) == 1, f"expected exactly one {task} receipt in {root}")
    raw = json.loads(files[0].read_bytes())
    manifest = raw["manifest"]
    checksum = digest(manifest)
    require(
        checksum == raw["manifest_hash"] and raw["signing_mode"] == "local",
        "bad hash or mode",
    )
    VerifyKey(bytes.fromhex(raw["public_key"])).verify(
        checksum.encode("ascii"), bytes.fromhex(raw["signature"])
    )
    require(
        manifest["system"]["name"] == "ai-memory-book" and manifest["judge"] is None,
        "system or judge",
    )
    require(manifest["benchmark"]["slug"] == task, "benchmark")
    traces = manifest["traces"]
    for trace in traces:
        require(
            trace["status"] == "scored" and type(trace["scored_correct"]) is bool,
            "unscored",
        )
        require(
            not trace["generated_answer"]
            and not trace["raw_recall"].startswith("[ADAPTER ERROR]"),
            "adapter",
        )
        require(
            trace["response"] == trace["raw_recall"], "non-extractive scoring input"
        )
        user = [
            turn["content"]
            for turn in trace["ingest_history"]
            if turn["role"] == "user"
        ]
        excerpt = trace["raw_recall"]
        require(
            excerpt == "I don't know."
            or (excerpt and any(excerpt in text for text in user)),
            "unsupported text",
        )
    count = len(traces)
    passed = sum(t["scored_correct"] for t in traces)
    summary = {
        "total_questions": count,
        "scored_questions": count,
        "pending_questions": 0,
        "passed": passed,
        "failed": count - passed,
    }
    require(
        count and len({r["question_id"] for r in traces}) == count, "empty or duplicate"
    )
    require(manifest["summary"] == summary, "summary")
    stable = {
        k: manifest[k] for k in ("benchmark", "system", "harness", "scores", "summary")
    }
    stable["traces"] = [
        {k: v for k, v in row.items() if k not in {"trace_id", "latency_ms"}}
        for row in traces
    ]
    return stable


def audit(reference, candidate, *replays):
    results = {}
    for task in TASKS:
        a, b = read(reference, task), read(candidate, task)
        for replay in replays:
            require(read(replay, task) == b, f"backend drift on {task}")
        require(
            a["benchmark"] == b["benchmark"] and a["harness"] == b["harness"],
            "harness drift",
        )
        unchanged = 0
        improved, regressed, changed = [], [], []
        keys = (
            "question_id",
            "dimension",
            "query",
            "ingest_history",
            "expected_answer",
            "scoring_method",
        )
        for before, after in zip(a["traces"], b["traces"], strict=True):
            require(all(before[key] == after[key] for key in keys), "unpaired cases")
            if before["raw_recall"] != after["raw_recall"]:
                changed.append(before["question_id"])
            if before["scored_correct"] == after["scored_correct"]:
                unchanged += 1
            elif after["scored_correct"]:
                improved.append(before["question_id"])
            else:
                regressed.append(before["question_id"])
        results[task] = {
            "total": len(b["traces"]),
            "distinct_queries": len({q["query"] for q in b["traces"]}),
            "passed": [s["summary"]["passed"] for s in (a, b)],
            "unchanged_verdicts": unchanged,
            "improved": improved,
            "regressed": regressed,
            "changed_excerpts": changed,
            "provider_versions": [s["system"]["version"] for s in (a, b)],
            "runner_version": b["harness"]["version"],
            "overall": {k: b["scores"][k]["overall"] for k in ("verified", "nuance")},
            "stable_sha256": [digest(a), digest(b)],
        }
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("replays", type=Path, nargs="*")
    args = parser.parse_args()
    print(json.dumps(audit(args.reference, args.candidate, *args.replays), indent=2))
