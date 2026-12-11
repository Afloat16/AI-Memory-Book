"""Offline tamper controls on disposable copies of actual completed receipts.

Never edits frozen sources, source data, model files, or archived evidence.
Run with -O as well: all checks use explicit exceptions/unittest methods.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def mutate_raw(directory, mutation, *, rehash=True):
    file = directory / "retrieval.jsonl"
    rows = [json.loads(line) for line in file.read_text().splitlines()]
    mutation(rows)
    file.write_text("".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows))
    if rehash:
        completion = json.loads((directory / "completion.json").read_text())
        completion["rawSha256"] = digest(file)
        write_json(directory / "completion.json", completion)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--variant", choices=("native", "hybrid"), required=True)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    original = HERE if args.variant == "native" else HERE / "hybrid-transfer"
    freeze = json.loads((original / "freeze.json").read_text())
    summary = json.loads((original / "summary.json").read_text())
    trial_count = 3 if args.variant == "native" else summary["completedTrials"]
    before = {str(path): digest(path) for path in original.rglob("*") if path.is_file()
              and not (args.variant == "native" and HERE / "hybrid-transfer" in path.parents)}
    protected_cache = {name: digest(args.cache / name) for name in ("source-only.json", "evaluation-only.json", "source-manifest.json")}
    checks = []
    with tempfile.TemporaryDirectory(prefix="convomem-offline-guards-", dir=str(ROOT.parent)) as temporary:
        temporary = Path(temporary)

        def fixture(name):
            root = temporary / name
            report = root / original.relative_to(ROOT)
            paths = {ROOT / rel for rel in freeze["sourceHashes"]}
            paths.update(ROOT / rel for rel in freeze.get("referenceFiles", {}))
            paths.update(path for path in original.iterdir() if path.is_file())
            for trial in range(1, trial_count + 1):
                paths.update(path for path in (original / f"trial-{trial}").iterdir() if path.is_file())
            for source in paths:
                target = root / source.relative_to(ROOT)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
            return root, report

        def run(name, mutation=None, expected=None):
            root, report = fixture(name)
            if mutation:
                mutation(root, report)
            script = report / ("score_runs.mjs" if args.variant == "native" else "audit_and_score.mjs")
            last = str(report) if args.variant == "native" else "summary"
            tick = time.perf_counter()
            result = subprocess.run(["node", str(script), str(args.cache), last], capture_output=True, text=True)
            if expected is None:
                require(result.returncode == 0, f"Positive control failed: {result.stderr}")
            else:
                require(result.returncode != 0 and expected in result.stderr,
                        f"Tamper was not rejected for its expected reason: {name}: {result.stderr}")
            checks.append({"name": name, "status": "pass", "expectedRejection": expected,
                           "exitCode": result.returncode, "seconds": time.perf_counter() - tick})

        run("actual_complete_positive_control")
        run("corrupt_raw_receipt", lambda root, report: mutate_raw(report / "trial-1", lambda rows: rows[0].update(sourceAudit=False), rehash=False),
            "Raw retrieval receipt hash changed" if args.variant == "native" else "Raw receipt hash changed")
        run("incomplete_trial_with_rehashed_receipt", lambda root, report: mutate_raw(report / "trial-1", lambda rows: rows.pop()),
            "Partial trial" if args.variant == "native" else "Partial trials")

        def duplicate(rows):
            row = next(row for row in rows if len(row["coordinates"]) >= 2)
            row["coordinates"][1] = row["coordinates"][0]

        run("duplicate_source_coordinate", lambda root, report: mutate_raw(report / "trial-1", duplicate), "Duplicate/cross-scope")

        def escaped(rows):
            row = next(row for row in rows if row["coordinates"])
            row["coordinates"][0] = [999, 0]

        run("cross_scope_coordinate", lambda root, report: mutate_raw(report / "trial-1", escaped), "Duplicate/cross-scope")
        run("source_audit_false", lambda root, report: mutate_raw(report / "trial-1", lambda rows: rows[0].update(sourceAudit=False)),
            "Source audit/cap mismatch" if args.variant == "native" else "Source audit or cap invalid")
        run("forged_effective_cap", lambda root, report: mutate_raw(report / "trial-1", lambda rows: rows[0].update(effectiveCap=999)),
            "Source audit/cap mismatch" if args.variant == "native" else "Source audit or cap invalid")
        run("wrong_indexed_source_count", lambda root, report: mutate_raw(report / "trial-1", lambda rows: rows[0].update(indexedMessages=999)),
            "Source count/order mismatch" if args.variant == "native" else "Original/semantic source count")
        run("query_order_changed", lambda root, report: mutate_raw(report / "trial-1", lambda rows: rows[0].update(index=999)),
            "Source count/order mismatch" if args.variant == "native" else "Original/semantic source count")

        def changed_source(root, report):
            source = root / "benchmarks/dialogue_retrieval.py"
            source.write_bytes(source.read_bytes() + b"\n# disposable tamper fixture\n")

        run("frozen_algorithm_source_changed", changed_source, "Frozen source changed")

        if trial_count == 3:
            def duplicate_execution(root, report):
                first = json.loads((report / "trial-1/completion.json").read_text())
                for name in ("started.json", "completion.json"):
                    file = report / "trial-2" / name
                    data = json.loads(file.read_text())
                    data["executionId"] = first["executionId"]
                    write_json(file, data)
                # Hybrid auditor writes a new deterministic trial audit before
                # the final repetition check; remove copied derived outputs only.
                if args.variant == "hybrid":
                    for name in ("audit.json", "scored.json.gz"):
                        (report / "trial-2" / name).unlink()
            run("copied_execution_identity", duplicate_execution,
                "fresh execution" if args.variant == "native" else "fresh trial")
    require(all(Path(path).is_file() and digest(Path(path)) == expected for path, expected in before.items()), "Archived experiment changed during offline tests")
    require(all(digest(args.cache / name) == expected for name, expected in protected_cache.items()), "Protected source/evaluator data changed")
    report = {"variant": args.variant, "status": "pass", "tests": len(checks), "checks": checks,
              "originalEvidenceUnchanged": True, "sourceDataUnchanged": True,
              "freezeSha256": digest(original / "freeze.json"), "testSourceSha256": digest(Path(__file__)),
              "note": "Only disposable copies were tampered. No model loading or inference occurred."}
    with args.report.open("x") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    print(json.dumps({"variant": args.variant, "tests": len(checks), "status": "pass"}))


if __name__ == "__main__":
    main()
