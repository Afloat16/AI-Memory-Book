"""Local, current-state lookup for keyed decisions and short Markdown notes.

One writer per workspace. Replacements are destructive in this derived index.
Use a separate database for append-only history or multi-hop questions.
"""
from pathlib import Path

from memory_book import MemoryBook


class CurrentEvidence:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.book = MemoryBook(self.root / "book.db", segmentation="session")

    def close(self):
        self.book.close()

    def note_path(self, key):
        path = Path(key)
        if (path.is_absolute() or ".." in path.parts or path.suffix != ".md"
                or path.as_posix() != key or key != key.strip()):
            raise ValueError("expected a canonical relative Markdown path")
        target = self.root / path
        if target.resolve() != target:
            raise ValueError("symlinked sources are unsupported")
        return target

    def _put(self, kind, key, text):
        if not text.strip():
            self.book.delete_session(kind, key)
            return
        self.book.ingest(dict(project=kind, session_id=key,
                              messages=[dict(role="user", content=text)]))

    def decision(self, key, text):
        """Pass None to retract an existing decision."""
        if not key.strip() or key != key.strip():
            raise ValueError("expected a nonempty decision key")
        if text is None:
            self.book.delete_session("rule", key)
        elif not text.strip():
            raise ValueError("use None to retract a decision")
        else:
            self._put("rule", key, key.replace("-", " ") + ": " + text)

    def sync_note(self, key):
        path = self.note_path(key)
        self._put("note", key, path.read_text(encoding="utf8") if path.is_file() else "")

    def _verified_note(self, key):
        """Return a citation only for an unchanged, readable short note."""
        try:
            path = self.note_path(key)
            if not path.is_file():
                return None
            raw = path.read_text(encoding="utf8")
            if raw != self.book.get_session("note", key)["messages"][0]["content"]:
                return None
        except (OSError, UnicodeError, ValueError, RuntimeError, KeyError):
            # An invalidated source is not evidence. In particular, a file
            # replaced by a symlink after sync must not abort other retrieval.
            return None
        body = raw.strip()
        if not body or len(body) > 2400:
            return None
        first = raw[:len(raw) - len(raw.lstrip())].count("\n") + 1
        last = first + body.count("\n")
        return key, first, last, body

    def search(self, prompt, kind, *, limit=1):
        """Return verified notes, with bounded backfill after invalidated hits.

        The original candidate limit, ordering and budget are used first.
        Only note hits rejected by the live-source check (or duplicate note
        identities) trigger broader native retrieval, capped at 50 candidates.
        Keep the verified prefix; do not emit stale or invented citations.
        This is not exhaustive search or a concurrent filesystem snapshot.
        Rule retrieval is unchanged.
        """
        if kind not in ("rule", "note"):
            raise ValueError("expected rule or note")
        hits = self.book.recall(prompt, project=kind, temporal="relevance",
                                limit=limit, use_cache=False)["results"]
        if kind == "rule":
            return "\n\n".join(hit["text"].removeprefix("USER: ") for hit in hits), []

        cites, examined = [], set()
        rejected = False

        def consume(candidates):
            nonlocal rejected
            for hit in candidates:
                key = hit["source_refs"][0]["session_id"]
                if key in examined:
                    rejected = True
                    continue
                if len(examined) >= 50:
                    break
                examined.add(key)
                cite = self._verified_note(key)
                if cite is None:
                    rejected = True
                    continue
                cites.append(cite)
                if len(cites) == limit:
                    break

        consume(hits)
        expanded = limit
        while rejected and len(cites) < limit and expanded < 50 and len(examined) < 50:
            expanded = min(50, max(8, expanded * 2))
            candidates = self.book.recall(
                prompt, project="note", temporal="relevance", limit=expanded,
                budget_chars=min(100_000, expanded * 2600), use_cache=False)["results"]
            consume(candidates)
            if len(candidates) < expanded:
                break
        parts = [f"{key}:{first}-{last}\n{body}" for key, first, last, body in cites]
        return "\n\n".join(parts), cites
