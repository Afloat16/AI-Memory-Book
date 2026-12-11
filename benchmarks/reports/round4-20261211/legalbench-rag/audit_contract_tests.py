"""Exercise the source auditor under Python optimization using copied receipts.

The positive control replays an actual completed run. Negative cases alter only
private temporary copies; neither original evidence nor retrieval code changes.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import audit_official


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipts", type=Path)
    parser.add_argument("result", type=Path)
    parser.add_argument("--work-dir", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--variant", choices=("v2", "v3"), default="v2")
    parser.add_argument("--spec", type=Path)
    args = parser.parse_args()
    script = Path(__file__).with_name("audit_official.py").resolve()
    args.work_dir.mkdir(parents=True, exist_ok=True)
    if args.report.exists():
        raise FileExistsError(args.report)
    spec = audit_official.source_spec(args.variant, args.spec).resolve()
    pins = audit_official.read_json(spec)
    originals = [args.receipts, args.result, script, spec,
                 spec.parent / pins["variant"]["freeze"], spec.parent / pins["variant"]["reference"]]
    before = {str(p.resolve()): sha(p) for p in originals}
    result = audit_official.read_json(args.result)
    lines = args.receipts.read_text(encoding="utf8").splitlines(keepends=True)
    if len(lines) != 776:
        raise ValueError("Expected the completed original 776-row receipt stream")
    first = json.loads(lines[0])
    if not first["documents"] or not first["provider_raw"]["selected_source_spans"]:
        raise ValueError("Fixture requires a populated first retrieval")
    env = dict(os.environ, PYTHONOPTIMIZE="2", PYTHONDONTWRITEBYTECODE="1")
    cases = []

    def execute(name, receipt, scored, expected=None):
        completed = subprocess.run(
            [sys.executable, "-OO", str(script), str(receipt), str(scored), "--spec", str(spec)],
            text=True, capture_output=True, env=env, timeout=120)
        passed = (completed.returncode == 0 if expected is None else
                  completed.returncode != 0 and expected in completed.stderr)
        record = {"name": name, "passed": passed, "returncode": completed.returncode,
                  "pythonOptimize": 2, "expectedError": expected}
        if expected is None and completed.returncode == 0:
            record["audit"] = json.loads(completed.stdout)
        elif completed.stderr:
            record["lastError"] = completed.stderr.strip().splitlines()[-1]
        cases.append(record)
        if not passed:
            raise RuntimeError(f"Unexpected audit outcome: {name}: {completed.stderr[-2000:]}")

    execute("complete_official_receipts", args.receipts, args.result)
    result_cases = [
        ("headline_metric", lambda obj: obj.update(score_type="accuracy"), "Wrong headline metric"),
        ("scored_query", lambda obj: obj["results"][0].update(query="changed query"), "Scored query or gold answers changed"),
        ("scored_gold", lambda obj: obj["results"][0].update(gold_answers=["changed gold"]), "Scored query or gold answers changed"),
        ("answer_rendering", lambda obj: obj["results"][0].update(answer="changed answer"), "Retrieval answer rendering differs"),
        ("score_value", lambda obj: obj["results"][0].update(score=-1), "Official score differs"),
        ("rendered_context", lambda obj: obj["results"][0].update(context="changed context"), "Rendered response differs"),
    ]
    for name, mutate, error in result_cases:
        with tempfile.TemporaryDirectory(prefix="legal-audit-", dir=args.work_dir) as directory:
            copy = deepcopy(result)
            mutate(copy)
            path = Path(directory) / "result.json"
            path.write_text(json.dumps(copy))
            execute(name, args.receipts, path, error)
    receipt_cases = [
        ("caller_scope", lambda obj: obj.update(user_id="foreign-user"), "Request identity changed"),
        ("requested_limit", lambda obj: obj.update(k=6), "Budget request changed"),
        ("source_text", lambda obj: obj["documents"][0].update(content="fabricated source"), "Returned content is not an exact source slice"),
        ("span_type", lambda obj: obj["provider_raw"]["selected_source_spans"][0]["spans"][0].__setitem__(0, True), "Source coordinates must be integer pairs"),
    ]
    for name, mutate, error in receipt_cases:
        with tempfile.TemporaryDirectory(prefix="legal-audit-", dir=args.work_dir) as directory:
            copy = deepcopy(first)
            mutate(copy)
            path = Path(directory) / "receipts.jsonl"
            path.write_text(json.dumps(copy) + "\n" + "".join(lines[1:]), encoding="utf8")
            execute(name, path, args.result, error)
    with tempfile.TemporaryDirectory(prefix="legal-audit-", dir=args.work_dir) as directory:
        path = Path(directory) / "incomplete.jsonl"
        path.write_text(lines[0], encoding="utf8")
        execute("missing_receipts", path, args.result, "Missing receipt")
    after = {str(p.resolve()): sha(p) for p in originals}
    if before != after:
        raise RuntimeError("Audit tests changed original evidence")
    report = {"scope": "One complete receipt/scorer replay and temporary-copy rejection checks; no new retrieval or model inference.",
              "testsRun": len(cases), "passed": all(case["passed"] for case in cases),
              "originalEvidenceUnchanged": True, "sourceSha256": before,
              "testSourceSha256": sha(Path(__file__)), "cases": cases}
    with args.report.open("x") as target:
        json.dump(report, target, indent=2)
        target.write("\n")
    print(json.dumps({"testsRun": len(cases), "passed": report["passed"]}))


if __name__ == "__main__":
    main()
