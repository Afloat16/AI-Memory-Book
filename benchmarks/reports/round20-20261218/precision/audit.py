"""Summarize complete local runs without distributing the underlying notes."""
from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import mean, median

BENCHMARK = "61a712a1754e7d27b6dee42da32a2c214b003ece"
WRAPPER = "02b2716b3d3c95275d293bce63e6e8e76906dcdb"
BASE = "13526a6133e46925b5d4dc304d21f1da533916de"
SPACE = "8e4deeceb828c16fca6bca784c945c5bf07c1bfa"
HF = "bf1a508a14fd38e4d316ff8932e8b9c4dea2a394"
SRC = Path("src/memory_book/named_recall.py")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def summarize(path, n):
    data = read(path)
    summary = data["retrieval"]
    observations = data["cases"]
    require(len(observations) == n == summary["totalCases"], "wrong coverage")
    require(sum(x["passed"] for x in observations) == summary["totalPassed"], "passes")
    timing = sorted(row["retrievalLatencyMs"] for row in observations)
    for percentile in (50, 95):
        k = f"p{percentile}LatencyMs"
        require(timing[math.ceil(n * percentile / 100)-1] == summary[k], k)
    for field in ("Precision", "Recall"):
        vals = [v for row in observations if (v := row[f"retrieval{field}"]) is not None]
        require(abs(mean(vals) - summary[f"mean{field}"]) <= .000051, field)
    scores = [{k: v for k, v in item.items() if k != "retrievalLatencyMs"}
              for item in observations]
    out = {k: v for k, v in summary.items() if k != "categories"}
    out["report_sha256"] = sha(path)
    out["score_rows_sha256"] = hashlib.sha256(
        json.dumps(scores, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    out["ingest_ms"] = data["ingestion"]["totalMs"]
    if n == 12:
        out["mean_drift"] = mean(r["driftScore"] for r in observations)
    return out


def run():
    require(sha("leaderboard.csv") == "93df972b753504ee88ac4bb3bc2c2ee5eee6c4381ff8a4197fb9f0f8dfba1522",
            "unexpected HF leaderboard")
    with open("leaderboard.csv", newline="") as fp:
        rows = list(csv.DictReader(fp))
    require(len(rows) == len({r["provider"] for r in rows}) == 13, "unexpected provider roster")
    leaders = {}
    for metric, op in (("mean_retrieval_precision", max), ("active_passed", max),
                       ("retrieval_p50_latency_ms", min), ("session_p50_latency_ms", min)):
        best = op(float(r[metric]) for r in rows if r[metric])
        leaders[metric] = {r["provider"]: best for r in rows if r[metric] and float(r[metric]) == best}
    original = Path("book") / SRC
    candidate = Path("fast") / SRC
    out = {
        "self_run": True, "organizer_accepted": False, "provider_base": BASE,
        "benchmark": BENCHMARK, "wrapper": WRAPPER,
        "hf_data": HF, "hf_space": SPACE, "hf_leaders": leaders,
        "hf_csv_sha256": sha("leaderboard.csv"),
        "named_recall_sha256": {"baseline": sha(original), "candidate": sha(candidate)},
        "wrapper_metadata_only": read("seed/bundle-verification.json"),
        "protocol_sha256": sha("seed/protocol-snapshot.json"),
        "github_baselines": {}, "trials": {}, "median_of_trial_p50_ms": {},
    }
    for suite, name, count in (("single-turn", "retrieval", 77), ("session", "session-retrieval", 12)):
        fname = name + "-report-ai-memory-book.json"
        official = Path("upstream/test-results/baseline")
        stats = {r["provider"]: r["retrieval"] for path in sorted(official.glob(name+"-report-*.json"))
                 for r in (read(path),)}
        out["github_baselines"][suite] = {
            "num_providers": len(stats),
            "lowest_p50": min((r["p50LatencyMs"], k) for k, r in stats.items()),
            "tenure": summarize(official / (name + "-report-tenure.json"), count),
        }
        canonical = set()
        for arm, prefix in (("baseline", "run"), ("candidate", "candidate")):
            trials = []
            for i in range(1, 6):
                base = Path(f"{prefix}-{i}")
                completed = read(base / "completion.json")
                require(completed["complete"] and completed["benchmark_commit"] == BENCHMARK,
                        "incomplete run")
                require(sha(base / "protocol-snapshot.json") == out["protocol_sha256"], "protocol")
                matrix = read(base / "matrix.json")
                require(len(matrix) == 2, "wrong suite count")
                record, = (r for r in matrix if r["suite"] == suite)
                require(record["report_sha256"] == sha(base / fname), "report mismatch")
                require(record["log_sha256"] == sha(base / (suite + ".tap")), "TAP mismatch")
                result = summarize(base / fname, count)
                result["tap_sha256"] = record["log_sha256"]
                result["exit_code"] = record["exit_code"]
                canonical.add(result["score_rows_sha256"])
                trials.append(result)
            out["trials"].setdefault(arm, {})[suite] = trials
            out["median_of_trial_p50_ms"].setdefault(arm, {})[suite] = median(
                x["p50LatencyMs"] for x in trials)
        out.setdefault("all_score_rows_equal", {})[suite] = len(canonical) == 1
    return out


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True, allow_nan=False))
