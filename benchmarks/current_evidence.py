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

    def search(self, prompt, kind, *, limit=1):
        """Use the strongest single source by default. Return disk-verifiable spans."""
        if kind not in ("rule", "note"):
            raise ValueError("expected rule or note")
        hits = self.book.recall(prompt, project=kind, temporal="relevance",
                                limit=limit, use_cache=False)["results"]
        parts, cites = [], []
        for hit in hits:
            key = hit["source_refs"][0]["session_id"]
            if kind == "rule":
                parts.append(hit["text"].removeprefix("USER: "))
                continue
            path = self.note_path(key)
            if not path.is_file():
                continue
            raw = path.read_text(encoding="utf8")
            if raw != self.book.get_session(kind, key)["messages"][0]["content"]:
                continue
            body = raw.strip()
            if not body or len(body) > 2400:
                continue
            first = raw[:len(raw) - len(raw.lstrip())].count("\n") + 1
            last = first + body.count("\n")
            parts.append(f"{key}:{first}-{last}\n{body}")
            cites.append((key, first, last, body))
        return "\n\n".join(parts), cites
