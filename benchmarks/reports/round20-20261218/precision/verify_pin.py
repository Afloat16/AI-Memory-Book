"""Check three fresh HTTP trials over the exact final provider and wrapper."""
from pathlib import Path
from statistics import median
import json
import sys

from audit import BENCHMARK, read, require, sha, summarize

PROVIDER = "aeb81a1e6021219d57b400f06710dee8f674cbd5"
MANIFEST = "13fb6df23cdf16c2083afb724f4b8fd04ece9b20b7d227271e2429746cf8e91f"


def verify(root, comparison):
    out = {
        "self_run": True,
        "organizer_accepted": False,
        "provider": PROVIDER,
        "benchmark": BENCHMARK,
        "wrapper_manifest_sha256": MANIFEST,
        "docker": False,
        "trials": {},
    }
    for trial in ("first", "second", "third"):
        p = root / trial
        b = read(p / "bundle-verification.json")
        require(b["manifest_sha256"] == MANIFEST and b["provider_commit"] == PROVIDER, "pin")
        c = read(p / "completion.json")
        require(c["complete"] and c["benchmark_commit"] == BENCHMARK and
                c["provider_commit"] == PROVIDER, "completion")
        matrix = read(p / "matrix.json")
        require(len(matrix) == 2, "suite count")
        tests = out["trials"][trial] = {}
        for suite, n in (("single-turn", 77), ("session", 12)):
            row, = (item for item in matrix if item["suite"] == suite)
            report = p / row["report"]
            require(row["complete"] and row["report_sha256"] == sha(report), "report")
            require(row["log_sha256"] == sha(p / (suite + ".tap")), "TAP")
            stats = summarize(report, n)
            stats["exit_code"] = row["exit_code"]
            stats["tap_sha256"] = row["log_sha256"]
            target = comparison["trials"]["baseline"][suite][0]
            stats["same_score_rows_as_baseline"] = (
                target["score_rows_sha256"] == stats["score_rows_sha256"])
            tests[suite] = stats
    out["median_of_trial_p50_ms"] = {
        key: median(r[key]["p50LatencyMs"] for r in out["trials"].values())
        for key in ("single-turn", "session")
    }
    return out


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1]), read(sys.argv[2])), indent=2, allow_nan=False))
