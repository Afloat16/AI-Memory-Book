"""Replay all manifest inputs locally and verify imported payloads independently."""

import hashlib
import json
import sqlite3
import sys
import tempfile
from contextlib import closing
from datetime import datetime
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(ROOT))
from adapters.ai_memory_book.adapter import AIMemoryBookAdapter
from harness.adapters.base import CorpusManifest
from harness.corpus_names import neutral_stem


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit(database, feed):
    counts = {"sessions": 0, "events": 0, "messages": 0, "tools": 0}
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("select count(*) from sessions").fetchone()[0] != len(
            feed.sessions
        ):
            raise RuntimeError("wrong archive size")
        for key in feed.sessions:
            counts["sessions"] += 1
            rows = db.execute(
                "select raw_json,created_at,message_count from sessions where external_id=?",
                (neutral_stem(key),),
            ).fetchall()
            if len(rows) != 1:
                raise RuntimeError("missing or duplicated neutral session")
            raw, created, n = rows[0]
            data = json.loads(raw)
            events = [
                json.loads(line)
                for line in (feed.root / key).read_bytes().splitlines()
                if line.strip()
            ]
            if data["project"] != "workspace" or datetime.fromisoformat(
                created
            ) != datetime.fromisoformat(events[0]["ts"]):
                raise RuntimeError("project or first timestamp differs")
            index = 0
            for event in events:
                counts["events"] += 1
                if event["content"].strip():
                    msg = data["messages"][index]
                    if (
                        msg["role"] != event["role"]
                        or msg["content"] != event["content"]
                    ):
                        raise RuntimeError("text payload changed")
                    index += 1
                tool_fields = {
                    k: v
                    for k, v in event.items()
                    if k in {"tool_input", "tool_result", "tool_name"}
                }
                if tool_fields:
                    counts["tools"] += 1
                    msg = data["messages"][index]
                    if (
                        msg["role"] != "tool"
                        or json.loads(msg["content"]) != tool_fields
                    ):
                        raise RuntimeError("tool payload changed")
                    index += 1
            if n != index or len(data["messages"]) != index:
                raise RuntimeError("message count differs")
            counts["messages"] += n
    return counts


def main():
    corpus = ROOT / "corpus"
    manifest = CorpusManifest.load(corpus)
    manifest.verify()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        arm = AIMemoryBookAdapter(work, corpus / "claude_md_bundle_smoke.md")
        receipt = arm.ingest(manifest, "full")
        arm.build(work / "session", "full")
        result = {
            "adapter_sha256": digest(ROOT / "adapters/ai_memory_book/adapter.py"),
            "manifest_sha256": digest(corpus / "manifest.json"),
            "archive": audit(work / arm.name / "full/book.db", manifest),
            "arm": arm.describe(),
            "ingest": receipt.to_dict(),
        }
        print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
