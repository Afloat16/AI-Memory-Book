"""Ephemeral, per-sample lexical SDK integration."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from typing import ClassVar

from amb.base import Memory
from amb.contracts import MemoryHit, Session

from memory_book import MemoryBook


def _key(value: str) -> str:
    return sha256(value.encode("utf-8")).hexdigest()


class BookMemory(Memory):
    """Store one native session per input session with private provenance."""

    name: ClassVar[str] = "ai-memory-book"
    description: ClassVar[str] = "AI-Memory-Book local SQLite lexical recall"
    sdk_dist: ClassVar[str | None] = "ai-memory-book"

    def __init__(self, **params: object) -> None:
        super().__init__(**params)
        if params:
            raise ValueError("This adapter accepts no model or parameter overrides")
        self._worker: ThreadPoolExecutor | None = None
        self._sources: dict[tuple[str, str], tuple[str, list[str]]] = {}

    def setup(self) -> None:
        """Own the SQLite connection on one worker across agent thread hops."""
        self.teardown()
        executor = ThreadPoolExecutor(max_workers=1)
        try:
            self._book = executor.submit(MemoryBook, ":memory:").result()
        except BaseException:
            executor.shutdown()
            raise
        self._worker = executor

    @property
    def _executor(self) -> ThreadPoolExecutor:
        if self._worker is None:
            raise RuntimeError("Call setup() before using BookMemory")
        return self._worker

    def ingest_session(self, conversation_id: str, session: Session) -> None:
        """Archive dated speaker lines through the provider's ordinary ingestion."""
        self._executor.submit(self._ingest, conversation_id, session).result()

    def _ingest(self, conversation_id: str, session: Session) -> None:
        if not session.turns:
            return
        project, sid = _key(conversation_id), _key(session.session_id)
        stamp = session.time()
        payload = {
            "project": project,
            "session_id": sid,
            "title": "Conversation",
            "task_title": "Conversation",
            "messages": [
                {"role": "user", "content": session.dated(turn)}
                for turn in session.turns
            ],
        }
        if stamp:
            payload["created_at"] = stamp.isoformat()
        self._book.ingest(payload)
        self._sources[project, sid] = (
            session.session_id,
            [turn.turn_id for turn in session.turns],
        )

    def search(self, conversation_id: str, query: str, k: int = 10) -> list[MemoryHit]:
        """Recall native excerpts and attach the clipped source references."""
        return self._executor.submit(
            self._search, _key(conversation_id), query, k
        ).result()

    def _search(self, project: str, query: str, k: int) -> list[MemoryHit]:
        if k <= 0 or not query.strip():
            return []
        result = self._book.recall(query, project=project, limit=min(k, 50))
        hits = []
        for item in result["results"]:
            turns: dict[str, None] = {}
            sessions: dict[str, None] = {}
            for ref in item["source_refs"]:
                session_id, ids = self._sources[project, ref["session_id"]]
                sessions[session_id] = None
                for index in ref["message_indices"]:
                    turns[ids[index]] = None
            hits.append(
                MemoryHit(
                    content=item["text"],
                    score=item["score"],
                    session_ids=list(sessions),
                    turn_ids=list(turns),
                )
            )
        return hits

    def stats(self) -> dict:
        """Count stored turns and sessions after ingestion."""
        return {
            "stored_turns": sum(len(ids) for _, ids in self._sources.values()),
            "stored_sessions": len(self._sources),
        }

    def teardown(self) -> None:
        """Close on the owning thread and discard private source mappings."""
        if self._worker is not None:
            try:
                self._worker.submit(self._book.close).result()
            finally:
                self._worker.shutdown()
                self._worker = None
                self._sources.clear()
