"""Separate transport for a frozen, opt-in precision-retrieval experiment.

The published native provider remains unchanged. This service reuses its input
validation, source ingestion, isolation, and opaque-ID mapping. Only recall is
selected explicitly. No benchmark cases, expected IDs, or answers are loaded.
"""

from __future__ import annotations

import argparse
from contextlib import asynccontextmanager
from typing import Any

from memory_book import MemoryBook
from benchmarks.precisionmem_service import (
    PrecisionMemStore, _identity, _object, _text,
)


class SelectivePrecisionMemStore(PrecisionMemStore):
    """Use the library's optional precision policy, without wrapper reranking."""

    def search(self, payload: Any) -> dict:
        from memory_book.precision_recall import recall

        request = _object(payload, {"query", "user_id"},
                          {"query", "user_id", "limit", "scope"})
        query = _text(request["query"], "query", maximum=8000, allow_empty=True)
        user = _text(request["user_id"], "user_id")
        limit = request.get("limit", 20)
        if type(limit) is not int or not 0 <= limit <= 50:
            raise ValueError("limit must be an integer between 0 and 50")
        scope = _text(request["scope"], "scope") if "scope" in request else None
        project = _identity("pmb_user_", user)
        with self._lock:
            self._check_open()
            chapter = self._chapters.get((project, scope)) if "scope" in request else None
            if limit == 0 or ("scope" in request and chapter is None):
                return {"results": []}
            with MemoryBook(self.path) as book:
                selected = recall(book, query, project=project, chapter=chapter,
                                  limit=limit)
            results = []
            seen = set()
            for hit in selected["results"]:
                refs = hit["source_refs"]
                sessions = {ref["session_id"] for ref in refs}
                if (not refs or len(sessions) != 1
                        or any(ref["project"] != project for ref in refs)):
                    raise RuntimeError("retrieval result has inconsistent source identity")
                source = (project, next(iter(sessions)))
                if source not in self._session_beliefs:
                    raise RuntimeError("retrieval result has no external ID mapping")
                belief = self._session_beliefs[source]
                if belief in seen:
                    continue
                seen.add(belief)
                results.append({"id": belief, "memory": hit["text"],
                                "score": hit["score"]})
            return {"results": results}


def create_app(strategy: str):
    from fastapi import FastAPI, HTTPException

    if strategy not in {"native", "precision"}:
        raise ValueError("unsupported retrieval strategy")
    store = (PrecisionMemStore() if strategy == "native"
             else SelectivePrecisionMemStore())

    @asynccontextmanager
    async def lifespan(app):
        try:
            yield
        finally:
            store.close()

    app = FastAPI(title="AI-Memory-Book frozen retrieval experiment", lifespan=lifespan)
    app.state.memory = store

    @app.get("/health")
    def health():
        return {"ok": True, "strategy": strategy}

    @app.post("/add")
    def add(payload: dict[str, Any]):
        try:
            return store.add(payload)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/search")
    def search(payload: dict[str, Any]):
        try:
            return store.search(payload)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.delete("/reset")
    def reset():
        return store.reset()

    return app


def main() -> None:
    import uvicorn

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strategy", choices=("native", "precision"), required=True)
    args = parser.parse_args()
    uvicorn.run(create_app(args.strategy), host="127.0.0.1", port=8080, workers=1)


if __name__ == "__main__":
    main()
