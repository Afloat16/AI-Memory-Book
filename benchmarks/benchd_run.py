"""Run and audit Bench'd's built-in deterministic note benchmarks locally."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from benchd_harness.adapters.base import BaseAdapter
from benchd_harness.benchmarks import get_benchmark
from benchd_harness.runner import BenchmarkRunner
from benchd_harness.scoring.deterministic import score_response
from benchd_harness.signing.local import LocalSigner, verify_signature
from benchd_harness.verify import verify_json
from memory_book._text_backend import BACKEND_NAME

from .benchd_adapter import NoteMemory


BENCHMARKS = ("knowledge-retrieval-v1", "knowledge-scale-v1", "reliability-v1")


class BookAdapter(NoteMemory, BaseAdapter):
    """Upstream protocol with no adapter access to evaluation data."""


def audit(path, slug):
    """Check signed traces against a separate load and unchanged scorer."""
    data = json.loads(path.read_text(encoding="utf8"))
    m = data["manifest"]
    encoded = json.dumps(m, sort_keys=True, separators=(",", ":")).encode()
    if not verify_signature(data) or hashlib.sha256(encoded).hexdigest() != data["manifest_hash"]:
        raise ValueError("invalid CLI signature or manifest hash")
    if (m["system"]["name"] != BookAdapter.name or m["system"]["version"] != BookAdapter.version
            or m["benchmark"]["slug"] != slug or m["judge"] is not None):
        raise ValueError("unexpected system, adapter version, benchmark or judge")
    items = get_benchmark(slug).load_items()
    passed = 0
    failures = []
    traps = {}
    for item, row in zip(items, m["traces"], strict=True):
        raw = row["raw_recall"]
        check = score_response(raw, item.expected_answer, item.scoring_method, item.max_score)
        if (row["question_id"] != item.question_id or row["query"] != item.recall_query
                or row["ingest_history"] != item.ingest_history
                or row["expected_answer"] != str(item.expected_answer)
                or row["dimension"] != item.dimension or row["status"] != "scored"
                or row["generated_answer"] or row["response"] != raw
                or raw.startswith("[ADAPTER ERROR]")
                or row["scoring_method"] != item.scoring_method
                or row["score"] != check.score or row["max_score"] != check.max_score
                or row["scored_correct"] != check.scored_correct):
            raise ValueError(f"trace mismatch for {item.question_id}")
        if check.scored_correct:
            passed += 1
        else:
            failures.append(item.question_id)
        flagged = [word for word in (item.metadata or {}).get("trap_keywords", [])
                   if word.lower() in raw.lower()]
        if flagged:
            traps[item.question_id] = flagged
    if m["summary"] != dict(total_questions=len(items), scored_questions=len(items),
                            passed=passed, failed=len(failures), pending_questions=0):
        raise ValueError("incorrect totals")
    return {
        "run_id": m["run_id"], "file_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "summary": m["summary"], "failures": failures, "trap_substrings": traps,
        "scores": m["scores"], "signature_cli": True,
        "signature_verify_json": verify_json(data).valid,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--audit-only", action="store_true")
    parser.add_argument("--key", type=Path, help="optional existing private signing key")
    args = parser.parse_args()
    if not args.audit_only:
        args.directory.mkdir(parents=True, exist_ok=False)
        if args.key and not args.key.is_file():
            parser.error("key file missing")
        signer = LocalSigner(args.key)
        for slug in BENCHMARKS:
            BenchmarkRunner(BookAdapter(), get_benchmark(slug), signer=signer,
                            output_dir=args.directory / slug, use_llm_judge=False).run()
    audits = {}
    for slug in BENCHMARKS:
        path, = (args.directory / slug).glob("*/manifest.signed.json")
        audits[slug] = audit(path, slug)
    if args.audit_only:
        recorded = json.loads((args.directory / "audit.json").read_text(encoding="utf8"))
        if recorded["audits"] != audits:
            raise ValueError("stored audit does not match")
        print("All three file hashes, signatures, item sets and scores verified via CLI policy.")
    else:
        record = dict(backend=BACKEND_NAME, audits=audits)
        (args.directory / "audit.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
