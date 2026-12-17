"""Optional distinct Porter query features. Keep frozen measurements unchanged."""

import sqlite3
from contextlib import closing, contextmanager

from benchmarks.session_retrieval import EXTRA_STOP, SessionMemory
from memory_book.text import terms


def _tokens(text):
    return list(
        dict.fromkeys(t for t in terms(text, query=True) if t not in EXTRA_STOP)
    )


def _distinct(db, tokens):
    """Keep the first spelling of each ordered FTS5 token sequence."""
    db.execute("BEGIN")
    try:
        db.executemany(
            "INSERT INTO query(rowid, word) VALUES (?, ?)", enumerate(tokens, 1)
        )
        phrases = [[] for _ in tokens]
        for row, stem in db.execute("SELECT doc, term FROM stems ORDER BY doc, offset"):
            phrases[row - 1].append(stem)
    finally:
        # Reuse the schema only. Do not cache or persist the query text.
        db.execute("ROLLBACK")

    seen = set()
    kept = []
    for token, phrase in zip(tokens, phrases):
        key = tuple(phrase)
        if key and key in seen:
            continue
        seen.add(key)
        kept.append(token)
    return kept


@contextmanager
def query_stemmer():
    """Yield a single-thread query transform for one or more session stores."""
    with closing(sqlite3.connect(":memory:", isolation_level=None)) as db:
        db.execute("PRAGMA temp_store = MEMORY")
        db.execute(
            "CREATE VIRTUAL TABLE query USING fts5(word, tokenize='porter unicode61')"
        )
        db.execute("CREATE VIRTUAL TABLE stems USING fts5vocab(query, 'instance')")

        def normalize(question):
            tokens = _tokens(question)
            if len(tokens) < 2:
                return question
            kept = _distinct(db, tokens)
            if len(kept) == len(tokens):
                return question
            # Reuse the exact frozen ranker, guarding against a second round
            # of normalization changing CJK bigrams or identifier pieces.
            shortened = " ".join(kept)
            return shortened if _tokens(shortened) == kept else question

        yield normalize


class StemSessionMemory(SessionMemory):
    """Opt-in Porter deduplication for lexical features. Native recall is unchanged."""

    def __init__(self, sessions, dates, *, stemmer=None):
        self._stemmer = stemmer
        super().__init__(sessions, dates)

    def features(self, question):
        if self._stemmer is not None:
            return super().features(self._stemmer(question))
        with query_stemmer() as normalize:
            query = normalize(question)
        return super().features(query)
