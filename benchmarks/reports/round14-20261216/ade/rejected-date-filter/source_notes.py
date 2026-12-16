"""Optional single-writer, in-memory experiment for project timestamp provenance."""

from __future__ import annotations

import re
from datetime import datetime

from memory_book import MemoryBook
from memory_book.current_snapshot import recall
from memory_book.text import identifier_terms, query_terms

PROTECTED = re.compile(
    r"\b(?:was|older|before|history|timeline|previous|change|compare|said|always|every|all|list|different|since)\b",
    re.IGNORECASE,
)
VALUE = re.compile(r"\b\d+(?:[.:/-]\d+)*|(?<![\w.])(?:https?://|/)[^\s,]+")
CLAIM = re.compile(
    r"\b(?:is|are|was|were|has|have|must|no|not|updated|replaced|changed|now|instead|stop|should|only|prefer|uses?|disabled|enabled)\b|\s=\s",
    re.IGNORECASE,
)


def select(query, rows):
    """Return excerpt positions. Overlap does not prove equivalence."""
    wanted = set(query_terms(query))
    dated = [i for i, (_, stamp) in enumerate(rows) if stamp]
    if not dated or len(wanted) < 2 or PROTECTED.search(query):
        return list(range(len(rows)))
    tokens = [set(identifier_terms(t, query=True)) for t, _ in rows]
    values = [set(VALUE.findall(t)) for t, _ in rows]
    keep = []
    for i, (text, d) in enumerate(rows):
        covered = wanted & tokens[i]
        if (
            d
            or not covered
            or CLAIM.search(text)
            or "\n" in text
            or not text.startswith("USER: ")
        ):
            keep.append(i)
            continue
        possible = [k for k in dated if covered <= tokens[k] and values[i] <= values[k]]
        if (
            not possible
            or len(covered) > 1
            and not any(
                values[i] or (tokens[i] & tokens[k] - wanted - {"user"})
                for k in possible
            )
        ):
            keep.append(i)
    return keep


class SourceNotes:
    def __init__(self, project, *, prune=False):
        self.prune = prune
        self.book = MemoryBook(":memory:")
        self.project = project
        self.dates = {}

    def ingest(self, src):
        if src["project"] != self.project:
            raise ValueError("wrong project")
        stamp = src.get("created_at")
        stamp = (
            datetime.fromisoformat(stamp.replace("Z", "+00:00")).date().isoformat()
            if stamp
            else None
        )
        self.book.ingest(src)
        self.dates[src["session_id"]] = stamp

    def forget(self, sid):
        ok = self.book.delete_session(self.project, sid)
        self.dates.pop(sid, None)
        return ok

    def project_notes(self, query):
        result = recall(self.book, query, project=self.project)
        rows = []
        sids = []
        for hit in result["results"]:
            (sid,) = {ref["session_id"] for ref in hit["source_refs"]}
            rows.append((hit["text"], self.dates[sid]))
            sids.append(sid)
        selected = select(query, rows) if self.prune else list(range(len(rows)))
        output = []
        for i in selected:
            text, stamp = rows[i]
            body = f"[source {stamp}] {text}" if stamp else "[undated] " + text
            output.append(
                (
                    sids[i],
                    body,
                    f"[{result['results'][i]['id']}] {self.project} / {sids[i]}\n"
                    + body,
                )
            )
        context = "\n\n".join(r[2] for r in output)
        if len(context) > 2400:
            raise RuntimeError("budget exceeded")
        return {
            "context": context or "No matching evidence within this budget.",
            "results": [(sid, body) for sid, body, _ in output],
            "omitted": [s for i, s in enumerate(sids) if i not in selected],
        }
