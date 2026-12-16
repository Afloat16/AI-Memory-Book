"""Single-source, model-free memory for short, ordered, user-authored notes.

This adapter owns a disposable database. A recognized user erasure request
resets the entire session. Never attach it to an existing archive.
"""
from __future__ import annotations

import re

from memory_book import MemoryBook, __version__
from memory_book.anchored_recall import anchors
from memory_book.text import query_terms


_UNKNOWN = "I don't know."
_ERASE = re.compile(
    r"(?:^|[.!?,;])\s*(?:please\s+)?(?:forget|delete|remove|erase)\s+"
    r"(?:my|that|this|the|all|everything|what)\b", re.I)
_UPDATE = re.compile(
    r"\b(?:update[ds]?|changed?|correct(?:ed|ion)|instead|now|moved|"
    r"replac(?:es?|ed|ing)|no longer|new|revised|supersedes?)\b", re.I)
_GENERIC = {"user", "currently", "have", "has", "had", "their", "he", "she",
            "his", "her", "they", "much", "many"}
_SENTENCES = re.compile(r"(?<=[.!?])\s+")


def _coverage(terms, words):
    """Count common English inflections but keep identifiers literal."""
    matched = terms & words
    for term in terms - matched:
        if len(term) >= 4 and term.isascii() and term.isalpha():
            if term + "s" in words or (term.endswith("ing") and term[:-3] in words):
                matched.add(term)
    return matched


def _focus(text, terms):
    """Narrow parallel statements only when one sentence contains all matches."""
    sentences = _SENTENCES.split(text)
    matched = _coverage(terms, set(query_terms(text)))
    if len(sentences) < 2 or not matched:
        return text
    # Prefer one parallel statement with a distinguishing term. Leave
    # key/value lists and repeated exact subjects together for context.
    parts = [set(query_terms(s)) for s in sentences]
    matches = [_coverage(terms, words) for words in parts]
    if matches.count(matched) == 1 and ":" not in text:
        i = matches.index(matched)
        if any(parts[i] & other for j, other in enumerate(parts) if j != i):
            return sentences[i]
        if sum(s.lower().startswith(("my ", "i ")) for s in sentences) > 1:
            return sentences[i]
    return text


class NoteMemory:
    """Bench'd interface. Only role and content reach the memory index."""

    name = "ai-memory-book"
    version = __version__ + "+notes.1"

    def __init__(self):
        self.book = None

    def setup(self):
        self.reset()

    def teardown(self):
        if self.book is not None:
            self.book.close()
            self.book = None

    def reset(self):
        self.teardown()
        self.book = MemoryBook(":memory:", segmentation="session")
        self.sequence = 0

    def ingest(self, turns):
        for turn in turns:
            if turn["role"] != "user":
                continue
            body = turn["content"]
            if _ERASE.search(body):
                self.reset()
                continue
            if body.strip():
                self.sequence += 1
                self.book.ingest(dict(
                    project="notes", session_id=str(self.sequence),
                    messages=[dict(role="user", content=body)]))

    def recall(self, query):
        native = self.book.recall(query, project="notes", use_cache=False,
                                  temporal="relevance")
        updates = not native["temporal"].get("historical_cues")
        terms = set(query_terms(query)) - _GENERIC
        required = set(anchors(query)) | {t for t in terms if t.isdigit()}
        selected = None
        for hit in native["results"]:
            text = hit["text"].removeprefix("USER: ")
            words = set(query_terms(text))
            covered = _coverage(terms, words)
            if not covered or not required <= words:
                continue
            if not required and len(covered) * 2 < len(terms):
                continue
            sequence = int(hit["source_refs"][0]["session_id"])
            if selected is None or (updates and sequence > selected[0] and
                                    _UPDATE.search(text) and covered & selected[1]):
                selected = sequence, covered, text
        return _UNKNOWN if selected is None else _focus(selected[2], terms)
