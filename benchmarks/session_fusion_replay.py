"""Replay frozen rankings without using labels to generate candidates."""
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from benchmarks.session_fusion import backfill, fuse, rerank

PINS = {
    "bench-metrics.ts": "b057679e1e1b1376605f3ee3dd01b4881f134869fc70c4534469680546581dd8",
    "full-1.jsonl.gz": "3be99704f20df542efef05896bd3a657fb32af6ef8981701e5fee8f8fcd5d614",
    "full-2.jsonl.gz": "010664dfcfe6eefb17b9b4f34c0ed42cf1634c88b7f4abf1e929578260930382",
    "full-3.jsonl.gz": "c7c797515f5bddad5369f734ee19518fe8078c6f25280763407403841ef36b29",
    "score.mjs": "510615287b7b27e77bb085f99fb76c6feff3d7b803a458b058b4722d2f5f81de"
}


def summarize(rows, reports):
    def first(row, name):
        return next((i for i, key in enumerate(row["retrievedIds"][name], 1)
                     if key in row["relevantIds"]), 21)

    result = {"type": "historical replay, identical rankings in three runs",
              "n": len(rows),
              "k20": {name: {k: v for k, v in report.items()
                             if k not in ("categories", "failures")}
                      for name, report in reports.items()}}
    for k in (1, 5, 10, 20):
        stats = {}
        for name in ("personal", "rerank", "backfill"):
            pairs = [(set(row["relevantIds"]), row["retrievedIds"][name][:k])
                     for row in rows]
            stats[name] = {
                "hit": sum(bool(gold.intersection(ids)) for gold, ids in pairs),
                "complete": sum(gold.issubset(ids) for gold, ids in pairs),
                "mean_recall": sum(len(gold.intersection(ids)) / len(gold)
                                   for gold, ids in pairs) / len(rows),
            }
        result[f"at{k}"] = stats
    delta = [first(r, "personal") - first(r, "rerank") for r in rows]
    result["first_hit"] = {"better": sum(x > 0 for x in delta),
                           "worse": sum(x < 0 for x in delta), "same": delta.count(0)}
    result["categories"] = {
        category: {m: reports[m]["categories"][category]["mrr"]
                   for m in ("personal", "rerank", "backfill")}
        for category in reports["personal"]["categories"]
    }
    return result


def main(source, output):
    for name, digest in PINS.items():
        if hashlib.sha256((source / name).read_bytes()).hexdigest() != digest:
            raise ValueError(name)
    output.mkdir(parents=True, exist_ok=False)
    previous = None
    previous_metrics = None
    for run in (1, 2, 3):
        rows = []
        with gzip.open(source / f"full-{run}.jsonl.gz", "rt") as stream:
            for line in stream:
                row = json.loads(line)
                ranked = row["retrievedIds"]
                ranked["fusion"] = fuse(ranked["personal"], ranked["native"])
                ranked["rerank"] = rerank(ranked["personal"], ranked["native"])
                ranked["backfill"] = backfill(ranked["personal"], ranked["native"])
                if ranked["backfill"][:len(ranked["rerank"])] != ranked["rerank"]:
                    raise ValueError("Backfill changed the primary prefix")
                if set(ranked["rerank"]) != set(ranked["personal"]):
                    raise ValueError("Primary evidence changed")
                rows.append({k: row[k] for k in ("ordinal", "questionId", "category",
                                                "relevantIds", "retrievedIds")})
        if len(rows) != 500 or len({r["questionId"] for r in rows}) != 500:
            raise ValueError("Incomplete query population")
        if previous is not None and rows != previous:
            raise ValueError("Source rankings differ across runs")
        previous = rows
        target = output / f"trial-{run}.jsonl.gz"
        payload = "".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows)
        target.write_bytes(gzip.compress(payload.encode(), mtime=0))
        subprocess.run(["node", str(source / "score.mjs"), str(target)], check=True)
        metrics = json.loads((output / f"trial-{run}-metrics.json").read_bytes())
        if previous_metrics is not None and previous_metrics != metrics:
            raise ValueError("Scores differ across runs")
        previous_metrics = metrics
    summary = summarize(rows, metrics["reports"])
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
