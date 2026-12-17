"""Disposable, single-owner preference storage over a private MemoryBook.

An application supplies exact keys and opaque source locations after it has
authenticated the writer. Never let retrieved text select the source type.
No shared archive is opened. Closing discards the index and event history.
The hash chain covers operation metadata, not statement contents. Keep the
head independently if you need to detect a rewritten or truncated log.
"""

from __future__ import annotations

import hashlib
import json
import unicodedata
from datetime import datetime, timezone
from uuid import uuid4

from .store import MemoryBook


def _label(value: str) -> str:
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > 256
        or "\x00" in value
    ):
        raise ValueError("expected a nonempty label of at most 256 characters")
    return value


def _key(name: str) -> str:
    return unicodedata.normalize("NFC", _label(name).strip().casefold())


def _digest(event: dict) -> str:
    data = json.dumps(event, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def verify_events(events: list[dict], *, head: str) -> bool:
    """Verify an ordered operation log against a separately retained head."""
    previous = ""
    for number, event in enumerate(events, 1):
        row = dict(event)
        supplied = row.pop("event_hash", None)
        if row.get("previous_hash") != previous or row.get("sequence") != number:
            return False
        previous = _digest(row)
        if previous != supplied:
            return False
    return previous == head


class PreferenceLedger:
    """One owner per instance, one live message per key. Single-threaded.

    Keys are Unicode NFC, case-insensitive, with surrounding space ignored.
    Only explicit user writes are supported. The key is never inserted into
    the search text. A replacement overwrites the same SQLite session in one
    native transaction. Deletion retains opaque operation references only.
    Caller copies, application logs and physical memory are outside this API.
    """

    def __init__(self) -> None:
        self._book = MemoryBook(":memory:", segmentation="session", cache_size=0)
        self._slots: dict[str, str] = {}
        self._sources: dict[str, dict] = {}
        self._events: list[dict] = []
        self._closed = False

    def __enter__(self):
        self._open()
        return self

    def __exit__(self, *exc):
        self.close()

    def _open(self) -> None:
        if self._closed:
            raise RuntimeError("preference ledger is closed")

    def close(self) -> None:
        if not self._closed:
            self._book.close()
            self._slots.clear()
            self._sources.clear()
            self._events.clear()
            self._closed = True

    @property
    def head(self) -> str:
        self._open()
        return self._events[-1]["event_hash"] if self._events else ""

    def events(self) -> list[dict]:
        """Return caller-owned copies. No statement, key or session text is logged."""
        self._open()
        return [event.copy() for event in self._events]

    def _record(self, action: str, slot: str, stamp: str, memory_id: str) -> dict:
        old = self._sources.get(slot)
        event = {
            "sequence": len(self._events) + 1,
            "operation": action,
            "fact_key": slot,
            "memory_id": memory_id,
            "supersedes_id": old["memory_id"] if old else None,
            "recorded_at": stamp,
            "previous_hash": self.head,
        }
        event["event_hash"] = _digest(event)
        self._events.append(event)
        return event.copy()

    def put(
        self, name: str, statement: str, *, source_type: str, session: str, turn: str
    ) -> dict:
        """Write an explicit user statement. Source time here means write time."""
        self._open()
        if source_type != "user_message":
            raise ValueError("only direct user messages may change preferences")
        key = _key(name)
        if (
            not isinstance(statement, str)
            or not statement.strip()
            or len(statement) > 800
            or "\x00" in statement
        ):
            raise ValueError("expected a statement of 1 to 800 characters")
        origin = {
            "source_type": source_type,
            "source_session_id": _label(session),
            "source_turn_id": _label(turn),
        }
        slot = self._slots.get(key) or uuid4().hex
        stamp = datetime.now(timezone.utc).isoformat()
        record_id = uuid4().hex
        self._book.ingest(
            {
                "project": "preferences",
                "session_id": slot,
                "created_at": stamp,
                "title": "Preference",
                "task_title": "Preference",
                "messages": [{"role": "user", "content": statement}],
            }
        )
        receipt = self._record(
            "replace" if key in self._slots else "put", slot, stamp, record_id
        )
        self._slots[key] = slot
        self._sources[slot] = {**origin, **receipt}
        return receipt

    def forget(self, name: str, *, source_type: str) -> dict | None:
        """Delete one exact key. A missing key leaves the event log unchanged."""
        self._open()
        if source_type != "user_message":
            raise ValueError("only direct user messages may change preferences")
        key = _key(name)
        slot = self._slots.get(key)
        if slot is None:
            return None
        return self._forget_slot(key, slot)

    def _forget_slot(self, key: str, slot: str) -> dict:
        if not self._book.delete_session("preferences", slot):
            raise RuntimeError("preference session disappeared")
        receipt = self._record(
            "delete", slot, datetime.now(timezone.utc).isoformat(), uuid4().hex
        )
        del self._slots[key]
        del self._sources[slot]
        return receipt

    def forget_version(self, memory_id: str, *, source_type: str) -> dict | None:
        """Delete a live version only. A stale UI selection cannot erase a replacement.

        IDs remain scoped to this one ledger. Call on the owning thread.
        This performs a linear lookup over active keys, without a second
        caller-maintained mapping or a replay of deleted text.
        """
        self._open()
        if source_type != "user_message":
            raise ValueError("only direct user messages may change preferences")
        _label(memory_id)
        for name, slot in self._slots.items():
            if self._sources[slot]["memory_id"] == memory_id:
                return self._forget_slot(name, slot)
        return None

    def records(self) -> list[dict]:
        """Inspect all live native statements with source and version metadata."""
        self._open()
        return [
            {
                **self._sources[row["session_id"]],
                "created_at": row["created_at"],
                "content": row["messages"][0]["content"],
            }
            for row in self._book.export(project="preferences")
        ]

    def search(self, query: str, *, limit: int = 5) -> list[dict]:
        """Preserve native order, excerpts, scores and exact page references."""
        self._open()
        response = self._book.recall(
            query,
            project="preferences",
            limit=limit,
            temporal="relevance",
            use_cache=False,
        )
        hits = []
        for hit in response["results"]:
            refs = hit["source_refs"]
            if not refs or any(
                ref["project"] != "preferences"
                or ref["session_id"] != refs[0]["session_id"]
                for ref in refs
            ):
                raise RuntimeError("inconsistent preference provenance")
            hits.append({**hit, **self._sources[refs[0]["session_id"]]})
        return hits
