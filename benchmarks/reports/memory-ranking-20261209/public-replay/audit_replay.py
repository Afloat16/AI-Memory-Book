"""Audit the completed public replay; this never invokes retrieval or changes scores."""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path
import shutil
import zipfile
import sys

ROOT = Path(__file__).resolve().parents[4]
ART = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / ".artifacts/public-memory-48225023865/artifact"
OLD = ROOT / "benchmarks/reports/memory-leaderboards-20261208/hosted-48083513388"
OUT = ROOT / "benchmarks/reports/memory-ranking-20261209/public-replay"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def aggregate(rows):
    eligible = [r for r in rows if r["metrics"]["eligible"]]
    return {
        "queries": len(rows),
        "eligible_queries": len(eligible),
        "gold_units": sum(r["metrics"]["gold_units"] for r in eligible),
        "full_units": sum(r["metrics"]["full_units"] for r in eligible),
        "partial_units": sum(r["metrics"]["partial_units"] for r in eligible),
        "page_full_units": sum(r["metrics"]["page_full_units"] for r in eligible),
        "all_full_queries": sum(r["metrics"]["all_full"] is True for r in eligible),
    }


archive = ART.parent / "original-artifact.zip"
assert archive.stat().st_size == 9097856
assert digest(archive.read_bytes()) == "268a4b3661a87c9e191ade1d15a2262c4abec33dab8515896d4f636cbe79dae6"
with zipfile.ZipFile(archive) as zipped:
    assert zipped.testzip() is None
    assert len(zipped.namelist()) == len(set(zipped.namelist()))
    for name in zipped.namelist():
        assert zipped.read(name) == (ART / name).read_bytes(), name
manifest = read(ART / "artifact-manifest.json")
assert set(manifest) == {p.relative_to(ART).as_posix() for p in ART.rglob("*") if p.is_file()} - {"artifact-manifest.json"}
for name, sha in manifest.items():
    assert digest((ART / name).read_bytes()) == sha, name
sources = read(ART / "source-manifest.json")
for name, sha in sources.items():
    assert digest((ART / "source" / name).read_bytes()) == sha, name
    assert digest((ROOT / name).read_bytes()) == sha, name
assert digest((ART / "source-manifest.json").read_bytes()) == (ART / "source-manifest.sha256").read_text().split()[0]
traces = {r["run"]: r for r in read(ART / "trace-manifest.json")}
matrix = read(ART / "matrix.json")
assert len(matrix) == len(traces) == 8
protocol = read(ROOT / "benchmarks/public_memory_protocol.json")
expected = {"locomo-development":304, "locomo-test":1682,
            "longmemeval-development":100, "longmemeval-test":400}
family_clean = set(read(ROOT / "benchmarks/longmemeval_family_strata.json")["strata"]["family_clean"]["case_ids"])
audit = {"status":"pass", "run_id":48225023865,
         "run_url":"https://github.com/Afloat16/AI-Memory-Book/actions/runs/48225023865",
         "artifact_id":16247507309,
         "artifact_zip_sha256":"268a4b3661a87c9e191ade1d15a2262c4abec33dab8515896d4f636cbe79dae6",
         "artifact_zip_bytes":9097856,
         "artifact_expires_at":"2027-01-08T04:06:43Z",
         "source_commit":"f9e8b8a42954637b1273bc038c9d82ab9a1da2b5",
         "checkout_commit":"55e5d7ae52829ab0249ca648758cc5bd3d2818fd",
         "source_and_merge_tree":"37491620c7b49005b30e4c6af34bead11ee310b8",
         "verified_artifact_files":len(manifest), "verified_source_files":len(sources),
         "prior_run":48083513388, "runs":[],
         "limits":["Regression on previously observed public questions; not a new holdout.",
                   "Compares retained prior per-query diagnostic metrics and context lengths, not full prior payload bytes.",
                   "No answer generation, model judging, accepted leaderboard rank, or cross-environment speed claim."]}
OUT.mkdir(parents=True, exist_ok=True)
for item in matrix:
    name = item["run"]
    assert item["status"] == "complete" and item["exit_code"] == 0
    tr = traces[name]
    assert tr["has_completion_receipt"]
    compressed = (ART / tr["path"]).read_bytes()
    raw = gzip.decompress(compressed)
    assert digest(compressed) == tr["gzip_sha256"] and len(compressed) == tr["gzip_bytes"]
    assert digest(raw) == tr["original_sha256"] == item["results_sha256"] and len(raw) == tr["original_bytes"]
    rows = [json.loads(line) for line in raw.splitlines()]
    metadata = read(ART / "runs" / name / "metadata.json")
    summary = read(ART / "runs" / name / "summary.json")
    ids = [r["case_id"] for r in rows]
    assert len(rows) == len(set(ids)) == expected[item["dataset"] + "-" + item["split"]] == item["cases"]
    assert ids == metadata["data"]["splits"][item["split"]]["case_ids"] == protocol["datasets"][item["dataset"]]["splits"][item["split"]]["case_ids"]
    assert metadata["protocol_sha256"] == digest((ROOT / "benchmarks/public_memory_protocol.json").read_bytes())
    assert summary["complete"] is True
    sums = aggregate(rows)
    for key, value in sums.items():
        assert summary["overall"][key] == value, (name, key)
    oldrows = [json.loads(line) for line in gzip.decompress((OLD / name / "per-query-metrics.jsonl.gz").read_bytes()).splitlines()]
    assert [r["case_id"] for r in oldrows] == ids
    metrics_equal = 0
    for row, prior in zip(rows, oldrows):
        for key in ("dataset", "case_id", "group_id", "split", "category", "context_chars"):
            assert row[key] == prior[key], (name, row["case_id"], key)
        for key, value in prior["metrics"].items():
            actual = len(row["metrics"]["unresolved_gold_ids"]) if key == "unresolved_gold_count" else row["metrics"][key]
            assert actual == value, (name, row["case_id"], key)
        assert len(row["context"]) == row["context_chars"] <= 2400
        assert len(row["results"]) <= 5
        metrics_equal += 1
    record = {"run":name, "queries":len(rows), "exact_protocol_ids":True,
              "all_prior_retained_metrics_and_context_lengths_equal":metrics_equal,
              "recomputed_counts":sums, "raw_trace_sha256":digest(raw),
              "gzip_trace_sha256":digest(compressed)}
    if item["dataset"] == "longmemeval" and item["split"] == "test":
        cleanrows = [r for r in rows if r["case_id"] in family_clean]
        assert len(cleanrows) == 389
        record["family_clean_counts"] = aggregate(cleanrows)
    audit["runs"].append(record)
    dest = OUT / name
    dest.mkdir(exist_ok=True)
    shutil.copyfile(ART / "runs" / name / "summary.json", dest / "summary.json")
audit["query_method_records"] = sum(r["queries"] for r in audit["runs"])
assert audit["query_method_records"] == 4972
for name in ("matrix.json", "source-receipt.json", "source-manifest.json", "source-manifest.sha256", "trace-manifest.json", "artifact-manifest.json", "download-receipts.jsonl", "BENCHMARK-LICENSE-NOTICE.txt"):
    shutil.copyfile(ART / name, OUT / name)
(OUT / "independent-audit.json").write_text(json.dumps(audit,indent=2,ensure_ascii=False)+"\n")
print(json.dumps(audit,indent=2,ensure_ascii=False))
