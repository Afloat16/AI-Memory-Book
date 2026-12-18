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


def _covered_claim(hit: dict, topic: tuple[str, ...], expanded: str) -> bool:
    """Approximate short assertions by a field word immediately beside the value.

    This is lexical compression, not an entailment check. An omitted field
    qualifier can matter. Only use this for single-valued subject catalogs.
    """
    if not topic or hit["truncated"] or not hit["text"].startswith("USER: "):
        return False
    statement = hit["text"][6:].strip()
    match = re.fullmatch(r"([\w -]+) is (\w+(?: \w+){0,2})\.?", statement)
    if not match or re.search(
        r"\b(no|not|never|without|previous|formerly|old|except|instead|may|might|if)\b|n't",
        statement + " " + expanded, re.I
    ):
        return False
    subject = _tokens(match[1].removeprefix("The "))
    if subject[:len(topic)] != topic or not _phrase(_tokens(expanded), topic):
        return False
    fields = subject[len(topic):]
    if not 1 <= len(fields) <= 2:
        return False
    value = re.escape(match[2])
    field = re.escape(fields[0]) + "s?"
    return bool(re.search(
        rf"(?<![\w.-])(?:{value} {field}|{field} {value})(?![\w-]|\.\w)", expanded, re.I
    ))


def _compact(results, blocks, labels, omitted):
    """Only remove a statement if its longer source actually fit the budget."""
    keep = []
    supporting = {}
    for i, hit in enumerate(results):
        role, topic, date = labels[hit["source_refs"][0]["session_id"]]
        match = next((
            other["id"] for other in results
            if date is None and role == "record" and other["source_date"]
            and not other["truncated"]
            and other["text"].startswith("USER: ")
            and "\n" not in other["text"]
            and len(other["text"]) > len(hit["text"])
            and labels[other["source_refs"][0]["session_id"]][:2] == (role, topic)
            and _covered_claim(hit, topic, other["text"][6:])
        ), None)
        if match is not None:
            supporting[hit["id"]] = match
            omitted[hit["id"]] = "field_value_overlap"
        else:
            keep.append(i)
    return [results[i] for i in keep], [blocks[i] for i in keep], supporting


def _short_blocks(results):
    """Assign response-local citations after all ranking and selection."""
    blocks, citations = [], {}
    offset = 0
    for index, hit in enumerate(results):
        number = index + 1
        # Alphabetic ordinals avoid adding counts to quantitative evidence.
        label = ""
        while number:
            number, digit = divmod(number - 1, 26)
            label = chr(97 + digit) + label
        date = hit["source_date"] or "undated"
        hit["citation"] = label
        prefix = f"[{label} {date}] "
        hit["display_text"] = prefix + hit["text"]
        start = offset + len(prefix)
        end = start + len(hit["text"])
        ref = hit["source_refs"][0]
        citations[label] = {
            "result_index": index,
            "id": hit["id"],
            "project": ref["project"],
            "session_id": ref["session_id"],
            "source_date": hit["source_date"],
            "start": start,
            "end": end,
        }
        offset = end + 2  # The two newlines separating displayed blocks.
        blocks.append(hit["display_text"])
    return blocks, citations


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
        self._redirects: dict[str, str] = {}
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
        self._redirects.clear()

    def ingest(self, payload: dict, *, topic: str = "", role: str = "record", redirect_to: str = "") -> dict:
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
        if not isinstance(redirect_to, str) or (redirect_to and (
            role != "index" or len(words) != 1 or len(redirect_to) > 500
            or not re.fullmatch(r"\w+(?: \w+)*", redirect_to) or not _tokens(redirect_to)
        )):
            raise ValueError("expected a single index key and a target topic")
        raw = payload.get("created_at")
        # Preserve the day in the source's timezone, before UTC normalization.
        date = (
            datetime.fromisoformat(raw.replace("Z", "+00:00")).date().isoformat()  # Python 3.10
            if raw
            else None
        )
        receipt = self._book.ingest(payload)
        self._labels[source["session_id"]] = (role, words, date)
        if redirect_to:
            self._redirects[source["session_id"]] = redirect_to
        else:
            self._redirects.pop(source["session_id"], None)
        return receipt

    def forget(self, session_id: str) -> bool:
        removed = self._book.delete_session(self.project, session_id)
        if removed:
            self._labels.pop(session_id, None)
            self._redirects.pop(session_id, None)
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
        if session_id in self._redirects:
            row["catalog"]["redirect_to"] = self._redirects[session_id]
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
            sid = row["session_id"]
            if sid in self._redirects:
                row["catalog"]["redirect_to"] = self._redirects[sid]
        return rows

    def recall(
        self,
        query: str,
        *,
        scoped: bool = True,
        current: bool = False,
        compact: bool = False,
        short_refs: bool = False,
        budget_chars: int = 2400,
        limit: int = 5,
    ) -> dict:
        """Show verbatim excerpts with an explicit date or an undated label.

        Optional current-snapshot selection runs first and retains its own
        limitations, including use of storage time to resolve declarations.
        Use scoped=False, current=False to inspect the ordinary native pool.
        compact=True follows an explicit unambiguous index redirect and can
        suppress an undated assertion with a matching field and value next
        to each other in a longer dated source. Inspect catalog_exclusions.
        A partial field match or a misleading alias can hide useful evidence.

        With short_refs=True replace the project, page and session header
        with an alphabetic citation local to this response. Resolve through
        results[*].citation and source_refs. Never parse untrusted text for
        provenance. This leaves selection and its original budget unchanged.
        """
        if type(short_refs) is not bool:
            raise TypeError("short_refs must be a boolean")
        if type(compact) is not bool:
            raise TypeError("compact must be a boolean")
        if compact:
            if not scoped or not current:
                raise ValueError("compact lookup requires scoped current recall")
            # Resolve a single literal key once, from trusted index metadata only.
            # Missing targets and ambiguity leave the original request intact.
            keys = set(_identifiers(query))
            routes = {
                (words[0], self._redirects.get(sid))
                for sid, (role, words, _) in self._labels.items()
                if role == "index" and len(words) == 1 and words[0] in keys
            }
            if len(routes) == 1:
                key, target = routes.pop()
                words = _tokens(target or "")
                if target and any(role == "record" and topic == words
                                  for role, topic, _ in self._labels.values()):
                    query = re.sub(
                        r"\w+(?:[./:-]\w+)*",
                        lambda m: target.replace("_", " ") if m[0].casefold() == key else m[0],
                        query,
                    )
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
        if compact:
            results, blocks, supporting = _compact(results, blocks, self._labels, omitted)
            used = len("\n\n".join(blocks))
        if short_refs:
            blocks, citations = _short_blocks(results)
            used = len("\n\n".join(blocks))
        return {
            **({"citations": citations} if short_refs else {}),
            **({"lookup_query": query, "overlap_sources": supporting} if compact else {}),
            "results": results,
            "context": "\n\n".join(blocks),
            "context_chars": used,
            "catalog_exclusions": omitted,
            "snapshot_exclusions": raw.get("snapshot_exclusions", {}),
            "native_warnings": list(raw["warnings"]),
            "native_truncated": raw["truncated"],
        }
