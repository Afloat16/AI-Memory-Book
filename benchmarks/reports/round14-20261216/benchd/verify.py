"""Check unedited Bench'd receipts offline and compare optional fresh CLI runs."""

import argparse
import hashlib
import json
from pathlib import Path

from nacl.signing import VerifyKey


TASKS = ("knowledge-retrieval-v1", "knowledge-scale-v1", "reliability-v1")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_run(root, task):
    files = list((root / task).glob("*/manifest.signed.json"))
    if len(files) != 1:
        raise ValueError(f"{task} needs exactly one receipt, found {len(files)}")
    raw = files[0].read_bytes()
    signed = json.loads(raw)
    m = signed["manifest"]
    checksum = digest(canonical(m))
    if signed["manifest_hash"] != checksum or signed["signing_mode"] != "local":
        raise ValueError(f"{task} hash or signing mode mismatch")
    key = VerifyKey(bytes.fromhex(signed["public_key"]))
    key.verify(checksum.encode("ascii"), bytes.fromhex(signed["signature"]))
    if (m["benchmark"]["slug"] != task or m["system"]["name"] != "ai-memory-book"
            or m["judge"] is not None):
        raise ValueError(f"{task} unexpected benchmark, system or judge")

    rows = m["traces"]
    if not rows or any(r["status"] != "scored" or r["generated_answer"]
                       or r["raw_recall"].startswith("[ADAPTER ERROR]")
                       or type(r["scored_correct"]) is not bool for r in rows):
        raise ValueError(f"{task} incomplete or unexpected trace")
    misses = [r["question_id"] for r in rows if not r["scored_correct"]]
    summary = dict(total_questions=len(rows), scored_questions=len(rows),
                   pending_questions=0, passed=len(rows) - len(misses), failed=len(misses))
    if summary != m["summary"]:
        raise ValueError(f"{task} trace counts disagree with summary")
    stable = {k: m[k] for k in ("system", "benchmark", "harness", "scores", "summary")}
    stable["traces"] = [{k: v for k, v in r.items() if k not in ("trace_id", "latency_ms")}
                        for r in rows]
    return {
        "receipt_sha256": digest(raw),
        "stable_sha256": digest(canonical(stable)),
        "adapter_version": m["system"]["version"],
        "runner_version": m["harness"]["version"],
        "distinct_queries": len({r["query"] for r in rows}),
        "summary": summary,
        "misses": misses,
        "overall": {k: m["scores"][k]["overall"] for k in ("verified", "nuance")},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("replays", type=Path, nargs="*")
    args = parser.parse_args()
    results = {}
    for task in TASKS:
        reference = read_run(args.reference, task)
        for i, replay in enumerate(args.replays, 1):
            if read_run(replay, task)["stable_sha256"] != reference["stable_sha256"]:
                raise ValueError(f"{task} replay {i} differs from reference")
        results[task] = reference
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
