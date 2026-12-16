"""Local experiments only. Both use the same single-writer, in-memory store.

Both Python doors show original source dates when supplied at ingest and
otherwise label excerpts undated. The optional prune door can omit conflicting
or unique undated evidence on lexical overlap. Do not use for submissions.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from uuid import uuid4

from adebench.ai_memory_book import DEFAULT_PROJECT, AiMemoryBookAdapter
from adebench.config import CFG
from examples.ai_memory_book_import import payloads
from source_notes import SourceNotes


class Local(AiMemoryBookAdapter):
    def __init__(self):
        self.project = DEFAULT_PROJECT
        self.door = os.environ["SOURCE_NOTES_DOOR"]
        self.provider = SourceNotes(self.project, prune=self.door == "dates-prune")
        self.book = self.provider.book
        self._traces = []
        world = json.loads(Path(os.environ["SOURCE_NOTES_WORLD"]).read_bytes())
        for p in payloads(world, self.project):
            self.provider.ingest(p)
        self.expected = self.book.export(project=self.project)

    def doors(self):
        return [self.door]

    def _answer(self, query, door):
        if door != self.door or door != CFG.door:
            raise ValueError("unexpected experimental door")
        start = time.perf_counter()
        out = self.provider.project_notes(query)
        semantic = []
        episodic = []
        for sid, body in out["results"]:
            data = self.book.get_session(self.project, sid)
            if any(m["role"] == "assistant" for m in data["messages"]):
                episodic.append(
                    {
                        "input_summary": body,
                        "output_summary": "",
                        "created_at": data["created_at"],
                    }
                )
            else:
                semantic.append({"source": "source-notes:lexical", "content": body})
        elapsed = (time.perf_counter() - start) * 1000
        self._traces.append(
            {"door": door, "ms": elapsed, "chars": len(out["context"]), "http": 200}
        )
        return {
            "summary": out["context"],
            "cards": [],
            "semantic": semantic,
            "episodic": episodic,
            "_ms": elapsed,
        }

    def _write(self, messages, written_at=None):
        sid = uuid4().hex
        self.provider.ingest(
            {
                "project": self.project,
                "session_id": sid,
                "messages": messages,
                "title": "Memory",
                "task_title": "Memory",
                "created_at": written_at,
            }
        )
        return sid

    def forget_memory(self, memory_id):
        return self.provider.forget(memory_id)

    def health_report(self):
        if self.book.export(project=self.project) != self.expected:
            raise RuntimeError("source changed")
        return (
            {
                "provider": "SourceNotes experimental Python API",
                "door": self.door,
                "snapshot": True,
                "prune_undated": self.provider.prune,
                "source_sessions": len(self.expected),
                "model_calls": 0,
                "verified_cleanup": True,
                "limit": 5,
                "budget_chars": 2400,
            },
            [
                "Local development only. In-memory single-writer prototype.",
                "Only explicitly supplied source dates displayed. Event times can differ.",
                "Lexical pruning can suppress undated conflicts and unique evidence.",
            ],
        )
