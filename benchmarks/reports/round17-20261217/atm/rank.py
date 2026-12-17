"""The retrieval subprocess receives only formatted texts and questions."""
import json
import re
import sys
from collections import Counter
from datetime import date

from memory_book.document_index import Document, DocumentIndex
from memory_book.text import query_terms


def document(n, body):
    match = re.search(r"^Timestamp: (\d{4}-\d\d-\d\d)", body, re.MULTILINE)
    return Document(str(n), body, date.fromisoformat(match[1]) if match else None)


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def pairs(tokens):
    return set(zip(tokens, tokens[1:]))


def rank(texts, questions):
    if not all(type(s) is str for s in texts + questions):
        raise ValueError("expected plain text")
    docs = [document(i,t) for i,t in enumerate(texts)]
    tokens = [words(t) for t in texts]
    base, candidate = [], []
    with DocumentIndex(docs) as index:
        for question in questions:
            hits = index.search(question, limit=100)
            base.append([int(h.document.key) for h in hits[:50]])
            keywords = set(query_terms(question))
            phrases = pairs(words(question))
            counts = Counter(h.document.recorded_on for h in hits[:10])
            def score(hit):
                doc = hit.document
                body = tokens[int(doc.key)]
                adjacency = len(phrases.intersection(pairs(body)))
                lead = len(keywords.intersection(body[:55]))
                same_day = counts[doc.recorded_on] if doc.recorded_on else 0
                return hit.score + (0.08 * adjacency + 0.08 * lead + 0.03 * same_day)
            ordered = sorted(hits, key=score, reverse=True)
            candidate.append([int(h.document.key) for h in ordered[:50]])
    return dict(base=base, candidate=candidate)


if __name__ == "__main__":
    json.dump(rank(*json.load(sys.stdin)), sys.stdout)
