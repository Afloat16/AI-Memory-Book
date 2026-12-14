"""Tiny adversarial audit fixtures; no benchmark data, model, or full store."""
from __future__ import annotations
import argparse
from copy import deepcopy
import io
import json
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace
import zipfile

from audit_common import project, require, write
from audit_official import validate_slices
from audit_store import inspect_store
from host import checked_archive_members


def fixture(directory):
    documents = [SimpleNamespace(id="first", content="Alpha βeta original source.", user_id=None),
                 SimpleNamespace(id="second", content="Second complete original source.", user_id=None)]
    native, directory_db = directory / "native.sqlite3", directory / "directory.sqlite3"
    mapping = []
    with sqlite3.connect(native) as db:
        db.execute("CREATE TABLE sessions(project_id TEXT,external_id TEXT,raw_json TEXT,message_count INTEGER)")
        for i, doc in enumerate(documents):
            p, s = project(str(i + 1)), f"document-{i:012d}"
            db.execute("INSERT INTO sessions VALUES(?,?,?,?)",
                       (p, s, json.dumps({"messages": [{"role": "user", "content": doc.content}]}), 1))
            mapping.append({"project": p, "session": s, "document_id": doc.id, "user_id": str(i + 1)})
    with sqlite3.connect(directory_db) as db:
        db.execute("CREATE VIRTUAL TABLE works USING fts5(heading,body,scope UNINDEXED,tokenize='unicode61')")
        db.executemany("INSERT INTO works(rowid,heading,body,scope) VALUES(?,?,?,?)",
                       [(i, doc.content[:4096], doc.content, project(doc.user_id)) for i, doc in enumerate(documents, 1)])
    return documents, mapping, native, directory_db


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    outcomes = []
    def rejects(name, action):
        try:
            action()
        except ValueError:
            outcomes.append(name)
        else:
            raise RuntimeError("Mutation was incorrectly accepted: " + name)
    with tempfile.TemporaryDirectory(prefix="round7-audit-contracts-") as temporary:
        root = Path(temporary)
        def new(name):
            path = root / name
            path.mkdir()
            return fixture(path)
        docs, mapping, native, directory_db = new("valid")
        proofs, counts, _ = inspect_store(docs, mapping, native, directory_db)
        require(len(proofs) == 2 and counts["sessions"] == 2, "Valid actual-content fixture rejected")
        outcomes.append("valid_actual_full_native_content_and_directory")
        for name, sql in (
            ("native_wrong_full_text", "UPDATE sessions SET raw_json='{\"messages\":[{\"role\":\"user\",\"content\":\"truncated\"}]}' WHERE rowid=1"),
            ("native_extra_session", "INSERT INTO sessions SELECT project_id,external_id,raw_json,message_count FROM sessions WHERE rowid=1"),
            ("native_message_count", "UPDATE sessions SET message_count=2 WHERE rowid=1"),
        ):
            d, m, n, directory = new(name)
            with sqlite3.connect(n) as db:
                db.execute(sql)
            rejects(name, lambda d=d, m=m, n=n, directory=directory: inspect_store(d, m, n, directory))
        for name, sql in (
            ("directory_wrong_source", "UPDATE works SET body='changed original' WHERE rowid=1"),
            ("directory_cross_scope", "UPDATE works SET scope='other user' WHERE rowid=1"),
            ("directory_missing_document", "DELETE FROM works WHERE rowid=1"),
        ):
            d, m, n, directory = new(name)
            with sqlite3.connect(directory) as db:
                db.execute(sql)
            rejects(name, lambda d=d, m=m, n=n, directory=directory: inspect_store(d, m, n, directory))
        changed_mapping = deepcopy(mapping)
        changed_mapping[0]["session"] = mapping[1]["session"]
        rejects("source_mapping_wrong_session", lambda: inspect_store(docs, changed_mapping, native, directory_db))
        doc = docs[0]
        selected = [{"document_id": doc.id, "spans": [[0, 5]]}, {"document_id": doc.id, "spans": [[6, 10]]}]
        bodies = [{"id": doc.id, "content": doc.content[a:b], "source_ids": [doc.id], "user_id": None}
                  for a, b in ((0, 5), (6, 10))]
        validate_slices(doc, selected, bodies, [(0, 5), (6, 10)], None)
        outcomes.append("valid_original_unicode_character_slices")
        wrong = deepcopy(bodies)
        wrong[0]["content"] = "forged"
        rejects("response_text_not_original_slice", lambda: validate_slices(doc, selected, wrong, [(0, 5), (6, 10)], None))
        booleans = deepcopy(selected)
        booleans[0]["spans"] = [[False, 5]]
        rejects("boolean_coordinate_rejected", lambda: validate_slices(doc, booleans, bodies, [(0, 5), (6, 10)], None))
        overlap = [{"document_id": doc.id, "spans": [[0, 5]]}, {"document_id": doc.id, "spans": [[4, 8]]}]
        overlap_bodies = [{"id": doc.id, "content": doc.content[a:b], "source_ids": [doc.id], "user_id": None}
                          for a, b in ((0, 5), (4, 8))]
        rejects("overlapping_actual_slices_rejected", lambda: validate_slices(doc, overlap, overlap_bodies, [(0, 5), (4, 8)], None))
        wrong_scope = deepcopy(bodies)
        wrong_scope[0]["user_id"] = "different"
        rejects("response_cross_scope_rejected", lambda: validate_slices(doc, selected, wrong_scope, [(0, 5), (6, 10)], None))
        rejects("missing_actual_returned_slice", lambda: validate_slices(doc, selected, bodies[:1], [(0, 5), (6, 10)], None))
        with zipfile.ZipFile(io.BytesIO(), "w") as bundle:
            bundle.writestr("/", b"")
            bundle.writestr("corpus/example.txt", b"original source")
            members, skipped = checked_archive_members(bundle, root / "safe-extract")
            require([m.filename for m in members] == ["corpus/example.txt"] and skipped == ["/"],
                    "Known empty original ZIP root marker handling differs")
        outcomes.append("known_empty_zip_root_marker_is_not_source_content")
        with zipfile.ZipFile(io.BytesIO(), "w") as bundle:
            bundle.writestr("../../outside.txt", b"invalid")
            rejects("other_zip_path_escape_rejected", lambda: checked_archive_members(bundle, root / "safe-extract"))
    report = {"passed": len(outcomes), "contracts": outcomes, "benchmark_data_loaded": False,
              "model_inference_calls": 0, "official_cli_invocations": 0,
              "scope": "Tiny two-document synthetic SQLite and response fixtures; does not claim actual full native ingestion.",
              "works_with_python_optimization": True}
    if args.report:
        write(args.report, report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
