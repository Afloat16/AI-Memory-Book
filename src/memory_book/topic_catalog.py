"""Disposable, single-project catalog for sources already classified by the caller.

Each item has an optional topic, a role and an optional explicit source date.
This view is a presentation filter over native retrieval, not an access control.
Keep mutually relevant facts under the same topic. Use an unscoped view when
tags are incomplete or a question spans subjects. No schema changes.
"""

from __future__ import annotations

import re
from datetime import datetime

from .current_snapshot import recall as snapshot_recall
from .store import MemoryBook, normalize_session
from .text import identifier_terms


def _tokens(text: str) -> tuple[str, ...]:
    return tuple(re.findall(r"[^\W_]+", text.casefold()))


def _identifiers(text: str) -> tuple[str, ...]:
    # Index keys often include separators that distinguish identifiers
    # from ordinary prose. Match them literally, including underscores.
    return tuple(re.findall(r"\w+(?:[./:-]\w+)*", text.casefold()))


def _phrase(query: tuple[str, ...], topic: tuple[str, ...]) -> bool:
    n = len(topic)
    return bool(n) and any(query[i : i + n] == topic for i in range(len(query) - n + 1))


def _roots(tokens) -> set[str]:
    return {t.removesuffix("s") if len(t) > 4 else t for t in tokens}


def _following(excerpt: str, focus: tuple[str, ...]) -> set[str]:
    # A repeated subject plus the same next word can signal competing
    # statements. Keep both even if imported into different categories.
    if not focus:
        return set()
    words = _tokens(excerpt)
    n = len(focus)
    return {words[i] for i in range(n, len(words)) if words[i - n : i] == focus}


def _exclusions(
    query: str, rows: list[tuple[str, str, tuple[str, ...]]]
) -> dict[int, str]:
    """No timestamp or source ID is used in this selection step."""
    q = _tokens(query)
    identifiers = _identifiers(query)
    requested = {
        topic for _, role, topic in rows if role == "record" and _phrase(q, topic)
    }
    focus = next(iter(requested)) if len(requested) == 1 else ()
    fields = _roots(identifier_terms(query, query=True)) - _roots(
        identifier_terms(" ".join(focus), query=True)
    )
    adjacent = set()
    for excerpt, role, topic in rows:
        if role == "record" and topic == focus:
            adjacent.update(_following(excerpt, focus))
    skipped = {}
    for i, (excerpt, role, topic) in enumerate(rows):
        if role == "instruction":
            skipped[i] = "instruction"
        elif role == "index":
            if not _phrase(identifiers, topic):
                skipped[i] = "unrequested_index"
        elif (
            focus
            and fields
            and topic
            and topic != focus
            and not fields.intersection(_roots(identifier_terms(excerpt)))
            and not any(c.isdigit() for c in excerpt)
            and not adjacent.intersection(_following(excerpt, focus))
        ):
            skipped[i] = "other_topic"
    return skipped


class TopicCatalog:
    """An in-memory book with per-session source labels, for a single writer.

    Only use caller-controlled roles. Untagged records are eligible for every
    topic. Ingest a new ID per source to preserve conflicting statements.
    A replacement with no date explicitly clears any previous date label.
    """

    def __init__(self, project: str) -> None:
        if (
            not isinstance(project, str)
            or not project.strip()
            or project != project.strip()
            or len(project) > 200
            or "\x00" in project
        ):
            raise ValueError("expected a project with no outer whitespace")
        project.encode("utf-8")
        self._project = project
        self._book = MemoryBook(":memory:")
        self._labels: dict[str, tuple[str, tuple[str, ...], str | None]] = {}

    @property
    def project(self) -> str:
        return self._project

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self) -> None:
        self._book.close()
        self._labels.clear()

    def ingest(self, payload: dict, *, topic: str = "", role: str = "record") -> dict:
        """Index original text. Explicit created_at is the caller's source time."""
        source = normalize_session(payload)
        if source["project"] != self.project:
            raise ValueError("wrong project")
        if role not in ("record", "instruction", "index"):
            raise ValueError("unknown role")
        if not isinstance(topic, str) or len(topic) > 500 or "\x00" in topic:
            raise ValueError("invalid topic")
        words = _identifiers(topic) if role == "index" else _tokens(topic)
        if (topic or role == "index") and not words:
            raise ValueError("expected a searchable topic")
        raw = payload.get("created_at")
        # Preserve the day in the source's timezone, before UTC normalization.
        date = (
            datetime.fromisoformat(raw.replace("Z", "+00:00")).date().isoformat()  # Python 3.10
            if raw
            else None
        )
        receipt = self._book.ingest(payload)
        self._labels[source["session_id"]] = (role, words, date)
        return receipt

    def forget(self, session_id: str) -> bool:
        removed = self._book.delete_session(self.project, session_id)
        if removed:
            self._labels.pop(session_id, None)
        return removed

    def source(self, session_id: str) -> dict:
        """Read one original session, including its explicit source labels."""
        row = self._book.get_session(self.project, session_id)
        role, topic, date = self._labels[session_id]
        row["catalog"] = {
            "role": role,
            "topic_tokens": list(topic),
            "source_date": date,
        }
        return row

    def records(self) -> list[dict]:
        """Export original sessions with caller labels separate from storage times."""
        rows = self._book.export(project=self.project)
        for row in rows:
            role, topic, date = self._labels[row["session_id"]]
            row["catalog"] = {
                "role": role,
                "topic_tokens": list(topic),
                "source_date": date,
            }
        return rows

    def recall(
        self,
        query: str,
        *,
        scoped: bool = True,
        current: bool = False,
        budget_chars: int = 2400,
        limit: int = 5,
    ) -> dict:
        """Show verbatim excerpts with an explicit date or an undated label.

        Optional current-snapshot selection runs first and retains its own
        limitations, including use of storage time to resolve declarations.
        Use scoped=False, current=False to inspect the ordinary native pool.
        """
        options = {
            "project": self.project,
            "budget_chars": budget_chars,
            "limit": limit,
        }
        raw = (
            snapshot_recall(self._book, query, **options)
            if current
            else self._book.recall(query, **options)
        )
        rows = []
        dates = []
        for hit in raw["results"]:
            refs = hit["source_refs"]
            if not refs or any(
                ref["project"] != self.project
                or ref["session_id"] != refs[0]["session_id"]
                for ref in refs
            ):
                raise RuntimeError("mixed catalog provenance")
            role, topic, date = self._labels[refs[0]["session_id"]]
            rows.append((hit["text"], role, topic))
            dates.append(date)
        skip = _exclusions(raw["query"], rows) if scoped else {}
        results, blocks, omitted = [], [], {}
        used = 0
        for i, hit in enumerate(raw["results"]):
            if i in skip:
                omitted[hit["id"]] = skip[i]
                continue
            sid = hit["source_refs"][0]["session_id"]
            label = f"[source {dates[i]}]" if dates[i] else "[undated]"
            display = f"{label} {hit['text']}"
            block = f"[{hit['id']}] {self.project} / {sid}\n{display}"
            cost = len(block) + (2 if blocks else 0)
            if used + cost > budget_chars:
                omitted[hit["id"]] = "budget"
                continue
            used += cost
            blocks.append(block)
            results.append({**hit, "display_text": display, "source_date": dates[i]})
        return {
            "results": results,
            "context": "\n\n".join(blocks),
            "context_chars": used,
            "catalog_exclusions": omitted,
            "snapshot_exclusions": raw.get("snapshot_exclusions", {}),
            "native_warnings": list(raw["warnings"]),
            "native_truncated": raw["truncated"],
        }
