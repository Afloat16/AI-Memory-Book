"""Opt-in section retrieval with structural headings in ordinary prose.

This candidate keeps the existing source router, lexical weights and excerpt
budget. Besides decimal headings it recognizes short title lines, lettered
clause headings and inline heading prefixes. It never uses document IDs,
filenames, query categories, gold spans or benchmark answers for ranking.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right
import json
import re
import sqlite3

from memory_bench.memory import ai_memory_book_sections as baseline
from memory_bench.memory.ai_memory_book import _memory_book_class, _project
from memory_bench.models import Document

_parts = baseline._parts
_route = baseline._route
_words = baseline._words


def _headings(text, offsets):
    found = {}
    # Keep the original decimal-section recognition byte for byte.
    decimal = r"(?:Section\s+)?\b\d{1,2}\.\d{1,2}\.?\s+([A-Z][^\n.;:]{2,110})(?:[.;:]|\n)"
    for match in re.finditer(decimal, text):
        found[bisect_left(offsets, match.start())] = _words(match[1])
    # The prefix of a labelled prose clause can be its only section boundary.
    inline = r"(?m)^[ \t]*(?:\([a-zA-Z]\)|[a-zA-Z]\))?[ \t]*([A-Z][^\n:.!?]{2,90}):"
    for match in re.finditer(inline, text):
        words = match[1].split()
        if 1 <= len(words) <= 12:
            found.setdefault(bisect_left(offsets, match.start()), _words(match[1]))
    # All-caps and title-case lines are common in non-numbered policies.
    line = r"(?m)^[ \t]*([^\n]{3,90})[ \t]*$"
    for match in re.finditer(line, text):
        heading = match[1].strip()
        words = re.findall(r"[^\W_]+", heading)
        if not 2 <= len(words) <= 10 or re.search(r"[.!?;,]", heading):
            continue
        capitals = sum(word[0].isupper() for word in words)
        if heading.isupper() or capitals >= max(2, len(words) - 2):
            found.setdefault(bisect_left(offsets, match.start()), _words(heading))
    return sorted((position, words) for position, words in found.items() if words)


def _index(text, counter):
    offsets, blocks = baseline._index(text, counter)
    headings = _headings(text, offsets)
    positions = [position for position, _ in headings]
    updated = []
    for block in blocks:
        at = bisect_right(positions, block[0]) - 1
        heading = headings[at] if at >= 0 else (0, [])
        updated.append((*block[:-1], heading))
    return offsets, updated


_scores = baseline._scores
_windows = baseline._windows


class AIMemoryBookSectionsV2Provider(baseline.AIMemoryBookSectionsProvider):
    name = "ai-memory-book-sections-v2"
    variant = "sections-v2"
    description = "Scoped exact-source retrieval with ordinary and numbered section headings."

    def retrieve(self, query, k=10, user_id=None, query_timestamp=None, filters=None):
        from memory_book.token_budget import TokenCounter

        if type(k) is not int or not 0 <= k <= 50:
            raise ValueError("k must be between 0 and 50")
        budget = self._recall_options(filters)["budget_tokens"]
        source, question = _parts(query)
        counter = TokenCounter("cl100k_base")
        docs, selected = [], []
        raw = {"adapter_version": "session-sections-v2", "selected_source_spans": selected,
               "passage_query": question, "session": None, "project": None}
        with self._lock:
            self._require_prepared()
            with sqlite3.connect(self._directory) as db:
                row = _route(db, source, _project(user_id)) if k and budget else None
            if row is not None:
                doc = self._documents[row]
                if doc.user_id != user_id:
                    raise RuntimeError("cross-user directory match")
                project = _project(str(row))
                session = self._identities[project, doc.id]
                raw.update(project=project, session=session)
                if self._last is None or self._last[0] != (project, session):
                    with _memory_book_class()(self._path) as book:
                        text = book.get_session(project, session)["messages"][0]["content"]
                    if text != doc.content:
                        raise RuntimeError("stored source mismatch")
                    self._last = ((project, session), text, _index(text, counter))
                _, text, index = self._last
                for a, b in _windows(text, index, question, k, budget, counter):
                    docs.append(Document(id=doc.id, content=text[a:b], source_ids=[doc.id], user_id=user_id))
                    selected.append({"document_id": doc.id, "spans": [[a, b]]})
            with (self._path.parent / "ai-memory-book-retrieval.jsonl").open("a", encoding="utf8") as out:
                out.write(json.dumps({"query": query, "user_id": user_id, "k": k, "filters": filters,
                                      "documents": [doc.__dict__ for doc in docs], "provider_raw": raw},
                                     ensure_ascii=False) + "\n")
            return docs, raw
