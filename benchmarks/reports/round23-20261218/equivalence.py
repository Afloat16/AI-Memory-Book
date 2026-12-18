"""Check downloaded evidence-pack zip files offline. Output excludes all conversations."""
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path
from statistics import fmean, median
import sys
from zipfile import ZipFile


def check(value):
    if not value:
        raise ValueError("unexpected receipt")


def read(path):
    with ZipFile(path) as z:
        parse = lambda name: json.loads(z.read(name + ".json"))
        source = parse("source-receipt")
        summary = parse("summary")
        case = parse("job-receipt")
        for name, digest in parse("artifact-manifest").items():
            check(sha256(z.read(name)).hexdigest() == digest)
        check(source["run_id"] == "50248899928" and source["run_attempt"] == "1")
        check(source["git_checkout_sha"] == "d460e4681c67c11b9b3a5bf7b768182d21e97fdc")
        check(source["freeze_sha256"] == "7c6a0fa8b357024342d6dcad850f1f8c5d6c01fb76f6d65d97cebcdec57acac3")
        check(source["source_files"] == 122 and source["model_calls"] == 0)
        check(case["complete"] and summary["complete"] and summary["model_calls"] == 0)
        dataset, mode = source["dataset"], source["segmentation"]
        check(dataset == case["dataset"] == summary["dataset"] and mode == case["segmentation"])
        raw = z.read("per-query.jsonl")
        check(sha256(raw).hexdigest() == summary["per_query_sha256"])
        check(sha256(z.read("payloads.jsonl.gz")).hexdigest() == summary["payloads_gzip_sha256"])
        rows = [json.loads(line) for line in raw.splitlines()]
        n = {"locomo": 1986, "longmemeval": 500}[dataset]
        check(n == len(rows) == len({r["case_id"] for r in rows}) == summary["equal_payload_cases"])
        check(all(r["equal"] and len(r["rounds"]) == 4 for r in rows))
        stats = {}
        for key in ("reference", "candidate"):
            times = [t[key + "_seconds"] for r in rows for t in r["rounds"]]
            check(all(x > 0 and math.isfinite(x) for x in times))
            check(math.isclose(fmean(times), summary["timing"][key]["mean_seconds"]))
            stats[key + "_mean_ms"] = fmean(times) * 1000
            stats[key + "_median_ms"] = median(times) * 1000
        ratio = stats["candidate_mean_ms"] / stats["reference_mean_ms"]
        check(math.isclose(ratio, summary["timing"]["candidate_over_reference_mean"]))
        return dataset + "/" + mode, dict(cases=n, timed_pairs=n*4, candidate_over_reference=ratio,
                                          per_query_sha256=summary["per_query_sha256"], **stats)


if __name__ == "__main__":
    results = dict(read(path) for path in map(Path, sys.argv[1:]))
    check(set(results) == {a + "/" + b for a,b in product(
        ["locomo", "longmemeval"], ["session", "adaptive", "turn"])})
    print(json.dumps(results, indent=2, sort_keys=True))
