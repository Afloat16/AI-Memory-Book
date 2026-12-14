"""Read every original document from the actual persisted native store.

Uses read-only SQLite connections and no shadow store. Metadata doc counts
alone never satisfy this audit. Original full source text is compared in both
native sessions and the source directory; every exact content hash is retained.
"""
from __future__ import annotations
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3

from audit_common import ROOT, child, load_originals, load_plan, project, require, sha, verify_sources, write


def readonly(path):
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
    db.execute("PRAGMA query_only=ON")
    db.execute("BEGIN")
    return db


def inspect_store(documents, mapping, native_path, directory_path):
    """The pure store contract accepts tiny fixtures; entry point requires all714."""
    require(len(mapping) == len(documents), "Source mapping length differs")
    proofs = []
    before = {"native": sha(native_path), "directory": sha(directory_path)}
    with closing(readonly(native_path)) as native, closing(readonly(directory_path)) as directory:
        require(native.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == len(documents),
                "Actual native session count differs")
        require(directory.execute("SELECT COUNT(*) FROM works").fetchone()[0] == len(documents),
                "Actual original-source directory count differs")
        directory_rows = directory.execute("SELECT rowid,heading,body,scope FROM works ORDER BY rowid")
        identities = set()
        for index, (doc, entry, routed) in enumerate(zip(documents, mapping, directory_rows, strict=True)):
            expected_project, expected_session = project(str(index + 1)), f"document-{index:012d}"
            expected = {"project": expected_project, "session": expected_session, "document_id": doc.id, "user_id": str(index + 1)}
            require(entry == expected, "Actual persisted source mapping differs: " + doc.id)
            require((expected_project, expected_session) not in identities, "Duplicate native source identity")
            identities.add((expected_project, expected_session))
            row = native.execute("SELECT raw_json,message_count FROM sessions WHERE project_id=? AND external_id=?",
                                 (expected_project, expected_session)).fetchone()
            require(row is not None and row[1] == 1, "Actual native document session missing/incomplete")
            payload = json.loads(row[0])
            require(isinstance(payload.get("messages"), list) and len(payload["messages"]) == 1,
                    "Actual persisted source message count differs")
            message = payload["messages"][0]
            require(message.get("role") == "user" and message.get("content") == doc.content,
                    "Actual native source text is not the complete original")
            require(routed == (index + 1, doc.content[:4096], doc.content, project(doc.user_id)),
                    "Actual FTS source directory content/scope differs")
            proofs.append({"document_id": doc.id, "project": expected_project, "session": expected_session,
                           "content_sha256": hashlib.sha256(doc.content.encode()).hexdigest()})
        tables = {r[0] for r in native.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        counts = {name: native.execute("SELECT COUNT(*) FROM " + name).fetchone()[0]
                  for name in ("sessions", "pages", "turns", "projects") if name in tables}
    after = {"native": sha(native_path), "directory": sha(directory_path)}
    require(before == after, "Store main-file bytes changed during read-only full audit")
    return proofs, counts, after


def audit(store, plan_path, upstream, output):
    plan = load_plan(plan_path)
    provenance = verify_sources(plan, upstream)
    _, documents, _ = load_originals(plan)
    store, output = Path(store).resolve(), Path(output).resolve()
    require(not output.exists(), "New store-audit output directory required")
    mapping_path = store / "ai-memory-book-sources.json"
    native, directory = store / "ai-memory-book.sqlite3", store / "document-directory.sqlite3"
    mapping = json.loads(mapping_path.read_text())
    proofs, counts, hashes = inspect_store(documents, mapping, native, directory)
    require(counts.get("pages", 0) >= 714 and counts.get("turns", 0) >= 714,
            "Actual native indexed pages/turns missing for complete documents")
    encoded = "".join(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n" for row in proofs).encode()
    historical = child(ROOT, plan["document_receipts"]).read_bytes()
    require(encoded == historical, "Complete native source receipts differ from the frozen originals")
    sidecars = {p.name: {"bytes": p.stat().st_size, "sha256": sha(p)}
                for stem in (native, directory) for suffix in ("-wal", "-shm")
                if (p := Path(str(stem) + suffix)).is_file()}
    result = {"status": "PASS_COMPLETE_ACTUAL_NATIVE_STORE", "documents": 714,
              "native_sessions_equal_originals": True, "directory_equals_originals": True,
              "full_original_content_verified": True, "source_mapping_sha256": sha(mapping_path),
              "document_content_receipt_sha256": hashlib.sha256(encoded).hexdigest(),
              "native_sqlite_sha256": hashes["native"], "directory_sqlite_sha256": hashes["directory"],
              "native_sqlite_bytes": native.stat().st_size, "directory_sqlite_bytes": directory.stat().st_size,
              "actual_table_counts": counts, "sidecars": sidecars, "plan_sha256": sha(plan_path),
              "source_provenance": provenance,
              "scope": "All714 actual native raw sessions and actual directory full text read and compared to originals. Read-only SQLite; no new store, ingestion, retrieval, or shadow copy."}
    output.mkdir(parents=True)
    (output / "full-store-content-receipts.jsonl").write_bytes(encoded)
    write(output / "full-store-audit.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(audit(args.store, args.plan, args.upstream, args.output), indent=2))
