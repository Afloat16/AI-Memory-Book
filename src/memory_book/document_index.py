"""Opt-in whole-document search over one caller-authorized in-memory snapshot.

Use a separate instance per permission scope. Dates are explicit record dates.
The ranker does not infer event times, decide which fact is true, or apply
authorization filters. Rebuild after changing or deleting a source.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from datetime import date
from itertools import islice
from operator import itemgetter

from .text import index_text, query_terms, terms

_MONTHS = "january february march april may june july august september october november december"
_MONTH = {
    key: n for n, word in enumerate(_MONTHS.split(), 1) for key in (word, word[:3])
}
_PROPER = re.compile(r"(?<!^)\b[A-Z][A-Za-z]{2,}\b")
_YEAR = re.compile(r"(?<!\w)((?:19|20)\d\d)(?=\b|年)")
_CJK_MONTH = re.compile(r"(?<!\d)(1[0-2]|0?[1-9])月")
_RANGE = re.compile(
    r"\b(?:before|after|until|since|between|during the last)\b|之前|之后|以前|以后",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Document:
    """Content is retained verbatim. Neither the key nor date enters the FTS body."""

    key: str
    text: str
    recorded_on: date | None = None


@dataclass(frozen=True)
class DocumentHit:
    document: Document
    score: float
    lexical_rank: int
    coverage: float
    name_coverage: float
    date_bonus: float


def _calendar(query):
    years = set(_YEAR.findall(query))
    if len(years) != 1 or _RANGE.search(query):
        return None, None
    # Ignore lowercase modal "may" unless followed by a year or a day.
    words = re.findall(r"[a-z]+", query.casefold())
    months = {_MONTH[w] for w in words if w in _MONTH and w != "may"}
    if re.search(r"\bMay\b|\bmay\s+\d", query):
        months.add(5)
    months.update(map(int, _CJK_MONTH.findall(query)))
    if len(months) > 1:
        return None, None
    return int(years.pop()), next(iter(months), None)


def _bonus(day, year, month):
    if day is None or day.year != year:
        return 0.0
    if month is None:
        return 1 / 6
    return 0.5 if day.month == month else 0.0


class DocumentIndex:
    """One immutable snapshot, supporting repeated queries on a single thread.

    Literal and Porter BM25 search each shortlist at least 200 rows, capped
    by corpus size. Reranking favors matching distinct terms, possible names
    and a single unambiguous requested calendar period. All signals are soft.
    Scores are ordering utilities, not probabilities.
    """

    def __init__(self, documents):
        self._db = sqlite3.connect(":memory:")
        self._documents = []
        self._words = []
        # Keep one copy of each coverage token per snapshot. A process-wide
        # intern table could outlive this authorization scope.
        self._known = {}
        self._closed = False
        try:
            self._db.execute("PRAGMA temp_store=MEMORY")
            # BM25 needs positions and column sizes, but only rowid and rank
            # are read from FTS. Both indexes can omit the stored bodies.
            self._db.execute(
                "CREATE VIRTUAL TABLE literal USING fts5(body, content='', tokenize='unicode61')"
            )
            self._db.execute(
                "CREATE VIRTUAL TABLE stem USING fts5(body, content='', tokenize='porter unicode61')"
            )
            keys = set()
            canonical = self._known.setdefault
            pending = []
            pending_chars = 0

            def flush():
                for table in ("literal", "stem"):
                    self._db.executemany(
                        f"INSERT INTO {table}(rowid,body) VALUES (?,?)", pending
                    )
                pending.clear()

            with self._db:
                for n, doc in enumerate(documents):
                    if not isinstance(doc, Document):
                        raise TypeError("expected Document instances")
                    if (
                        not isinstance(doc.key, str)
                        or not doc.key.strip()
                        or doc.key in keys
                    ):
                        raise ValueError(
                            "document keys must be nonempty, distinct strings"
                        )
                    if (
                        not isinstance(doc.text, str)
                        or not doc.text.strip()
                        or "\x00" in doc.text
                    ):
                        raise ValueError(
                            "document must contain searchable text without NUL"
                        )
                    if (
                        doc.recorded_on is not None
                        and type(doc.recorded_on) is not date
                    ):
                        raise TypeError("use datetime.date for the record date")
                    keys.add(doc.key)
                    self._documents.append(doc)
                    words = terms(doc.text, query=True)
                    # setdefault(w, w) returns the first copy encountered.
                    self._words.append(dict.fromkeys(map(canonical, words, words)).keys())
                    body = index_text(doc.text)
                    pending.append((n, body))
                    pending_chars += len(body)
                    if len(pending) >= 64 or pending_chars >= 65536:
                        flush()
                        pending_chars = 0
                if pending:
                    flush()
                for table in ("literal", "stem"):
                    self._db.execute(
                        f"INSERT INTO {table}({table}) VALUES ('optimize')"
                    )
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        if self._closed:
            raise RuntimeError("index is closed")
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        if not self._closed:
            self._db.close()
            self._documents.clear()
            self._words.clear()
            self._known.clear()
            self._closed = True

    def _shortlist(self, tokens, depth):
        expr = " OR ".join('"' + word.replace('"', '""') + '"' for word in tokens)
        scores = {}
        for table in ("literal", "stem"):
            sql = (
                f"SELECT rowid, bm25({table}) AS distance FROM {table} "
                f"WHERE {table} MATCH ? ORDER BY distance, rowid LIMIT ?"
            )
            for rowid, distance in self._db.execute(sql, (expr, depth)):
                scores[rowid] = scores.get(rowid, 0.0) - distance
        return islice(sorted(scores, key=scores.get, reverse=True), depth)

    def search(self, query: str, *, limit: int = 10) -> list[DocumentHit]:
        """Return up to limit hits. Ties retain deterministic lexical order."""
        if self._closed:
            raise RuntimeError("index is closed")
        if type(limit) is not int or limit < 0:
            raise ValueError("limit must be a nonnegative integer")
        if not isinstance(query, str) or "\x00" in query:
            raise ValueError("query must be a string without NUL")
        tokens = query_terms(query)
        if not tokens or not limit or not self._documents:
            return []
        known = {word for word in tokens if word in self._known}
        names = {word.casefold() for word in _PROPER.findall(query)}
        year, month = _calendar(query)
        ranked = []
        depth = min(len(self._documents), max(200, limit))
        for pos, i in enumerate(self._shortlist(tokens, depth)):
            doc = self._documents[i]
            matched = known & self._words[i]
            coverage = len(matched) / (len(known) or 1)
            named = len(matched & names) / (len(names) or 1)
            bonus = _bonus(doc.recorded_on, year, month)
            score = 10 / (10 + pos) + 0.85 * coverage + 0.5 * named + bonus
            ranked.append((doc, score, pos + 1, coverage, named, bonus))
        # Preserve lexical ties via stable sort. Materialize immutable hits
        # only for the requested prefix, often 10 out of 200 candidates.
        ranked.sort(key=itemgetter(1), reverse=True)
        return [DocumentHit(*row) for row in ranked[:limit]]


def search_messages(book, query: str, *, project: str, limit: int = 10) -> list[dict]:
    """Search only user messages of a single named project. Never infer dates."""
    return search_messages_many(book, [query], project=project, limit=limit)[0]


def search_messages_many(book, queries, *, project: str, limit: int = 10) -> list[list[dict]]:
    """Use one temporary project index for a finite group of queries.

    Preserve query order, duplicate questions and independent result objects.
    Discard all private data in the index at the end of this call.
    """
    if isinstance(queries, (str, bytes)):
        raise TypeError("supply a collection of queries")
    queries = tuple(queries)
    if type(limit) is not int or limit < 0:
        raise ValueError("limit must be a nonnegative integer")
    if any(not isinstance(q, str) or "\x00" in q for q in queries):
        raise ValueError("queries must be strings without NUL")
    if not isinstance(project, str) or not project.strip():
        raise ValueError("a project is required")
    if not queries:
        return []
    addresses = []

    def documents():
        from .store import MemoryBook, _ORDINARY_EXPORT
        # Custom providers may restrict exported rows. Never bypass an
        # overridden export to access the underlying SQLite archive.
        provider = (book.iter_sessions if type(book) is MemoryBook
                    and MemoryBook.export is _ORDINARY_EXPORT
                    and "export" not in vars(book) else book.export)
        for row in provider(project=project):
            if row["project"] != project:
                raise ValueError("inconsistent project in exported data")
            for pos, msg in enumerate(row["messages"]):
                if msg["role"] == "user" and msg["content"].strip():
                    addresses.append((row["session_id"], pos))
                    yield Document(str(len(addresses) - 1), msg["content"])

    def select(index, query):
        results = []
        for hit in index.search(query, limit=limit):
            session, pos = addresses[int(hit.document.key)]
            results.append(
                {
                    "project": project,
                    "session_id": session,
                    "message_index": pos,
                    "text": hit.document.text,
                    "score": hit.score,
                    "lexical_rank": hit.lexical_rank,
                }
            )
        return results

    with DocumentIndex(documents()) as index:
        return [select(index, query) for query in queries]
